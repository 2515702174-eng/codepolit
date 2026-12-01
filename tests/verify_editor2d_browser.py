"""Self-contained browser verification: synthetic 2D editor only, no production data."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import threading
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'test-results' / 'editor-2d'
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    handler=partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend'))
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1512,'height':1000})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
            page.locator('[data-node="button"]').wait_for()
            def point(x,y):
                box=page.locator('.ed2-stage').bounding_box()
                scale=box['width']/1000
                return box['x']+x*scale,box['y']+y*scale
            def start(id='button',hold=420):
                box=page.locator(f'[data-node="{id}"]').bounding_box()
                page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2)
                page.mouse.down();page.wait_for_timeout(hold)
            def move(x,y):
                page.mouse.move(*point(x,y),steps=8)
            def reset():
                page.reload();page.locator('[data-node="button"]').wait_for()
            # Pointer hold starts dragging immediately.
            start(hold=0);move(350,384);page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.style.left')!='28px'
            page.get_by_role('button',name='撤销',exact=True).click()
            # Partial crossing warns and rolls back on release.
            start();move(400,384)
            assert 'is-conflict' in page.locator('[data-node="button"]').get_attribute('class')
            page.screenshot(path=str(OUT/'crossing.png'),full_page=True)
            page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.style.left')=='28px'
            # Complete exit to page root, then undo and redo.
            start();move(178,594)
            assert 'is-conflict' not in page.locator('[data-node="button"]').get_attribute('class')
            page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.parentElement.className')=='ed2-stage'
            page.get_by_role('button',name='撤销',exact=True).click()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.parentElement.dataset.node')=='panel-a'
            page.get_by_role('button',name='重做',exact=True).click()
            assert page.locator('.ed2-parent').inner_text()=='页面画布'
            page.set_viewport_size({'width':1280,'height':1000})
            reset()
            # Camera panning does not change component coordinates.
            work=page.locator('.ed2-work').bounding_box()
            page.mouse.move(work['x']+work['width']/2,work['y']+work['height']/2)
            page.mouse.down(button='middle');page.mouse.move(work['x']+work['width']/2-40,work['y']+work['height']/2+12);page.mouse.up(button='middle')
            start();move(680,384);page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.parentElement.dataset.node')=='panel-b'
            box=page.locator('[data-node="button"]').bounding_box()
            assert abs(box['x']-point(600,0)[0])<=2,box
            # Export retains hierarchy, and undo restores parent.
            page.get_by_role('button',name='导出 HTML',exact=True).click()
            with page.expect_download() as d:page.get_by_role('button',name='下载 HTML',exact=True).click()
            path=OUT/'scene.html';d.value.save_as(path)
            exported=path.read_text(encoding='utf-8')
            assert exported.startswith('<!doctype html>') and 'left:50px' in exported
            page.get_by_role('button',name='关闭',exact=True).click()
            page.get_by_role('button',name='撤销',exact=True).click()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.parentElement.dataset.node')=='panel-a'
            reset();start();move(178,181)
            assert 'is-conflict' in page.locator('[data-node="button"]').get_attribute('class')
            assert 'is-conflict' in page.locator('[data-node="title"]').get_attribute('class')
            page.mouse.up()
            # Cancellation restores geometry.
            reset();start();move(250,400);page.keyboard.press('Escape');page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.style.left')=='28px'
            # Child position changes when moving the parent.
            reset();parent=page.locator('[data-node="panel-a"]').bounding_box()
            page.mouse.move(parent['x']+12,parent['y']+12);page.mouse.down();page.wait_for_timeout(420)
            page.mouse.move(parent['x']+22,parent['y']+22);page.mouse.up()
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.style.left')=='28px'
            # Property editing and keyboard movement.
            page.get_by_role('tab',name='图层',exact=True).click();page.locator('[data-select="button"]').click()
            page.locator('[data-inspect="properties"]').click()
            page.locator('[data-field="text"]').fill('了解更多');page.locator('[data-field="text"]').press('Tab')
            assert '了解更多' in page.locator('[data-node="button"]').inner_text()
            page.get_by_role('tab',name='图层',exact=True).click();page.locator('[data-select="button"]').click();page.keyboard.press('ArrowRight')
            assert page.locator('[data-field="x"]').input_value()=='29'
            page.screenshot(path=str(OUT/'desktop.png'),full_page=True)
            for width in (1280,768,375):
                page.set_viewport_size({'width':width,'height':1000})
                page.wait_for_timeout(50)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
                page.screenshot(path=str(OUT/f'width-{width}.png'),full_page=True)
            assert not errors,errors
            # Verify actual workspace route with synthetic API replies; no backend/data access.
            def fake_api(route):
                path=route.request.url.split('/api/',1)[-1]
                data={'id':1,'username':'editor_test'} if path=='auth/me' else {'items':[]} if path=='history' else {}
                route.fulfill(status=200,content_type='application/json',body=json.dumps(data))
            page.route('**/api/**',fake_api)
            page.set_viewport_size({'width':1512,'height':1000})
            page.goto(f'http://127.0.0.1:{server.server_port}/#/editor-2d')
            page.locator('.ed2-stage').wait_for()
            assert not page.locator('#sidebar').is_visible()
            page.screenshot(path=str(OUT/'workspace.png'),full_page=True)
            # Leaving mid-hold cancels the timer and detaches handlers.
            start(hold=60)
            page.evaluate("location.hash='#/settings'")
            page.wait_for_timeout(500);page.mouse.up()
            assert not page.locator('body').evaluate("e=>e.classList.contains('ed2-open')")
            page.evaluate("location.hash='#/editor-2d'")
            page.locator('.ed2-stage').wait_for()
            assert page.locator('.ed2-stage').count()==1
            assert page.locator('[data-node="button"]').evaluate('(e)=>e.style.left')=='28px'
            assert not errors,errors
            browser.close()
            print('PASS: long press, boundaries, overlap, reparent, history, export, scroll, cancel, group, properties, keyboard and responsive layout')
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':main()
