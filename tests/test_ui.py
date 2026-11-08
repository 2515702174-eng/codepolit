"""The actual existing frontend must submit and render a real browser report."""
from pathlib import Path
import socket
import threading
import time
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from backend.main import create_app


@pytest.mark.browser
def test_existing_ui_runs_scan_and_restores_report(tmp_path,target):
    sock=socket.socket()
    sock.bind(('127.0.0.1',0))
    port=sock.getsockname()[1]
    sock.close()
    server=uvicorn.Server(uvicorn.Config(create_app(tmp_path,allow_loopback=True),host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started: break
            time.sleep(.05)
        assert server.started
        output=Path('test-results/screenshots')
        output.mkdir(parents=True,exist_ok=True)
        with sync_playwright() as pw:
            chrome=Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
            browser=pw.chromium.launch(headless=True,channel='chrome' if chrome.exists() else None,chromium_sandbox=True)
            try:
                page=browser.new_page(viewport={'width':1440,'height':1000})
                page.emulate_media(reduced_motion='reduce')
                errors=[]
                page.on('pageerror',lambda err:errors.append(str(err)))
                page.goto(f'http://127.0.0.1:{port}/#/scan/new')
                page.get_by_role('link',name='创建新账号',exact=True).click()
                page.locator('[name="username"]').fill('deploy_check')
                page.locator('[name="password"]').fill('Abc123')
                page.get_by_role('button',name='注册并登录',exact=True).click()
                page.wait_for_url('**/#/dashboard')
                page.goto(f'http://127.0.0.1:{port}/#/account')
                page.get_by_role('button',name='退出登录',exact=True).wait_for()
                page.screenshot(path=str(output/'account-desktop.png'),full_page=True)
                page.goto(f'http://127.0.0.1:{port}/#/scan/new')
                page.locator('#scan-url').fill(target+'/broken.html')
                page.locator('#scan-name').fill('响应式首页回归')
                page.locator('#start-scan-btn').click()
                link=page.get_by_role('link',name='查看真实报告',exact=False)
                link.wait_for(timeout=60000)
                link.click()
                try:
                    page.get_by_text('采样证据与覆盖说明',exact=True).wait_for(timeout=10000)
                except Exception:
                    page.screenshot(path=str(output/'failure.png'),full_page=True)
                    raise AssertionError({'errors':errors,'body':page.locator('body').inner_text()})
                assert page.locator('.finding-row').count()>0
                assert '来源：Playwright 几何采样' in page.locator('#report-detail').inner_text()
                count=page.locator('.finding-row').count()
                page.locator('.screenshot-disclosure summary').click()
                page.locator('.evidence-shot img').first.wait_for()
                page.locator('.evidence-shot img').evaluate_all('(imgs) => Promise.all(imgs.map(i => i.decode().catch(() => null)))')
                page.evaluate('document.activeElement.blur(); window.scrollTo(0,0)')
                page.screenshot(path=str(output/'report-desktop.png'),full_page=True,animations='disabled')
                page.reload()
                page.locator('.finding-row').first.wait_for()
                assert page.locator('.finding-row').count()==count
                page.set_viewport_size({'width':375,'height':812})
                page.evaluate('document.activeElement.blur(); window.scrollTo(0,0)')
                page.screenshot(path=str(output/'report-mobile.png'),full_page=True,animations='disabled')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.goto(f'http://127.0.0.1:{port}/#/scan/new')
                page.locator('#scan-url').wait_for()
                assert not page.locator('#scan-simulate').is_visible()
                assert not page.locator('[data-nav="fix"]').is_visible()
                page.screenshot(path=str(output/'new-scan-mobile.png'),full_page=True,animations='disabled')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.set_viewport_size({'width':1440,'height':1000})
                page.goto(f'http://127.0.0.1:{port}/#/dashboard')
                page.get_by_text('最近审查',exact=True).wait_for()
                page.screenshot(path=str(output/'dashboard-desktop.png'),full_page=True,animations='disabled')
                page.goto(f'http://127.0.0.1:{port}/#/history')
                page.locator('#history-search').fill('响应式首页回归')
                page.get_by_role('cell',name='响应式首页回归',exact=True).wait_for()
                page.reload()
                page.get_by_role('cell',name='响应式首页回归',exact=True).wait_for()
                page.once('dialog',lambda dialog:dialog.accept())
                page.get_by_role('button',name='删除',exact=True).click()
                page.get_by_text('暂无审查记录',exact=True).wait_for()
                page.goto(f'http://127.0.0.1:{port}/#/account')
                page.get_by_role('button',name='退出登录',exact=True).click()
                page.get_by_role('button',name='登录',exact=True).wait_for()
                page.set_viewport_size({'width':390,'height':844})
                page.screenshot(path=str(output/'login-mobile.png'),full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.locator('[name="username"]').fill('deploy_check')
                page.locator('[name="password"]').fill('Abc123')
                page.get_by_role('button',name='登录',exact=True).click()
                page.wait_for_url('**/#/dashboard')
                page.goto(f'http://127.0.0.1:{port}/#/account')
                page.get_by_role('button',name='退出登录',exact=True).wait_for()
                page.goto(f'http://127.0.0.1:{port}/#/history')
                page.reload()
                page.get_by_text('暂无审查记录',exact=True).wait_for()
                assert not errors,errors
            finally:
                browser.close()
    finally:
        server.should_exit=True
        thread.join(timeout=10)
