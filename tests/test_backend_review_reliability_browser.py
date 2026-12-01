import base64
from copy import deepcopy
import json
from pathlib import Path
import re
import socket
import threading
import time
import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from backend.main import create_app
from backend.backend_review.catalog import AVAILABLE
from backend.backend_review.reliability_catalog import RELIABILITY_RULES, RELIABILITY_EXAMPLES
from test_backend_review import DOC


@pytest.mark.browser
def test_reliability_workspace_import_quick_project_and_icons(tmp_path):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    server=uvicorn.Server(uvicorn.Config(create_app(tmp_path),host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True);thread.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    assert server.started
    base=f'http://127.0.0.1:{port}/';output=Path('test-results/reliability-ui');output.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page();errors=[];requests=[]
            page.on('pageerror',lambda err:errors.append(str(err)));page.on('request',lambda r:requests.append(r.url))
            assert page.request.post(base+'api/auth/register',headers={'X-CodePilot':'layout-inspector'},data={'username':'reliabilityui','password':'Secure123'}).status==200
            page.goto(base+'#/backend-reliability');page.locator('#br-form').wait_for()
            assert page.locator('[data-module]').count()==12
            assert page.locator('#br-quick-project').get_attribute('open') is not None
            # No naming step or separate page is required.
            page.locator('#br-project-url').fill('example.org')
            page.locator('#br-create-project').click()
            page.get_by_text('项目已创建并选中。请提交契约材料开始审查。',exact=True).wait_for()
            assert page.locator('#br-project').input_value()
            assert page.request.get(base+'api/projects').json()['items'][0]['name']=='example.org'
            page.locator('#br-quick-project summary').click()
            page.locator('#br-project-url').fill('')
            page.locator('#br-project-name').fill('Local backend')
            page.locator('#br-create-project').click()
            page.get_by_text('项目已创建并选中。请提交契约材料开始审查。',exact=True).wait_for()
            page.wait_for_function("() => document.querySelector('#br-project').selectedOptions[0].textContent === 'Local backend'")
            local=next(p for p in page.request.get(base+'api/projects').json()['items'] if p['name']=='Local backend')
            assert local['url']=='' and local['kind']=='materials'
            # Guard rejects forbidden names and sizes before reading any bytes.
            results=page.evaluate("""async () => {
              const cases=[['.env',1],['.ENV.local',1],['.env.json',1],['project.zip',1],['large.json',6*1024*1024]];
              const results=[];
              for (const [name,size] of cases) {
                let read=false;try { await CodePilot.reviewImport.read({name,size,text:async()=>{read=true;throw Error('must not read');}});results.push({blocked:false,read}); }
                catch (_) { results.push({blocked:true,read}); }
              }return results;
            }""")
            assert all(r['blocked'] and not r['read'] for r in results)
            page.locator('#br-import-file').set_input_files({'name':'openapi.json','mimeType':'application/json','buffer':json.dumps(DOC).encode()})
            page.get_by_text('已导入 openapi.json。',exact=False).wait_for()
            assert json.loads(page.locator('[name=contract]').input_value())==DOC
            assert page.request.get(base+'api/backend-reviews').json()['items']==[]
            materials=deepcopy(RELIABILITY_EXAMPLES);materials['deploymentPolicies'][0]['runAsRoot']=True
            bundle={'reviewGroup':'DATA_RELIABILITY','project':{'name':'Local backend'},'openapi':DOC,'materials':materials,'checks':[AVAILABLE]+[r['ruleId'] for r in RELIABILITY_RULES]}
            page.locator('#br-import-file').set_input_files({'name':'review.json','mimeType':'application/json','buffer':json.dumps(bundle).encode()})
            page.get_by_text('已导入 review.json。',exact=False).wait_for()
            # All UI glyphs come from the same 24px/1.75px registry.
            assert page.locator('[data-module] svg[viewBox="0 0 24 24"][stroke-width="1.75"]').count()==12
            assert page.locator('[data-nav=backend-reliability] svg').count()==1
            for index in range(1,13):
                page.locator('[data-module=B'+str(index)+']').click()
                assert page.locator('#br-editor h2 svg').count()==1
            page.locator('[data-module=B1]').click()
            for width in (1440,768,375):
                page.set_viewport_size({'width':width,'height':900});page.evaluate("window.scrollTo({top:0,behavior:'instant'})");page.wait_for_timeout(650)
                page.screenshot(path=str(output/f'workspace-{width}.png'),full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                if width==1440:
                    snapshot=re.sub(r'<script\b[^>]*>.*?</script>','',page.content(),flags=re.S)
                    for name in ('tokens.css','base.css','components.css','pages.css','backend-review.css'):
                        css=Path('frontend/css',name).read_text(encoding='utf-8')
                        snapshot=re.sub(r'<link[^>]+href="css/'+re.escape(name)+r'[^\"]*"[^>]*>',lambda _: '<style>'+css+'</style>',snapshot)
                    logo=base64.b64encode(Path('frontend/assets/logo/codepilot-logo.png').read_bytes()).decode()
                    snapshot=snapshot.replace('src="assets/logo/codepilot-logo.png"','src="data:image/png;base64,'+logo+'"')
                    (output/'inspection.html').write_text(snapshot,encoding='utf-8')
            page.locator('#br-submit-top').click();page.wait_for_url('**/#/backend-reliability?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.locator('.br-result[data-outcome=fail]').count()==1
            assert page.locator('.br-result[data-outcome=pass]').count()==12
            assert page.locator('.br-result header svg').count()==13
            page.reload();page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            page.set_viewport_size({'width':1440,'height':900});page.evaluate("window.scrollTo({top:0,behavior:'instant'})");page.wait_for_timeout(650)
            page.screenshot(path=str(output/'report.png'),full_page=True)
            page.goto(base+'#/backend-reliability?tab=history');page.locator('#br-history a').wait_for()
            assert page.locator('#br-history a').count()==1
            # Policy-only file: no URL or OpenAPI is invented, and skipped
            # contract-dependent checks remain visible as not_tested.
            page.goto(base+'#/backend-reliability');page.locator('#br-form').wait_for()
            policy_only={'reviewGroup':'DATA_RELIABILITY','project':{'name':'Local backend'},'materials':RELIABILITY_EXAMPLES}
            page.locator('#br-import-file').set_input_files({'name':'policies.json','mimeType':'application/json','buffer':json.dumps(policy_only).encode()})
            page.get_by_text('已导入 policies.json。',exact=False).wait_for()
            assert page.locator('[name=contract]').input_value()==''
            page.locator('#br-submit-top').click();page.wait_for_url('**/#/backend-reliability?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.locator('.br-result[data-outcome=not_tested]').count()==2
            assert page.locator('.br-result[data-outcome=pass]').count()==11
            page.goto(base+'#/backend-reliability');page.locator('#br-form').wait_for()
            single={'reviewGroup':'DATA_RELIABILITY','project':{'name':'Local backend'},'checks':[RELIABILITY_RULES[3]['ruleId']],'materials':{'consistencyPolicies':RELIABILITY_EXAMPLES['consistencyPolicies']}}
            page.locator('#br-import-file').set_input_files({'name':'single-check.json','mimeType':'application/json','buffer':json.dumps(single).encode()})
            page.get_by_text('已导入 single-check.json。',exact=False).wait_for()
            assert not page.locator('#br-contract-check').is_checked()
            assert page.locator('#br-selection').text_content()=='已选 1 项检查 · 专项材料'
            page.locator('#br-submit-top').click();page.wait_for_url('**/#/backend-reliability?id=*')
            page.get_by_text('报告已保存；刷新可恢复。',exact=True).wait_for()
            assert page.locator('.br-result[data-outcome=pass]').count()==1
            assert page.locator('.br-result[data-outcome=not_tested]').count()==0
            page.goto(base+'#/backend-review?tab=history');page.get_by_text('还没有后端审查任务。',exact=False).wait_for()
            assert page.locator('#br-history a').count()==0
            # Material-only projects remain editable and archivable in Projects.
            page.goto(base+'#/projects')
            row=page.locator('.pw-project').filter(has_text='Local backend')
            row.get_by_role('button',name='Archive Project',exact=True).click()
            row.get_by_role('button',name='恢复项目',exact=True).click()
            row.get_by_role('link',name='Edit Project',exact=True).click()
            page.locator('#project-form').wait_for()
            assert page.locator('#project-form [name=url]').get_attribute('required') is None
            page.locator('#project-form [name=name]').fill('Local backend renamed')
            page.locator('#project-form [type=submit]').click()
            page.get_by_role('heading',name='Local backend renamed',exact=True).wait_for()
            saved=page.request.get(base+'api/projects/'+local['id']).json()
            assert saved['kind']=='materials' and saved['url']==''
            assert not errors,errors
            assert all(url.startswith(base) or url.startswith('data:') for url in requests),requests
            browser.close()
    finally:server.should_exit=True;thread.join(timeout=15)
