from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   # Explicit hand tool cannot resize a selected component.
   node=page.locator('[data-node=button]');initial=node.evaluate('e=>[e.style.left,e.style.top,e.style.width,e.style.height]')
   page.locator('[data-hand]').click()
   handle=page.locator('[data-handle=se]').bounding_box();old=page.locator('.ed2-stage').evaluate('e=>e.style.transform')
   page.mouse.move(handle['x']+4,handle['y']+4);page.mouse.down();page.mouse.move(handle['x']+54,handle['y']+44,steps=5);page.mouse.up()
   assert node.evaluate('e=>[e.style.left,e.style.top,e.style.width,e.style.height]')==initial
   assert page.locator('.ed2-stage').evaluate('e=>e.style.transform')!=old
   page.locator('[data-select-tool]').click()
   # Native right scrollbar and wheel share the camera position.
   page.locator('[data-scale-nodes]').uncheck()
   page.locator('[data-canvas-size=height]').fill('2400');page.locator('[data-apply-canvas]').click()
   page.get_by_label('滚轮操作',exact=True).select_option('scroll')
   bar=page.get_by_label('画布垂直滚动',exact=True)
   old=page.locator('.ed2-stage').evaluate('e=>e.style.transform')
   bar.evaluate('e=>e.scrollTop=400');page.wait_for_timeout(100)
   assert page.locator('.ed2-stage').evaluate('e=>e.style.transform')!=old
   assert abs(bar.evaluate('e=>e.scrollTop')-400)<2
   old=page.locator('.ed2-stage').evaluate('e=>e.style.transform')
   box=page.locator('.ed2-work').bounding_box();page.mouse.move(box['x']+box['width']/2,box['y']+box['height']/2);page.mouse.wheel(0,150);page.wait_for_timeout(100)
   assert page.locator('.ed2-stage').evaluate('e=>e.style.transform')!=old
   page.locator('[data-scale-nodes]').check()
   page.locator('[data-device]').select_option('390,844')
   assert page.locator('.ed2-stage').evaluate('e=>e.style.width')=='390px'
   page.locator('[data-canvas-size=width]').fill('430')
   page.locator('[data-apply-canvas]').click()
   assert page.locator('.ed2-stage').evaluate('e=>e.style.width')=='430px'
   page.locator('[data-act=undo]').click()
   assert page.locator('.ed2-stage').evaluate('e=>e.style.width')=='390px'
   page.locator('[data-inspect=properties]').click()
   page.locator('[data-bind=kind]').select_option('request')
   page.locator('[data-bind=url]').fill('https://example.test/api');page.locator('[data-bind=url]').press('Tab')
   page.locator('[data-bind=method]').select_option('POST')
   page.locator('[data-bind=body]').fill('{"item":1}');page.locator('[data-bind=body]').press('Tab')
   page.locator('[data-act=export]').click()
   code=page.get_by_role('textbox',name='HTML 代码').input_value()
   assert 'data-cp-action' in code and 'fetch(' in code
   page.get_by_role('button',name='关闭',exact=True).click()
   result=page.evaluate('s=>CodePilot.editor2d.importSource({source:s,acceptWarnings:true})',code)
   assert result['committed']
   exported=browser.new_page()
   requests=[]
   def reply(route):
    requests.append(route.request);route.fulfill(status=200,content_type='application/json',body='{}',headers={'Access-Control-Allow-Origin':'*'})
   exported.route('https://example.test/api',reply)
   exported.set_content(code)
   exported.get_by_role('button',name='查看详情',exact=True).click()
   exported.get_by_role('status').filter(has_text='请求成功').wait_for()
   assert requests[-1].method=='POST' and requests[-1].post_data=='{"item":1}'
   assert not errors,errors
   browser.close();print('PASS: presets, custom dimensions, undo, action export/reimport, POST JSON runtime')
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
