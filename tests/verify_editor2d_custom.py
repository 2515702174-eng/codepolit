from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading
from playwright.sync_api import sync_playwright
from verify_editor2d_media_effects import PNG
ROOT=Path(__file__).resolve().parents[1]
def main():
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(ROOT/'frontend')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1600,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   assert page.locator('.ed2-catalog [data-add]').count()==37
   assert page.locator('.ed2-catalog [data-add^=shape-]').count()==0
   page.locator('[data-resource=layers]').click()
   page.locator('[data-select=title]').click(modifiers=['Shift'])
   page.locator('[data-resource=custom]').click()
   page.locator('[data-group]').click()
   group=page.locator('.ed2-stage>[data-kind=container]').last
   assert page.locator('.ed2-stage [data-kind=container]').count()==3
   groupid=page.locator('.ed2-node.is-selected').get_attribute('data-node')
   assert page.locator(f'[data-node="{groupid}"] [data-node]').count()==2
   page.get_by_label('本地图片',exact=True).set_input_files({'name':'icon.png','mimeType':'image/png','buffer':PNG})
   page.wait_for_function('(id)=>document.querySelector(`[data-node="${id}"] img`)?.src.startsWith("data:image/")',arg=groupid)
   page.locator('[data-resource=layers]').click()
   page.locator(f'[data-select="{groupid}"]').click()
   page.locator('[data-resource=custom]').click()
   page.locator('[data-custom-view=animation]').click()
   page.locator('[data-inspect=properties]').click()
   page.locator('[data-style=motion]').select_option('bounce')
   page.locator('[data-style=trigger]').select_option('click')
   page.locator('[data-custom-view=compose]').click()
   page.get_by_label('自定义组件名称',exact=True).fill('图标按钮组合')
   page.locator('[data-save-custom]').click()
   page.get_by_role('button',name='图标按钮组合',exact=True).click()
   assert page.locator('.ed2-stage [data-kind=container]').count()==4
   page.locator('[data-ungroup]').click()
   assert page.locator('.ed2-stage [data-kind=container]').count()==3
   page.locator('[data-custom-view=shapes]').click()
   page.locator('[data-add=shape-star]').click()
   assert page.locator('.ed2-stage .cp-shape').count()==1
   page.locator('[data-act=export]').click()
   code=page.get_by_role('textbox',name='HTML 代码').input_value()
   assert 'data-cp-group' in code and 'clip-path:polygon' in code
   page.get_by_role('button',name='关闭',exact=True).click()
   result=page.evaluate('s=>CodePilot.editor2d.importSource({source:s,acceptWarnings:true})',code)
   assert result['committed']
   page.reload()
   page.locator('[data-resource=custom]').click()
   page.get_by_role('button',name='图标按钮组合',exact=True).wait_for()
   assert not errors,errors
   browser.close();print('PASS: multi select, group, animation trigger, save, reuse, ungroup, shapes, export/reimport, persistence')
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()
