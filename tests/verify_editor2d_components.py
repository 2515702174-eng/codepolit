"""Verify exported native HTML in a fresh page and in an existing host document."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'test-results'/'editor-2d'
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1512,'height':1000});errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   page.locator('.ed2-catalog').wait_for();assert page.locator('.ed2-catalog [data-add]').count()==37
   page.locator('[data-component-search]').fill('不存在')
   assert page.locator('.ed2-catalog [data-add]').count()==0
   page.locator('[data-component-search]').fill('')
   page.locator('[data-component-category]').select_option('表单')
   assert page.locator('.ed2-catalog [data-add]').count()==8
   page.locator('[data-component-category]').select_option('')
   # Shared property schema, undo/redo and HTML download.
   page.get_by_role('tab',name='图层',exact=True).click();page.locator('[data-select="button"]').click()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-style="radius"]').fill('22');page.locator('[data-style="radius"]').press('Tab')
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-style="background"]').fill('#336699');page.locator('[data-style="background"]').press('Tab')
   assert page.locator('[data-node="button"]').evaluate('e=>getComputedStyle(e).borderRadius')=='22px'
   page.get_by_role('button',name='撤销',exact=True).click()
   assert page.locator('[data-style="background"]').input_value()=='#0f766e'
   page.get_by_role('button',name='重做',exact=True).click()
   page.get_by_role('button',name='导出 HTML',exact=True).click()
   code=page.get_by_role('textbox',name='HTML 代码').input_value()
   assert '<style>' in code and '<button type="button">' in code and '<script' not in code
   with page.expect_download() as d:page.get_by_role('button',name='下载 HTML',exact=True).click()
   exported=OUT/'native-export.html';d.value.save_as(exported)
   full=exported.read_text(encoding='utf-8');assert full.startswith('<!doctype html>')
   native=browser.new_page();native.set_content(full)
   button=native.locator('button').first
   assert button.evaluate('e=>getComputedStyle(e).borderRadius')=='22px'
   assert button.evaluate('e=>getComputedStyle(e).backgroundColor')=='rgba(0, 0, 0, 0)'
   assert button.locator('..').locator('..').evaluate('e=>getComputedStyle(e).backgroundColor')=='rgb(51, 102, 153)'
   host=browser.new_page()
   host.set_content('<html><head><style>body{color:rgb(1,2,3)}.outside{padding:37px}</style></head><body><button class="outside">Host</button>'+code+'</body></html>')
   assert host.locator('.outside').evaluate('e=>getComputedStyle(e).padding')=='37px'
   page.get_by_role('button',name='关闭',exact=True).click()
   # Every factory renders in the editor and exports functional native controls.
   page.get_by_role('tab',name='组件',exact=True).click()
   for kind in ['input','select','checkbox','details','image','table','progress']:
    page.locator('[data-component-search]').fill(kind)
    page.locator(f'[data-add="{kind}"]').first.click()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-extra="value"]').fill('72');page.locator('[data-extra="value"]').press('Tab')
   page.get_by_role('button',name='导出 HTML',exact=True).click()
   code=page.get_by_role('textbox',name='HTML 代码').input_value()
   native.set_content(code)
   native.locator('input[type=text]').fill('works')
   native.locator('select').select_option(label='选项一')
   native.locator('input[type=checkbox]').focus();native.keyboard.press('Space')
   assert native.locator('input[type=checkbox]').is_checked()
   native.locator('summary').focus();native.keyboard.press('Enter')
   assert native.locator('details').get_attribute('open') is not None
   assert native.locator('progress').last.get_attribute('value')=='72'
   page.get_by_role('button',name='关闭',exact=True).click()
   page.locator('[data-component-search]').fill('')
   page.screenshot(path=str(OUT/'component-library.png'),full_page=True)
   page.reload();page.locator('.ed2-catalog').wait_for()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-style="radius"]').fill('22');page.locator('[data-style="radius"]').press('Tab')
   page.screenshot(path=str(OUT/'component-library-clean.png'),full_page=True)
   assert not errors,errors
   browser.close();print('PASS: searchable catalog, style edits/history, fragment/full HTML, host isolation, native form and disclosure behavior')
 finally:server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':main()

