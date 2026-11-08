from io import BytesIO
from pathlib import Path
import asyncio
import httpx
import pytest
from PIL import Image
from backend.uploads import normalize_image, save_upload
from backend.storage import Repository
from backend.main import create_app


def image(fmt='PNG', size=(12, 8)):
    out = BytesIO()
    Image.new('RGB', size, 'red').save(out, format=fmt)
    return out.getvalue()


def test_formats_and_limits():
    for fmt, name, mime in [('PNG','a.png','image/png'),('JPEG','a.jpg','image/jpeg')]:
        raw, w, h = normalize_image(image(fmt), name, mime)
        assert (w,h) == (12,8)
        assert Image.open(BytesIO(raw)).format == 'PNG'
    for raw, name, mime in [(image(),'a.jpg','image/jpeg'),(b'broken','a.png','image/png'),(image()[:30],'a.png','image/png'),(b'x'*(10*1024*1024+1),'a.png','image/png'),(image(size=(20001,1)),'a.png','image/png'),(image(size=(5001,5000)),'a.png','image/png'),(image(),'a.png','image/jpeg')]:
        with pytest.raises(ValueError): normalize_image(raw,name,mime)
    out=BytesIO()
    Image.new('RGB',(2,2)).save(out,format='PNG',save_all=True,append_images=[Image.new('RGB',(2,2),'red')])
    with pytest.raises(ValueError): normalize_image(out.getvalue(),'a.png','image/png')


def test_failure_cleanup(tmp_path, monkeypatch):
    repo=Repository(tmp_path)
    def fail(scan): raise OSError('disk')
    monkeypatch.setattr(repo,'save',fail)
    with pytest.raises(OSError): save_upload(repo,image(),'a.png','image/png','owner')
    assert repo.history()==[]
    assert not [p for p in tmp_path.iterdir() if p.is_dir()]


def test_authenticated_lifecycle(tmp_path):
    async def run():
        app=create_app(tmp_path)
        async with app.router.lifespan_context(app):
            def forbidden(*args,**kwargs): raise AssertionError('scan queue called')
            app.state.manager.create=forbidden
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://testserver',headers={'X-CodePilot':'layout-inspector'}) as c:
                assert (await c.post('/api/screenshot-uploads?filename=a.png',content=image(),headers={'Content-Type':'image/png'})).status_code==401
                await c.post('/api/auth/register',json={'username':'alice','password':'Secure123'})
                for fmt, filename, mime in [('PNG','a.png','image/png'),('JPEG','a.jpg','image/jpeg')]:
                    r=await c.post('/api/screenshot-uploads?filename='+filename,content=image(fmt),headers={'Content-Type':mime})
                    assert r.status_code==201,r.text
                    scan=r.json(); sid=scan['id']; url=scan['image']['url']
                    assert scan['findingsCount'] is None and scan['reviewStatus']=='not-configured'
                    assert (await c.get(url)).status_code==200
                    assert (await c.get('/api/scans/'+sid+'/report')).json()['findings']==[]
                    alice=dict(c.cookies)
                    c.cookies.clear()
                    assert (await c.get(url)).status_code==401
                    await c.post('/api/auth/register',json={'username':'bob'+sid[:8],'password':'Secure456'})
                    assert (await c.get(url)).status_code==404
                    assert (await c.delete('/api/scans/'+sid)).status_code==404
                    c.cookies.clear(); c.cookies.update(alice)
                    assert (await c.delete('/api/scans/'+sid)).status_code==200
                    assert (await c.delete('/api/scans/'+sid)).status_code==404
                    assert not (tmp_path/sid).exists()
    asyncio.run(run())

def test_write_failure_and_missing_file_delete(tmp_path, monkeypatch):
    repo=Repository(tmp_path)
    original=Path.write_bytes
    def fail(path, data):
        if path.name=='image.png': raise OSError('write failed')
        return original(path,data)
    with monkeypatch.context() as m:
        m.setattr(Path,'write_bytes',fail)
        with pytest.raises(OSError): save_upload(repo,image(),'a.png','image/png','owner')
    assert repo.history()==[]
    assert not [p for p in tmp_path.iterdir() if p.is_dir()]
    scan=save_upload(repo,image(),'a.png','image/png','owner')
    (tmp_path/scan['id']/'image.png').unlink()
    repo.delete(scan['id']); repo.delete(scan['id'])
    assert repo.history()==[]


def test_orientation_and_transparency():
    out=BytesIO()
    im=Image.new('RGB',(3,2),'red'); exif=im.getexif(); exif[274]=6
    im.save(out,format='JPEG',exif=exif)
    raw,w,h=normalize_image(out.getvalue(),'a.jpg','image/jpeg')
    assert (w,h)==(2,3)
    assert not Image.open(BytesIO(raw)).getexif()
    out=BytesIO(); Image.new('RGBA',(2,2),(1,2,3,42)).save(out,format='PNG')
    raw,_,_=normalize_image(out.getvalue(),'a.png','image/png')
    assert Image.open(BytesIO(raw)).getpixel((0,0))==(1,2,3,42)
