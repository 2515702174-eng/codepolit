"""Login chooser and independent review/editor spaces with synthetic API responses."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import json,threading
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
def main():
 out=ROOT/'test-results'/'editor-2d';out.mkdir(parents=True,exist_ok=True)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1512,'height':1000},reduced_motion='reduce')
   state={'login':False,'history':0};errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   def api(route):
    path=route.request.url.split('/api/',1)[-1];status=200
    if path in ('auth/login','auth/register'):state['login']=True
    if path=='auth/me' and not state['login']:status=401;data={'detail':'login required'}
    elif path.startswith('auth/'):data={'id':1,'username':'layout_tester','createdAt':1700000000}
    elif path=='history':state['history']+=1;data={'items':[]}
    else:data={}
    route.fulfill(status=status,content_type='application/json',body=json.dumps(data))
   page.route('**/api/**',api)
   base=f'http://127.0.0.1:{server.server_port}/'
   page.goto(base+'#/login');page.locator('[name=username]').fill('layout_tester')
   page.locator('[name=password]').fill('Browser12')
   page.locator('button[type=submit]').click();page.wait_for_url('**/#/start')
   page.locator('.product-start-choices').wait_for()
   assert not page.locator('#sidebar').is_visible()
   assert state['history']==0
   links=page.locator('.product-choice')
   assert links.count()==2
   assert links.nth(0).bounding_box()['x']<links.nth(1).bounding_box()['x']
   page.screenshot(path=str(out/'product-chooser.png'),full_page=True)
   page.get_by_role('link',name='进入页面审查',exact=True).click()
   page.locator('#page-title').get_by_text('总览',exact=True).wait_for()
   assert page.locator('#sidebar').is_visible()
   assert state['history']>0
   page.get_by_role('link',name='切换功能区',exact=True).click()
   page.locator('.product-start').wait_for()
   count=state['history']
   page.get_by_role('link',name='进入2D搭建',exact=True).click()
   page.locator('.ed2-stage').wait_for()
   assert state['history']==count
   assert not page.locator('#sidebar').is_visible()
   assert not page.locator('.topbar').is_visible()
   assert page.locator('.ed2').bounding_box()=={'x':0,'y':0,'width':1512,'height':1000}
   page.screenshot(path=str(out/'docked-editor.png'),full_page=True)
   page.get_by_role('link',name='← 功能选择',exact=True).click()
   page.locator('.product-start').wait_for()
   assert not page.locator('body').evaluate("e=>e.classList.contains('ed2-open')")
   page.goto(base);page.locator('.product-start').wait_for()
   page.set_viewport_size({'width':375,'height':850})
   assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
   page.screenshot(path=str(out/'product-chooser-mobile.png'),full_page=True)
   assert not errors,errors
   browser.close();print('PASS: login chooser, review/editor isolation, no history dependency, return, root entry, narrow layout')
 finally:
  server.shutdown();server.server_close();thread.join(timeout=5)
if __name__=='__main__':main()

