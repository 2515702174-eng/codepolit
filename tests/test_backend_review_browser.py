import json
import re
import base64
import socket
import threading
import time
from pathlib import Path
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from backend.main import create_app


@pytest.mark.browser
def test_contract_review_browser(tmp_path):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    app=create_app(tmp_path)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    assert server.started
    base=f'http://127.0.0.1:{port}/';headers={'X-CodePilot':'layout-inspector'}
    output=Path('test-results/backend-review-ui');output.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page();errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
            assert page.request.post(base+'api/auth/register',headers=headers,data={'username':'reviewer','password':'Secure123'}).status==200
            assert page.request.post(base+'api/projects',headers=headers,data={'name':'Contract Demo','url':'https://example.org'}).status==201
            page.goto(base+'#/backend-review');page.locator('#br-form').wait_for()
            page.locator('[name=contract]').fill('{broken')
            page.locator('#br-form [type=submit]').click();page.get_by_text('创建失败：',exact=False).wait_for()
            doc={'openapi':'3.1.0','info':{'title':'Synthetic','version':'1'},'paths':{'/widgets':{'get':{}}}}
            page.locator('[name=contract]').fill(json.dumps(doc))
            assert page.locator('[data-module]').count()==8
            page.locator('#br-form [type=submit]').click();page.wait_for_url('**/#/backend-review?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            page.get_by_text('GET /widgets',exact=False).wait_for()
            url=page.url;page.reload();page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.url==url
            for width in (1440,375):
                page.set_viewport_size({'width':width,'height':900});page.screenshot(path=str(output/f'report-{width}.png'),full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.goto(base+'#/backend-review');page.locator('#br-history a').first.wait_for()
            page.locator('#br-history a').first.click();page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            # Each module keeps its own draft; templates require explicit user action.
            from test_backend_review_static import DOC
            from backend.backend_review.material_examples import EXAMPLES
            page.set_viewport_size({'width':1440,'height':900})
            page.goto(base+'#/backend-review');page.locator('#br-form').wait_for()
            page.locator('[name=contract]').fill(json.dumps(DOC))
            for index in range(1,9):
                page.locator('[data-module="A'+str(index)+'"]').click()
                page.get_by_text('查看格式示例',exact=True).click()
                page.locator('#br-example').click()
            agent=dict(EXAMPLES['agentPolicies'][0],grantedTools=['delete_all'])
            page.locator('#br-json summary').click()
            page.locator('#br-material').fill(json.dumps([agent]))
            page.locator('[data-module=A1]').click()
            assert '/widgets' in page.locator('#br-material').input_value()
            for width in (1440,768,375):
                page.set_viewport_size({'width':width,'height':900})
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.wait_for_timeout(600)
                page.screenshot(path=str(output/f'workbench-{width}.png'),full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if width==1440:
                    # Inspect the actually rendered synthetic session without
                    # persisting cookies or exposing an unauthenticated bypass.
                    snapshot=re.sub(r'<script\b[^>]*>.*?</script>','',page.content(),flags=re.S)
                    for name in ('tokens.css','base.css','components.css','pages.css','backend-review.css'):
                        css=Path('frontend/css',name).read_text(encoding='utf-8')
                        snapshot=re.sub(r'<link[^>]+href="css/'+re.escape(name)+r'[^\"]*"[^>]*>',lambda _: '<style>'+css+'</style>',snapshot)
                    logo=base64.b64encode(Path('frontend/assets/logo/codepilot-logo.png').read_bytes()).decode()
                    snapshot=snapshot.replace('src="assets/logo/codepilot-logo.png"','src="data:image/png;base64,'+logo+'"')
                    (output/'workbench-inspection.html').write_text(snapshot,encoding='utf-8')
            page.locator('#br-submit-top').click();page.wait_for_url('**/#/backend-review?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.locator('.br-result[data-outcome=fail]').count()==1
            assert page.locator('.br-result[data-outcome=pass]').count()==8
            page.get_by_role('heading',name='待复核发现 · 1',exact=True).wait_for()
            page.set_viewport_size({'width':1440,'height':900})
            page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
            page.wait_for_timeout(650)
            page.screenshot(path=str(output/'multi-check-report.png'),full_page=True)
            page.goto(base+'#/backend-review?tab=history');page.locator('#br-history a').first.wait_for()
            assert page.locator('#br-history a').count()==2
            page.goto(base+'#/projects');page.get_by_role('link',name='Open Project',exact=True).wait_for()
            assert not errors,errors
            browser.close()
    finally:
        server.should_exit=True;thread.join(timeout=15)


@pytest.mark.browser
def test_guided_materials_preserve_unknowns_and_round_trip(tmp_path):
    """A real form submission must expose a policy conflict, not assume safety."""
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(create_app(tmp_path),host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    assert server.started
    base=f'http://127.0.0.1:{port}/';headers={'X-CodePilot':'layout-inspector'}
    output=Path('test-results/guided-review-ui');output.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page();errors=[]
            page.on('pageerror',lambda err:errors.append(str(err)))
            assert page.request.post(base+'api/auth/register',headers=headers,data={'username':'guidedreview','password':'Secure123'}).status==200
            assert page.request.post(base+'api/projects',headers=headers,data={'name':'Local review','kind':'materials'}).status==201
            page.goto(base+'#/backend-reliability');page.locator('#br-form').wait_for()
            assert page.locator('#br-selection').text_content()=='已选 1 项检查 · 含结构读取'
            page.locator('[data-module=B10]').click()
            page.get_by_role('button',name='添加一条材料',exact=True).click()
            page.get_by_label('部署名称',exact=True).fill('local-api')
            # Unknown booleans must block submission, not silently become false.
            assert page.get_by_label('是否要求非 root 运行',exact=True).input_value()==''
            page.locator('#br-submit-top').click()
            page.get_by_text('创建失败：B10 材料 1 / 是否要求非 root 运行：请填写或核对',exact=True).wait_for()
            assert page.request.get(base+'api/backend-reviews').json()['items']==[]
            for key,value in {'nonRootRequired':'true','runAsRoot':'true','persistenceRequired':'false','persistenceConfigured':'false','backupRequired':'false','backupConfigured':'false','rollbackRequired':'false','rollbackConfigured':'false'}.items():
                page.locator('[data-guided-field="'+key+'"]').select_option(value)
            # Editing raw JSON updates the form; malformed input survives switching.
            page.locator('#br-json summary').click()
            saved=page.locator('#br-material').input_value()
            page.locator('#br-material').fill('{broken')
            page.locator('[data-module=B9]').click();page.locator('[data-module=B10]').click()
            assert page.locator('#br-material').input_value()=='{broken'
            assert not page.locator('#br-guided').is_visible()
            page.locator('#br-material').fill(saved)
            assert page.get_by_label('实际是否以 root 运行',exact=True).input_value()=='true'
            page.locator('#br-json summary').click()
            for width in (1440,768,390):
                page.set_viewport_size({'width':width,'height':900})
                if width==390:
                    page.get_by_label('选择要填写的专项',exact=True).select_option('B9')
                    page.get_by_role('heading',name='依赖与构建',exact=True).wait_for()
                    page.get_by_label('选择要填写的专项',exact=True).select_option('B10')
                    assert page.get_by_label('实际是否以 root 运行',exact=True).input_value()=='true'
                page.screenshot(path=str(output/f'guided-{width}.png'),full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#br-submit-top').click();page.wait_for_url('**/#/backend-reliability?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.locator('.br-result[data-outcome=fail]').count()==1
            assert page.locator('.br-result[data-outcome=not_tested]').count()==1
            # Nested list editor serializes real workflow objects, without JSON.
            page.goto(base+'#/backend-reliability');page.locator('#br-form').wait_for()
            page.get_by_role('button',name='添加一条材料',exact=True).click()
            page.get_by_label('业务流程名称',exact=True).fill('查询订单')
            page.get_by_role('button',name='添加流程中的接口',exact=True).click()
            page.get_by_label('请求方法',exact=True).select_option('GET')
            page.get_by_label('接口路径模板',exact=True).fill('/orders')
            assert json.loads(page.locator('#br-material').input_value())==[{'workflow':'查询订单','operations':[{'method':'GET','path':'/orders'}]}]
            assert not errors,errors
            browser.close()
    finally:
        server.should_exit=True;thread.join(timeout=15)
