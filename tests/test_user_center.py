from fastapi.testclient import TestClient
from backend.main import create_app
from backend import auth
H={'X-CodePilot':'layout-inspector'}

def register(c,name):
    r=c.post('/api/auth/register',headers=H,json={'username':name,'password':'Secure123'})
    assert r.status_code==200,r.text
    return r.json()

def test_profile_email_sessions_usage_and_isolation(tmp_path):
    app=create_app(tmp_path)
    with TestClient(app) as c:
        alice=register(c,'alice')
        auth.initialize(app.state.repo);auth.initialize(app.state.repo)
        assert c.put('/api/account/profile',headers=H,json={'nickname':'Alice','bio':'简介'}).status_code==200
        assert c.get('/api/account/profile').json()['nickname']=='Alice'
        assert c.put('/api/account/email',headers=H,json={'email':'alice@example.org','currentPassword':'Secure123'}).status_code==200
        old=c.cookies.get(auth.COOKIE)
        assert c.post('/api/auth/login',headers=H,json={'username':'alice@example.org','password':'Secure123'}).status_code==200
        items=c.get('/api/account/sessions').json()['items']; assert len(items)==2
        assert all('token_hash' not in s and 'token' not in s for s in items)
        assert c.put('/api/account/password',headers=H,json={'currentPassword':'Secure123','newPassword':'Changed123','confirmPassword':'Changed123'}).status_code==200
        assert len(c.get('/api/account/sessions').json()['items'])==1
        current=c.cookies.get(auth.COOKIE);c.cookies.clear();c.cookies.set(auth.COOKIE,old)
        assert c.get('/api/auth/me').status_code==401
        c.cookies.clear();c.cookies.set(auth.COOKIE,current)
        for i in range(105): app.state.repo.save(dict(id=f'{i:032x}',ownerId=alice['id'],createdAt='2026-11-01',status='completed',findings=[]))
        assert c.get('/api/account/usage').json()['total']==105
        assert len(c.get('/api/history').json()['items'])==100
        sid=f'{0:032x}'
        assert c.delete('/api/scans/'+sid,headers=H).status_code==200
        assert c.get('/api/account/usage').json()['total']==105
        count=c.get('/api/account/notifications').json()['unread']
        assert c.get('/api/account/notifications').json()['unread']==count
        c.put('/api/account/notifications/all',headers=H)
        assert c.get('/api/account/notifications').json()['unread']==0
        c.cookies.clear();register(c,'bob@example.org')
        assert c.get('/api/account/profile').json()['nickname']==''
        assert c.get('/api/account/usage').json()['total']==0
        assert c.get('/api/account/notifications').json()['items']==[]
        assert c.post('/api/account/data/delete',headers=H,json={'ids':[f'{1:032x}']}).status_code==404
        assert c.put('/api/account/email',headers=H,json={'email':'alice@example.org','currentPassword':'Secure123'}).status_code==409
        assert c.get('/api/account/avatar').status_code==404

def test_ai_preferences_and_no_implicit_calls(tmp_path,monkeypatch):
    monkeypatch.setenv('CODEPILOT_AI_MODEL','test-model')
    monkeypatch.setenv('CODEPILOT_AI_API_KEY','sentinel-private')
    with TestClient(create_app(tmp_path)) as c:
        register(c,'alice')
        catalog=c.get('/api/account/ai/catalog')
        assert 'sentinel-private' not in catalog.text
        assert catalog.json()['providers'][0]['models'][0]['vision'] is None
        body=dict(provider='openai',model='test-model',temperature=0.4,maxTokens=100,purpose='visual')
        assert c.put('/api/account/ai',headers=H,json=body).status_code==200
        assert c.get('/api/account/ai').json()==body
        body['provider']='http://127.0.0.1'
        assert c.put('/api/account/ai',headers=H,json=body).status_code==422
        body['provider']='openai';body['maxTokens']=5000
        assert c.put('/api/account/ai',headers=H,json=body).status_code==422

def test_ai_connection_boundary_timeout_failure_and_rate(tmp_path,monkeypatch):
    import httpx
    monkeypatch.setenv('CODEPILOT_AI_MODEL','test-model')
    monkeypatch.setenv('CODEPILOT_AI_API_KEY','test-private-value')
    calls=[]
    async def timeout(self,url,**kwargs):
        calls.append((url,kwargs))
        raise httpx.ReadTimeout('private diagnostic')
    monkeypatch.setattr(httpx.AsyncClient,'post',timeout)
    with TestClient(create_app(tmp_path)) as c:
        register(c,'alice')
        body=dict(provider='openai',model='test-model')
        assert c.put('/api/account/ai',headers=H,json=body).status_code==200
        assert not calls
        r=c.post('/api/account/ai/test',headers=H,json=body)
        assert r.status_code==504 and 'private' not in r.text
        assert calls[0][0]=='https://api.openai.com/v1/chat/completions'
        assert calls[0][1]['json']['messages']==[{'role':'user','content':'Reply OK'}]
        async def failure(self,url,**kwargs):return httpx.Response(401,json={'error':'test-private-value'})
        monkeypatch.setattr(httpx.AsyncClient,'post',failure)
        r=c.post('/api/account/ai/test',headers=H,json=body)
        assert r.status_code==502 and 'test-private-value' not in r.text
        c.post('/api/account/ai/test',headers=H,json=body)
        assert c.post('/api/account/ai/test',headers=H,json=body).status_code==429

def test_avatar_validation_and_batch_delete(tmp_path):
    from io import BytesIO
    from PIL import Image
    app=create_app(tmp_path)
    with TestClient(app) as c:
        user=register(c,'alice')
        assert c.put('/api/account/avatar',headers=H,content=b'<svg/>').status_code==422
        image=BytesIO();Image.new('RGB',(8,8)).save(image,format='PNG')
        assert c.put('/api/account/avatar',headers=H,content=image.getvalue()).status_code==200
        assert c.get('/api/account/avatar').headers['content-type']=='image/png'
        sid='f'*32
        app.state.repo.save(dict(id=sid,ownerId=user['id'],createdAt='2026-11-09',status='completed',findings=[]))
        assert c.post('/api/account/data/delete',headers=H,json={'ids':[sid]}).status_code==200
        assert c.get('/api/scans/'+sid+'/report').status_code==404
        assert c.get('/api/account/usage').json()['total']==1

def test_legacy_schema_migration_preserves_hash_and_cookie(tmp_path):
    import hashlib,sqlite3,time
    from backend.storage import Repository
    r=Repository(tmp_path);salt='ab'*16;password=auth.password_hash('Secure123',salt)
    with r.connect() as db:
        db.execute('CREATE TABLE users(id TEXT PRIMARY KEY,username TEXT UNIQUE,salt TEXT,password_hash TEXT,created INTEGER)')
        db.execute('CREATE TABLE sessions(token_hash TEXT PRIMARY KEY,user_id TEXT,expires INTEGER)')
        db.execute('INSERT INTO users VALUES(?,?,?,?,?)',('legacy','olduser',salt,password,123))
        db.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(b'old-cookie').hexdigest(),'legacy',int(time.time())+3600))
    auth.initialize(r);auth.initialize(r)
    assert auth.authenticate(r,'old-cookie')['username']=='olduser'
    with r.connect() as db:
        assert db.execute('SELECT email,password_hash FROM users').fetchone()==(None,password)
    assert auth.authenticate(r,auth.sign_in(r,'olduser','Secure123',False,'test'))['id']=='legacy'
