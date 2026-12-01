"""Real Chromium checks against an isolated local server and temporary database."""
import threading
import socket
import time
from pathlib import Path
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from backend.main import create_app

@pytest.mark.browser
def test_user_center_responsive_browser(tmp_path):
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
    server=uvicorn.Server(uvicorn.Config(create_app(tmp_path),host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    evidence=Path('test-results/user-center');evidence.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{port}/#/register')
            page.locator('[name=username]').fill('ui@example.org');page.locator('[name=password]').fill('Secure123')
            page.locator('button[type=submit]').click();page.wait_for_url('**/#/start')
            for width in (1440,768,375):
                page.set_viewport_size({'width':width,'height':900})
                for section in ('profile','security','usage','ai','notifications','data','subscription'):
                    page.goto(f'http://127.0.0.1:{port}/#/account?section={section}')
                    page.locator('#uc-message').wait_for();page.wait_for_function("() => document.querySelector('#uc-message').textContent === ''")
                    page.wait_for_timeout(600)
                    page.screenshot(path=str(evidence/f'{section}-{width}.png'),full_page=True)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,section,page.evaluate('Array.from(document.querySelectorAll('+chr(34)+'*'+chr(34)+')).filter(e=>e.getBoundingClientRect().right>innerWidth).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right]).slice(0,20)'))
                    page.wait_for_timeout(600)
                    page.screenshot(path=str(evidence/f'{section}-{width}.png'),full_page=True)
                page.get_by_role('button',name='升级专业版').click()
                assert '即将开放' in page.locator('#uc-message').inner_text()
            page.goto(f'http://127.0.0.1:{port}/#/account?section=profile')
            page.locator('[name=nickname]').fill('浏览器昵称');page.locator('#profile-form button').click()
            page.wait_for_function("() => document.querySelector('#uc-message').textContent==='配置已保存'")
            page.reload();page.locator('[name=nickname]').wait_for();assert page.locator('[name=nickname]').input_value()=='浏览器昵称'
            assert not errors,errors
            browser.close()
    finally:
        server.should_exit=True;thread.join(timeout=15)



