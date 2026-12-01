"""Real browser tests for the full-window 2D camera and floating panels."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'test-results'/'editor-2d'
def main():
    OUT.mkdir(parents=True,exist_ok=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1512,'height':1000})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
            page.locator('.ed2-selection').wait_for()
            def scale():return page.locator('.ed2-stage').evaluate('e=>new DOMMatrix(getComputedStyle(e).transform).a')
            def zoom_point(x,y):
                box=page.locator('.ed2-stage').bounding_box();s=scale()
                return (x-box['x'])/s,(y-box['y'])/s
            bounds=page.locator('.ed2').bounding_box()
            assert bounds=={'x':0,'y':0,'width':1512,'height':1000},bounds
            assert page.locator('[data-handle]').count()==8
            assert page.locator('[data-handle="nw"]').evaluate("e=>getComputedStyle(e).backgroundColor")=='rgb(255, 255, 255)'
            # Cursor-centered wheel zoom, with constant-size selection handles.
            page.mouse.move(760,420)
            before=zoom_point(760,420);old=scale()
            page.mouse.wheel(0,-100);page.wait_for_timeout(120)
            after=zoom_point(760,420)
            assert scale()>old
            assert abs(before[0]-after[0])<.1 and abs(before[1]-after[1])<.1,(before,after)
            assert abs(page.locator('[data-handle="nw"]').bounding_box()['width']-8)<.1
            # Hide/reopen both panels from persistent toolbar controls.
            for side in ('left','right'):
                page.locator(f'[data-panel-close="{side}"]').click()
                assert page.locator(f'[data-panel="{side}"]').is_hidden()
                assert page.locator(f'[data-panel-toggle="{side}"]').get_attribute('aria-expanded')=='false'
                page.locator(f'[data-panel-toggle="{side}"]').click()
                assert page.locator(f'[data-panel="{side}"]').is_visible()
            # Docked panels reserve space and stay aligned to viewport edges.
            left=page.locator('[data-panel="left"]').bounding_box()
            right=page.locator('[data-panel="right"]').bounding_box()
            work=page.locator('.ed2-work').bounding_box()
            assert left['x']==0 and right['x']+right['width']==1512
            assert left['x']+left['width']<=work['x']
            assert work['x']+work['width']<=right['x']
            for side in ('left','right'):
                panel=page.locator(f'[data-panel="{side}"]');before=panel.bounding_box()
                grip=page.locator(f'[data-dock="{side}"]').bounding_box()
                page.mouse.move(grip['x']+4,grip['y']+80);page.mouse.down()
                page.mouse.move(grip['x']+4+(40 if side=='left' else -40),grip['y']+80,steps=5);page.mouse.up()
                assert abs(panel.bounding_box()['width']-before['width']-40)<1
            # Drag right dock closed, then reopen using the persistent divider.
            grip=page.locator('[data-dock="right"]').bounding_box()
            page.mouse.move(grip['x']+4,grip['y']+100);page.mouse.down()
            page.mouse.move(1510,grip['y']+100,steps=8);page.mouse.up()
            assert page.locator('[data-panel="right"]').is_hidden()
            grip=page.locator('[data-dock="right"]').bounding_box()
            page.mouse.move(grip['x']+4,grip['y']+100);page.mouse.down()
            page.mouse.move(grip['x']-220,grip['y']+100,steps=8);page.mouse.up()
            assert page.locator('[data-panel="right"]').is_visible()
            page.locator('[data-dock="right"]').focus();page.keyboard.press('Home')
            assert page.locator('[data-panel="right"]').is_hidden()
            page.keyboard.press('End')
            assert page.locator('[data-panel="right"]').is_visible()
            # Hide menus for uncluttered component manipulation.
            for side in ('left','right'):page.locator(f'[data-panel-close="{side}"]').click()
            page.locator('[data-camera="reset"]').click()
            page.locator('[data-camera="in"]').click()
            current=scale();assert abs(current-1.2)<.001
            # At 120%, 24 screen pixels should move exactly 20 document pixels.
            button=page.locator('[data-node="button"]');box=button.bounding_box()
            page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);page.mouse.down();page.wait_for_timeout(420)
            page.mouse.move(box['x']+box['width']/2+24,box['y']+box['height']/2);page.mouse.up()
            assert button.evaluate('e=>e.style.left')=='48px'
            # Resize via hollow corner at same zoom; change is undoable.
            handle=page.locator('[data-handle="se"]').bounding_box();old=button.bounding_box()
            page.mouse.move(handle['x']+4,handle['y']+4);page.mouse.down()
            page.mouse.move(handle['x']+28,handle['y']+16,steps=5);page.mouse.up()
            assert button.evaluate('e=>e.style.width')=='180px'
            assert button.evaluate('e=>e.style.height')=='58px'
            page.get_by_role('button',name='撤销',exact=True).click()
            assert button.evaluate('e=>e.style.width')=='160px'
            # Panning changes camera only.
            page.mouse.move(800,500);before=button.bounding_box()
            page.mouse.down(button='middle');page.mouse.move(840,520,steps=5);page.mouse.up(button='middle')
            after=button.bounding_box()
            assert abs(after['x']-before['x']-40)<1 and abs(after['y']-before['y']-20)<1
            assert button.evaluate('e=>e.style.left')=='48px'
            page.screenshot(path=str(OUT/'fullscreen-canvas.png'),full_page=True)
            # Fit reveals the whole page after zoom/pan.
            page.locator('[data-camera="fit"]').click()
            stage=page.locator('.ed2-stage').bounding_box();work=page.locator('.ed2-work').bounding_box()
            assert stage['x']>=0 and stage['y']>=work['y']
            assert stage['x']+stage['width']<=1512
            for side in ('left','right'):page.locator(f'[data-panel-toggle="{side}"]').click()
            page.screenshot(path=str(OUT/'fullscreen-panels.png'),full_page=True)
            page.set_viewport_size({'width':375,'height':850});page.wait_for_timeout(100)
            for side in ('left','right'):
                assert page.locator(f'[data-panel="{side}"]').is_hidden()
            page.locator('[data-camera="fit"]').click()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert page.locator('.ed2').bounding_box()['height']==850
            assert page.locator('[data-panel-toggle="left"]').is_visible()
            page.locator('[data-panel-toggle="left"]').click()
            assert page.locator('[data-panel="left"]').is_visible()
            page.locator('[data-panel-toggle="left"]').click()
            page.screenshot(path=str(OUT/'fullscreen-mobile.png'),full_page=True)
            assert not errors,errors
            browser.close()
            print('PASS: fullscreen, cursor zoom, constant hollow handles, docked/collapse/reopen/resize panels, scaled drag/resize, pan, fit, responsive')
    finally:
        server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':main()
