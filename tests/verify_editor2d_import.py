"""Static HTML/JSX/TSX/Vue imports and source inspector synchronization."""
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
   page=browser.new_page(viewport={'width':1600,'height':1000});errors=[]
   page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{server.server_port}/editor-2d.html')
   page.locator('.ed2-source-editor').wait_for()
   assert page.locator('[data-inspect=html]').get_attribute('aria-selected')=='true'
   assert 'data-cp-id="button"' in page.locator('[data-selected-code]').inner_text()
   # Import with explicit warning confirmation; no script/handler execution.
   source='<style>.card{width:360px;height:200px;padding:20px;background:#abcdef}button{width:140px;height:44px;border-radius:12px}</style><section class="card"><h2>Hello import</h2><button onclick="window.PWN=1">Save</button></section><script>window.PWN=1</script>'
   page.get_by_role('button',name='导入代码',exact=True).click()
   page.get_by_role('textbox',name='导入源码').fill(source)
   page.get_by_role('button',name='解析预览',exact=True).click()
   page.get_by_text('识别到 3 个组件',exact=True).wait_for()
   assert page.get_by_role('button',name='导入画布',exact=True).is_disabled()
   page.locator('.ed2-import-consent input').check()
   page.get_by_role('button',name='导入画布',exact=True).click()
   assert page.locator('[data-node]').count()==3
   assert page.evaluate("window.PWN===undefined")
   assert not page.locator('[data-node] script').count()
   # Selection maps to exact source wrapper and edits return to canvas.
   button=page.locator('[data-node]').filter(has=page.locator(':scope > .cp-body > button'))
   button.click()
   assert 'Save' in page.locator('[data-selected-code]').inner_text()
   code=page.get_by_role('textbox',name='页面 HTML')
   original=code.input_value()
   code.fill(original.replace('Hello import','Updated HTML'))
   page.get_by_role('button',name='应用 HTML •',exact=True).click()
   page.get_by_text('识别到 3 个组件',exact=True).wait_for()
   if page.locator('.ed2-import-consent').is_visible():page.locator('.ed2-import-consent input').check()
   page.get_by_role('button',name='导入画布',exact=True).click()
   assert 'Updated HTML' in page.locator('.ed2-stage').inner_text()
   assert page.locator('[data-node]').count()==3
   page.get_by_role('button',name='撤销',exact=True).click()
   assert 'Hello import' in page.locator('.ed2-stage').inner_text()
   # New ordinary HTML added to the source is not silently skipped.
   current=page.get_by_role('textbox',name='页面 HTML').input_value()
   mixed=current.rsplit('</div>',1)[0]+'<button style="position:absolute;left:420px;top:20px;width:140px;height:44px">New source button</button></div>'
   result=page.evaluate("s=>CodePilot.editor2d.importSource({source:s,acceptWarnings:true})",mixed)
   assert result['committed'] and page.locator('[data-node]').count()==4
   assert 'New source button' in page.locator('.ed2-stage').inner_text()
   # Framework code is parsed, never executed. TS annotations accepted.
   react="export default function App(): JSX.Element { return <section style={{width:360,height:180,backgroundColor:'#abcdef'}}><h2>React static</h2><button onClick={()=>window.PWN=1}>Go</button></section> }"
   result=page.evaluate("s=>CodePilot.editor2d.importSource({source:s,format:'react'})",react)
   assert not result['committed'] and result['warnings']
   result=page.evaluate("s=>CodePilot.editor2d.importSource({source:s,format:'react',acceptWarnings:true})",react)
   assert result['committed']
   assert 'React static' in page.locator('.ed2-stage').inner_text()
   vue='<template><section style="width:360px;height:200px"><h2>Vue static</h2><p>{{ count }}</p><button @click="go">Go</button></section></template><script setup>window.PWN=1</script>'
   result=page.evaluate("s=>CodePilot.editor2d.importSource({source:s,format:'vue',acceptWarnings:true})",vue)
   assert result['committed'] and result['warnings']
   assert 'Vue static' in page.locator('.ed2-stage').inner_text()
   assert '[动态内容]' in page.locator('.ed2-stage').inner_text()
   assert page.evaluate("window.PWN===undefined")
   # Invalid source is transactional and size-bounded.
   before=page.locator('.ed2-stage').inner_text()
   for source,fmt in [('<template><div></template>','vue'),('export default ()=> <','react'),('x'*250001,'html')]:
    error=page.evaluate("async ({source,fmt})=>{try{await CodePilot.editor2d.importSource({source,format:fmt,acceptWarnings:true});return ''}catch(e){return e.message}}",{'source':source,'fmt':fmt})
    assert error
    assert page.locator('.ed2-stage').inner_text()==before
   # File import and source extension validation happen before file reading.
   page.get_by_role('button',name='导入代码',exact=True).click()
   page.get_by_label('源码文件').set_input_files({'name':'sample.jsx','mimeType':'text/plain','buffer':b'export default () => <button>File JSX</button>'})
   assert page.get_by_label('源码格式').input_value()=='react'
   page.get_by_role('button',name='解析预览',exact=True).click()
   page.get_by_text('识别到 1 个组件',exact=True).wait_for()
   if page.locator('.ed2-import-consent').is_visible():page.locator('.ed2-import-consent input').check()
   page.get_by_role('button',name='导入画布',exact=True).click()
   assert 'File JSX' in page.locator('.ed2-stage').inner_text()
   page.screenshot(path=str(out/'source-import-inspector.png'),full_page=True)
   assert not errors,errors
   browser.close();print('PASS: HTML import/sanitization, component highlight, code apply/undo, TSX/Vue static adapters, diagnostics, no script execution, malformed/size rejection, JSX file')
 finally:server.shutdown();server.server_close()
if __name__=='__main__':main()

