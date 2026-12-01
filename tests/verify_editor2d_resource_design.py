"""Visual component resources and immediate drag interaction."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'test-results'/'editor-2d';out.mkdir(parents=True,exist_ok=True)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1512,'height':1000});errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   page.locator('.ed2-catalog').wait_for()
   assert page.get_by_role('tab',name='组件',exact=True).get_attribute('aria-selected')=='true'
   assert page.locator('.ed2-component-preview').count()==37
   assert not page.locator('.ed2-notice').count()
   assert not page.locator('.ed2-legend').count()
   assert not page.locator('.ed2-toolbar small').count()
   assert not page.locator('.ed2-panel-content > p').count()
   assert not page.locator('.ed2-status').is_visible()
   page.locator('[data-component-search]').fill('描边按钮')
   assert page.locator('.ed2-catalog [data-add]').count()==1
   page.locator('.ed2-catalog [data-add]').click()
   assert page.locator('[data-style="borderWidth"]').input_value()=='1'
   assert page.locator('[data-style="background"]').input_value()=='transparent'
   page.get_by_role('button',name='撤销',exact=True).click()
   page.locator('[data-component-search]').fill('')
   # Drag palette button directly to the page, no intermediate insertion/click.
   tile=page.locator('[data-add="button"]').first.bounding_box()
   stage=page.locator('.ed2-stage').bounding_box();scale=stage['width']/1000
   page.mouse.move(tile['x']+tile['width']/2,tile['y']+35);page.mouse.down()
   page.mouse.move(stage['x']+700*scale,stage['y']+560*scale,steps=12)
   assert page.locator('.ed2-library-ghost').count()==1
   page.mouse.up();page.wait_for_timeout(60)
   assert page.locator('[data-node]').count()==7
   assert page.locator('.ed2-library-ghost').count()==0
   page.get_by_role('button',name='撤销',exact=True).click()
   # Press-and-move has no delay requirement.
   button=page.locator('[data-node="button"]');box=button.bounding_box()
   page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);page.mouse.down()
   assert 'is-dragging' in button.get_attribute('class')
   page.mouse.move(box['x']+box['width']/2+20*scale,box['y']+box['height']/2);page.mouse.up()
   assert button.evaluate('e=>e.style.left')=='48px'
   page.get_by_role('tab',name='图层',exact=True).click()
   assert page.locator('.ed2-tree').is_visible()
   assert page.locator('.ed2-library').is_hidden()
   page.locator('[data-select="button"]').click()
   page.get_by_role('tab',name='组件',exact=True).click()
   page.screenshot(path=str(out/'visual-library-redesign.png'),full_page=True)
   assert not errors,errors
   browser.close();print('PASS: visual catalog, variants, tabs, no helper copy, direct library drag, immediate canvas drag, undo')
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()


