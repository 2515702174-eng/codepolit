"""Workspace acceptance with isolated databases, real Chrome and scanner."""
import socket
import threading
import time
from pathlib import Path
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from backend.main import create_app

@pytest.mark.browser
def test_project_workspace_browser(tmp_path,target):
    sock=socket.socket();sock.bind(('127.0.0.1',0));port=sock.getsockname()[1];sock.close()
    app=create_app(tmp_path,allow_loopback=True)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    base=f'http://127.0.0.1:{port}/';out=Path('test-results/projects');out.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page();errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
            page.goto(base+'#/register');page.locator('[name=username]').fill('workspace@example.org');page.locator('[name=password]').fill('Secure123');page.locator('button[type=submit]').click();page.wait_for_url('**/#/start')
            page.goto(base+'#/projects');page.get_by_text('No projects yet',exact=True).wait_for()
            page.get_by_role('link',name='+ New Project',exact=True).click()
            page.locator('[name=name]').fill('Local Quality');page.locator('[name=url]').fill(target+'/healthy.html');page.locator('[name=technology]').fill('Static HTML')
            page.locator('#project-form button[type=submit]').click();page.wait_for_url('**/#/project?id=*&tab=overview');pid=page.url.split('id=')[1].split('&')[0]
            page.get_by_role('link',name='New Scan',exact=True).click();page.locator('#scan-url').wait_for()
            assert page.locator('#scan-url').input_value()==target+'/healthy.html'
            [el.press('Space') for el in page.locator('input[name=viewport]').all() if el.is_checked()];page.locator('input[name=viewport][value=desktop-1440]').press('Space')
            [el.press('Space') for el in page.locator('input[name=check]:enabled').all() if el.is_checked()];page.locator('input[name=check][value=text-clipping]').press('Space')
            page.locator('#start-scan-btn').click();page.wait_for_url('**/#/scan/progress')
            for _ in range(150):
                scans=page.request.get(base+'api/projects/'+pid+'/scans').json()['items']
                if scans and scans[0]['status'] not in ('queued','running'):break
                page.wait_for_timeout(500)
            assert scans and scans[0]['status']=='completed',scans
            assert scans[0]['projectId']==pid
            for width in (1440,1280,768,375):
                page.set_viewport_size({'width':width,'height':900})
                for path,label in [('#/projects','list')]+[('#/project?id='+pid+'&tab='+tab,tab) for tab in ('overview','scans','issues','settings')]:
                    page.goto(base+path);page.locator('#pw-content').wait_for();page.wait_for_function("() => document.querySelector('#pw-message')?.textContent === ''");page.wait_for_timeout(650)
                    page.screenshot(path=str(out/f'{label}-{width}.png'),full_page=True)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(width,label)
            page.goto(base+'#/project?id='+pid+'&tab=scans');page.get_by_role('button',name='查看报告',exact=True).click();page.wait_for_url('**/#/report');page.locator('.report-page, .report-layout, .page').first.wait_for()
            page.goto(base+'#/project?id='+pid+'&tab=settings');page.locator('[name=name]').fill('Renamed Workspace');page.locator('#project-form button[type=submit]').click();page.wait_for_url('**&tab=overview');page.get_by_role('heading',name='Renamed Workspace',exact=True).wait_for()
            page.goto(base+'#/projects');page.locator('[name=q]').fill('not-present');page.locator('#project-filters button').click();page.get_by_text('没有匹配项目',exact=True).wait_for()
            page.goto(base+'#/projects');page.get_by_role('button',name='Archive Project',exact=True).click();page.get_by_role('button',name='恢复项目',exact=True).wait_for()
            page.locator('[name=status]').select_option('active');page.locator('#project-filters button').click();page.get_by_text('没有匹配项目',exact=True).wait_for()
            page.goto(base+'#/projects');page.get_by_role('button',name='Delete Project',exact=True).click();page.get_by_role('button',name='取消',exact=True).click();assert page.get_by_role('link',name='Open Project',exact=True).count()==1
            page.get_by_role('button',name='Delete Project',exact=True).click();page.get_by_role('button',name='确认删除',exact=True).click();page.get_by_text('No projects yet',exact=True).wait_for()
            assert page.request.get(base+'api/scans/'+scans[0]['id']+'/report').status==200
            assert not errors,errors
            browser.close()
    finally:
        server.should_exit=True;thread.join(timeout=15)





