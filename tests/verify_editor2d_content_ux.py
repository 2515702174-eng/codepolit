"""Navigation, runtime effects, local images and HTML round trips."""
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import threading,base64
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'test-results'/'editor-2d'
from io import BytesIO
from PIL import Image
_buffer=BytesIO();Image.new('RGB',(24,16),'#336699').save(_buffer,format='PNG');PNG=_buffer.getvalue()
class Handler(SimpleHTTPRequestHandler):
 def end_headers(self):
  self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
  super().end_headers()
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(ROOT/'frontend')))
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   browser=pw.chromium.launch(channel='chrome',headless=True)
   page=browser.new_page(viewport={'width':1680,'height':1050});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   page.locator('.ed2-catalog').wait_for()
   assert page.locator('[data-add="navbar"]').count()==1
   # Context deletion includes descendants and can be undone.
   before=page.locator('[data-node]').count()
   page.locator('[data-node="button"]').click(button='right')
   page.get_by_role('menuitem',name='删除组件').click()
   assert page.locator('[data-node]').count()==before-1
   page.locator('[data-act=undo]').click()
   assert page.locator('[data-node]').count()==before
   # Hand mode moves the whole canvas, leaving node coordinates alone.
   old=page.locator('.ed2-stage').evaluate('e=>e.style.transform')
   page.locator('[data-hand]').click()
   box=page.locator('[data-node="button"]').bounding_box()
   page.mouse.move(box['x']+8,box['y']+8);page.mouse.down();page.mouse.move(box['x']+58,box['y']+48,steps=5);page.mouse.up()
   assert page.locator('.ed2-stage').evaluate('e=>e.style.transform')!=old
   page.locator('[data-hand]').click()
   page.locator('[data-resource=layers]').click()
   page.locator('[data-select=panel-a]').click()
   page.locator('[data-resource=components]').click()
   # Local image input, embedded export and reimport.
   page.get_by_label('本地图片',exact=True).set_input_files({'name':'local.png','mimeType':'image/png','buffer':PNG})
   page.wait_for_function("()=>document.querySelector('.ed2-stage img')?.src.startsWith('data:image/')")
   assert page.locator('[data-node=panel-a] [data-kind=image]').count()==1
   page.locator('[data-inspect="properties"]').click()
   assert page.locator('[data-replace-image]').is_visible()
   with page.expect_file_chooser() as fc:page.locator('[data-replace-image]').click()
   fc.value.set_files({'name':'replacement.png','mimeType':'image/png','buffer':PNG})
   page.wait_for_function("()=>document.querySelector('[data-field=name]').value==='replacement'")
   page.locator('[data-style="objectFit"]').select_option('contain')
   page.get_by_role('button',name='导出 HTML',exact=True).click()
   code=page.get_by_role('textbox',name='HTML 代码').input_value()
   assert 'data:image/' in code
   page.get_by_role('button',name='关闭',exact=True).click()
   result=page.evaluate("s=>CodePilot.editor2d.importSource({source:s,acceptWarnings:true})",code)
   assert result['committed']
   assert page.locator('.ed2-stage img').count()>=1
   # Choice group settings and defaults.
   page.locator('[data-component-search]').fill('单选框');page.locator('[data-add="radio"]').click()
   page.locator('[data-choice="group"]').fill('plan');page.locator('[data-choice="group"]').press('Tab')
   page.locator('[data-choice="checked"]').check()
   assert page.locator('.ed2-stage input[type=radio]').get_attribute('name')=='plan'
   assert page.locator('.ed2-stage input[type=radio]').is_checked()
   # Native runtime export preview under the production CSP.
   page.locator('[data-component-search]').fill('标签切换')
   page.locator('[data-add="tabs"]').click()
   page.get_by_role('button',name='运行预览',exact=True).click()
   page.get_by_label('预览设备',exact=True).select_option('390px')
   assert page.locator('iframe[title="运行页面"]').evaluate('e=>e.style.width')=='390px'
   page.get_by_label('预览设备',exact=True).select_option('100%')
   frame=page.frame_locator('iframe[title="运行页面"]')
   frame.get_by_role('tab',name='详情',exact=True).click()
   assert frame.locator('[role=tabpanel]:visible').inner_text()=='详情的内容'
   page.get_by_role('button',name='关闭预览',exact=True).click()
   page.locator('[data-component-search]').fill('滑动轮播')
   page.locator('[data-add="carousel"]').click()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-style="autoplay"]').select_option('on')
   page.locator('[data-style="interval"]').fill('1');page.locator('[data-style="interval"]').press('Tab')
   page.get_by_role('button',name='运行预览',exact=True).click()
   frame=page.frame_locator('iframe[title="运行页面"]')
   frame.locator('[data-native-ready]').wait_for()
   frame.get_by_role('button',name='下一张',exact=True).click()
   page.wait_for_timeout(400)
   assert frame.get_by_role('button',name='第2张',exact=True).get_attribute('aria-current')=='true'
   frame.get_by_role('button',name='暂停',exact=True).click()
   assert frame.get_by_role('button',name='播放',exact=True).is_visible()
   page.get_by_role('button',name='关闭预览',exact=True).click()
   page.get_by_role('button',name='导出 HTML',exact=True).click()
   interactive=page.get_by_role('textbox',name='HTML 代码').input_value()
   page.get_by_role('button',name='关闭',exact=True).click()
   exported=browser.new_page(reduced_motion='reduce')
   exported.set_content(interactive)
   exported.get_by_role('button',name='下一张',exact=True).click()
   assert exported.get_by_role('button',name='第2张',exact=True).get_attribute('aria-current')=='true'
   exported.get_by_role('button',name='第1张',exact=True).click()
   track=exported.locator('.cp-carousel-track').bounding_box()
   exported.mouse.move(track['x']+track['width']*.85,track['y']+track['height']/2);exported.mouse.down()
   exported.mouse.move(track['x']+track['width']*.1,track['y']+track['height']/2,steps=8);exported.mouse.up()
   assert exported.get_by_role('button',name='第2张',exact=True).get_attribute('aria-current')=='true'
   exported.close()
   autoplay=browser.new_page(reduced_motion='no-preference')
   autoplay.set_content(interactive);autoplay.bring_to_front()
   autoplay.mouse.move(1500,800)
   autoplay.wait_for_function("()=>document.querySelectorAll('[data-slide]')[1].getAttribute('aria-current')==='true'",timeout=3500)
   autoplay.close()
   # Existing import -> properties text edit -> HTML reflects changes.
   result=page.evaluate("()=>CodePilot.editor2d.importSource({source:'<button style=\"width:160px;height:48px\">Old</button>',acceptWarnings:true})")
   assert result['committed']
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-field="text"]').fill('Edited');page.locator('[data-field="text"]').press('Tab')
   assert 'Edited' in page.locator('.ed2-stage').inner_text()
   page.locator('[data-inspect="html"]').click()
   assert '>Edited</button>' in page.get_by_role('textbox',name='页面 HTML').input_value()
   # Sticky behavior inside exported scrolling page, with a native nav.
   page.evaluate("()=>CodePilot.editor2d.importSource({source:'<main style=\"height:1800px;width:1000px\">Long page</main>',acceptWarnings:true})")
   page.locator('[data-component-search]').fill('导航栏');page.locator('[data-add="navbar"]').click()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-style="positionMode"]').select_option('sticky')
   page.get_by_role('button',name='运行预览',exact=True).click()
   frame=page.frame_locator('iframe[title="运行页面"]')
   root=frame.locator('[data-cp-export]')
   root.evaluate('e=>e.scrollTop=500');page.wait_for_timeout(100)
   sticky=frame.locator('[data-position="sticky"]')
   assert sticky.count()==1
   top=sticky.bounding_box()['y'];root_top=root.bounding_box()['y']
   assert abs(top-root_top)<3,(top,root_top)
   page.get_by_role('button',name='关闭预览',exact=True).click()
   # Paste/drop image handlers create embedded nodes; unsupported bytes fail safely.
   before=page.locator('[data-node]').count()
   page.locator('.ed2-work').evaluate("""(el,b64)=>{const data=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([data],'drop.png',{type:'image/png'}));el.dispatchEvent(new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt,clientX:700,clientY:500}));}""",base64.b64encode(PNG).decode())
   page.wait_for_function('(n)=>document.querySelectorAll("[data-node]").length>n',arg=before)
   page.locator('.ed2').focus()
   before=page.locator('[data-node]').count()
   page.locator('.ed2').evaluate("""(el,b64)=>{const data=Uint8Array.from(atob(b64),c=>c.charCodeAt(0));const dt=new DataTransfer();dt.items.add(new File([data],'paste.png',{type:'image/png'}));el.dispatchEvent(new ClipboardEvent('paste',{bubbles:true,cancelable:true,clipboardData:dt}));}""",base64.b64encode(PNG).decode())
   page.wait_for_function('(n)=>document.querySelectorAll("[data-node]").length>n',arg=before)
   page.get_by_label('本地图片',exact=True).set_input_files({'name':'fake.png','mimeType':'image/png','buffer':b'not an image'})
   page.get_by_text('文件内容不是支持的图片',exact=True).wait_for()
   page.locator('[data-inspect="properties"]').click()
   page.locator('[data-resource=custom]').click()
   page.locator('[data-custom-view=animation]').click()
   page.locator('[data-style="motion"]').select_option('breathe')
   assert page.locator('.ed2-node.is-selected').evaluate('e=>getComputedStyle(e).animationName').endswith('breathe')
   page.emulate_media(reduced_motion='reduce')
   assert page.locator('.ed2-node.is-selected').evaluate('e=>getComputedStyle(e).animationName')=='none'
   page.screenshot(path=str(OUT/'navigation-images-effects.png'),full_page=True)
   assert not errors,errors
   browser.close();print('PASS: upload/embed/reimport, runtime preview CSP, tabs, carousel, pause, sticky, imported text edits, image drop/paste, invalid image rejection')
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()




