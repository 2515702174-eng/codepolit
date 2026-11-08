"""Browser regression: controlled clipboard/display APIs; real picker and upload."""
import threading
import socket
import time
import pytest
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright
from backend.main import create_app


@pytest.mark.browser
def test_upload_component(tmp_path):
    sample = tmp_path / 'sample.png'
    Image.new('RGB', (20, 10), 'red').save(sample)
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
    listener.close()
    base = f'http://127.0.0.1:{port}'
    server = uvicorn.Server(uvicorn.Config(create_app(tmp_path/'data'), host='127.0.0.1', port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as p:
            browser=p.chromium.launch(channel='msedge')
            page=browser.new_page(viewport={'width':1280,'height':900})
            r=page.request.post(base+'/api/auth/login',headers={'X-CodePilot':'layout-inspector'},data={'username':'deploy_check','password':'Abc123'})
            if not r.ok:
                r=page.request.post(base+'/api/auth/register',headers={'X-CodePilot':'layout-inspector'},data={'username':'deploy_check','password':'Abc123'})
            assert r.ok
            page.goto(base+'/#/scan/upload')
            dialog=page.locator('.image-upload-dialog');dialog.wait_for(state='visible')
            assert page.locator('#upload-submit').is_disabled()
            for width in [1280,390]:
                page.set_viewport_size({'width':width,'height':900})
                assert dialog.evaluate('(d)=>d.scrollWidth<=d.clientWidth')
            page.set_viewport_size({'width':1280,'height':900})
            with page.expect_file_chooser() as chooser: page.locator('#upload-choose').click()
            chooser.value.set_files(str(sample))
            page.locator('#upload-preview-area').wait_for(state='visible')
            assert page.locator('#upload-submit').is_enabled()
            page.locator('#upload-clear').click()
            assert page.locator('#upload-submit').is_disabled()
            page.evaluate('''() => {
              Object.defineProperty(navigator.clipboard,'read',{configurable:true,writable:true,value:async()=>{
                const c=document.createElement('canvas'); c.width=32;c.height=16;
                c.getContext('2d').fillRect(0,0,32,16);
                const blob=await new Promise(resolve=>c.toBlob(resolve));
                return [{types:['image/png'],getType:async()=>blob}];
              }});
            }''')
            page.locator('#upload-capture').click()
            page.locator('#upload-preview-area').wait_for(state='visible')
            assert 'clipboard.png' in page.locator('#upload-file-state').inner_text()
            page.locator('#upload-clear').click()
            page.evaluate('''() => {
              navigator.clipboard.read=async()=>[];
              Object.defineProperty(navigator.mediaDevices,'getDisplayMedia',{configurable:true,writable:true,value:async()=>{
                window.modalHidden=!document.querySelector('.image-upload-dialog').open;
                const c=document.createElement('canvas');c.width=640;c.height=360;
                const ctx=c.getContext('2d');ctx.fillStyle='red';ctx.fillRect(0,0,640,360);
                window.testStream=c.captureStream(10);
                window.testTimer=setInterval(()=>ctx.fillRect(0,0,640,360),100);
                return window.testStream;
              }});
            }''')
            page.locator('#upload-capture').click()
            page.locator('.image-crop-dialog').wait_for(state='visible')
            assert page.evaluate('window.modalHidden')
            canvas=page.locator('#crop-canvas');rect=canvas.bounding_box()
            page.mouse.move(rect['x']+10,rect['y']+10);page.mouse.down()
            page.mouse.move(rect['x']+110,rect['y']+70,steps=5);page.mouse.up()
            page.locator('#crop-confirm').click()
            page.locator('#upload-preview-area').wait_for(state='visible')
            assert 'screenshot.png' in page.locator('#upload-file-state').inner_text()
            assert page.evaluate("window.testStream.getTracks().every(t=>t.readyState==='ended')")
            page.evaluate('clearInterval(window.testTimer)')
            page.screenshot(path=str(tmp_path/'dialog-desktop.png'))
            page.locator('#upload-submit').click()
            page.get_by_text('截图已保存，视觉审查尚未配置。',exact=True).wait_for()
            url=page.locator('.screenshot-card > img').first.get_attribute('src')
            for _ in range(7):
                response=page.request.post(base+'/api/screenshot-uploads?filename=sample.png',headers={'X-CodePilot':'layout-inspector','Content-Type':'image/png'},data=sample.read_bytes())
                assert response.ok
            page.goto(base+'/#/images')
            page.wait_for_function("() => document.querySelectorAll('.screenshot-card').length === 8")
            cards=page.locator('.screenshot-card')
            page.set_viewport_size({'width':1600,'height':1000})
            assert page.locator('.screenshot-grid').evaluate("el=>getComputedStyle(el).gridTemplateColumns.split(' ').length") == 4
            page.set_viewport_size({'width':1280,'height':900})
            page.wait_for_timeout(500)
            assert page.locator('.screenshot-grid').evaluate("el=>getComputedStyle(el).gridTemplateColumns.split(' ').length") == 3
            assert page.locator('.app-shell > .sidebar').is_visible()
            assert page.locator('.topbar').is_visible()
            assert page.locator('.screenshot-module').bounding_box()['x'] > 0
            assert page.locator('.screenshot-module').evaluate("el=>getComputedStyle(el).position") != 'fixed'
            assert page.locator('.screenshot-module nav').count() == 0
            cards.first.hover()
            page.wait_for_timeout(950)
            assert cards.first.locator('img').evaluate("el=>getComputedStyle(el).transform").startswith('matrix(1.04,')
            assert cards.first.locator('time').inner_text()
            assert cards.first.locator('time span').count() == 1
            assert cards.first.locator('time').evaluate("el=>getComputedStyle(el).fontStyle") == 'italic'
            assert cards.first.locator('time').evaluate("el=>getComputedStyle(el).fontSize") == '18px'
            assert cards.first.locator('.screenshot-card-corner').count() == 4
            assert cards.first.locator('.screenshot-card-node').count() == 2
            card_box=cards.first.bounding_box()
            info_box=cards.first.locator('.screenshot-card-info').bounding_box()
            assert abs(card_box['x']-info_box['x']) < 1
            assert abs(card_box['width']-info_box['width']) < 1
            page.screenshot(path=str(tmp_path/'grid-desktop.png'))
            cards.first.locator('.screenshot-open').click()
            page.locator('.screenshot-lightbox').wait_for(state='visible')
            assert page.locator('.screenshot-original img').get_attribute('src')
            page.locator('[data-close]').click()
            page.set_viewport_size({'width':390,'height':844})
            assert page.locator('.screenshot-module').evaluate('el=>el.scrollWidth<=el.clientWidth')
            assert page.locator('.screenshot-grid').evaluate("el=>getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(tmp_path/'grid-mobile.png'))
            page.set_viewport_size({'width':1280,'height':900})
            cards.first.locator('.screenshot-open').click()
            page.once('dialog',lambda dialog:dialog.accept())
            page.locator('[data-delete]').click()
            page.wait_for_function("() => document.querySelectorAll('.screenshot-card').length === 7")

            cards.first.hover()
            page.wait_for_timeout(800)
            trash=cards.first.locator('.screenshot-trash')
            assert trash.evaluate("el=>getComputedStyle(el).borderTopWidth") == '0px'
            trash.hover()
            page.wait_for_timeout(350)
            assert trash.locator('.trash-lid').evaluate("el=>getComputedStyle(el).transform") != 'none'
            trash.click()
            page.wait_for_function("() => document.querySelectorAll('.screenshot-card').length === 6")
            assert not page.locator('.screenshot-lightbox').is_visible()

            page.locator('[data-tool="upload"]').click();page.locator('.image-upload-dialog').wait_for(state='visible')
            page.set_viewport_size({'width':390,'height':844})
            page.screenshot(path=str(tmp_path/'dialog-mobile.png'))
            browser.close()
    finally:
        server.should_exit = True
        thread.join(5)
