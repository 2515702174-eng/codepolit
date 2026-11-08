"""Dashboard layout and honest state/count presentation using isolated data."""
from io import BytesIO
import socket
import threading
import time
import pytest
import uvicorn
from PIL import Image
from playwright.sync_api import sync_playwright
from backend.main import create_app


@pytest.mark.browser
def test_dashboard_states_layout_and_navigation(tmp_path):
    app=create_app(tmp_path/'data')
    listener=socket.socket(); listener.bind(('127.0.0.1',0)); port=listener.getsockname()[1]; listener.close()
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='error'))
    thread=threading.Thread(target=server.run,daemon=True); thread.start()
    try:
        for _ in range(100):
            if server.started: break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='msedge')
            page=browser.new_page(viewport={'width':1440,'height':1000})
            base=f'http://127.0.0.1:{port}'
            user=page.request.post(base+'/api/auth/register',headers={'X-CodePilot':'layout-inspector'},data={'username':'deploy_check','password':'Abc123'}).json()
            page.goto(base+'/#/dashboard')
            page.get_by_text('还没有审查记录',exact=True).wait_for()
            out=BytesIO(); Image.new('RGB',(12,8),'blue').save(out,format='PNG')
            shot=page.request.post(base+'/api/screenshot-uploads?filename=test.png',headers={'X-CodePilot':'layout-inspector','Content-Type':'image/png'},data=out.getvalue()).json()
            saved=app.state.repo.get(shot['id']); saved['createdAt']='2026-11-03T08:00:00Z'; app.state.repo.save(saved)
            long_url='https://example.com/'+('long-path/'*20)+'?a="quoted"&b=2'
            for index,(status,hour) in enumerate([('completed',10),('completed',9),('failed',7),('running',6),('partial',5)]):
                findings=[{'id':'f1','ruleId':'occlusion','type':'occlusion','severity':'medium','viewport':{'id':'desktop-1440'}},{'id':'f2','ruleId':'occlusion','type':'occlusion','severity':'low','viewport':{'id':'mobile-390'}}] if index==0 else []
                app.state.repo.save(dict(id=hex(index+10)[2:]*32,ownerId=user['id'],name='审查 <img src=x>' if index==0 else '任务 '+str(index),url=long_url if index==0 else 'https://example.com',createdAt=f'2026-11-03T{hour:02}:00:00Z',status=status,findings=findings,viewports=['desktop-1440','mobile-390'],checks=['occlusion'],failureReason='连接失败' if status=='failed' else ''))
            page.reload()
            page.locator('.dash-history .list-item').first.wait_for()
            assert page.locator('.dash-history .list-item').count()==5
            assert page.locator('.list-item-sub').first.get_attribute('title')==long_url
            assert page.locator('img[src="x"]').count()==0
            assert page.locator('.has-issues .dash-issue-count').inner_text()=='2 个问题'
            assert page.locator('[data-metric="tasks"]').inner_text()=='6'
            assert page.locator('[data-metric="issues"]').inner_text()=='2'
            assert page.locator('[data-metric="zero-rate"]').inner_text()=='50%'
            assert page.locator('.dash-viewport-count').all_text_contents()==['1','1']
            assert page.locator('.aside-note').count()==0
            assert page.locator('.dash-tabs [aria-current="page"]').inner_text()=='最近审查'
            heights=page.locator('.dash-card').evaluate_all('(els)=>els.map(el=>el.getBoundingClientRect().height)')
            assert heights[0] > heights[1]  # Chart gets space; short cards stay compact.
            assert page.locator('[data-chart-view="current"]').get_attribute('aria-pressed') == 'true'
            assert page.locator('.review-chart-bar[data-check-id="occlusion"]').get_attribute('data-count') == '2'
            page.locator('[data-chart-view="history"]').click()
            assert page.locator('.review-chart-line').count() == 3
            assert page.locator('.review-chart-legend').is_visible()
            page.locator('[data-chart-view="current"]').click()
            actions=page.locator('.page-actions > a').evaluate_all('(els)=>els.map(el=>el.getBoundingClientRect().top)')
            assert max(actions)-min(actions)<1
            # An external completion/result change appears without a reload.
            current=app.state.repo.get('a'*32)
            current['findings'].append({'id':'f3','ruleId':'occlusion','type':'occlusion','severity':'critical','viewport':{'id':'desktop-1440'}})
            app.state.repo.save(current)
            page.locator('.review-chart-bar[data-count="3"]').wait_for(timeout=10000)
            assert page.locator('[data-chart-view="current"]').get_attribute('aria-pressed') == 'true'
            assert page.locator('[data-metric="issues"]').inner_text() == '3'
            page.locator('.dash-report-button').first.hover()
            assert page.locator('.dash-report-button').first.evaluate("el=>getComputedStyle(el,'::after').animationName")=='dashboard-scan'
            page.screenshot(path=str(tmp_path/'dashboard-desktop.png'),animations='disabled',full_page=True)
            for width in [1024,768,390]:
                page.set_viewport_size({'width':width,'height':1000})
                page.wait_for_timeout(100)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
            page.screenshot(path=str(tmp_path/'dashboard-mobile.png'),animations='disabled',full_page=True)
            page.set_viewport_size({'width':1440,'height':1000})
            # A new AI task must replace the x-axis and reset to this review.
            # Its history must not include the traditional layout reviews.
            page.locator('[data-chart-view="history"]').click()
            design_id='d'*32
            design=dict(id=design_id,ownerId=user['id'],name='排版专项',url='https://example.com',
                        createdAt='2026-11-03T11:00:00Z',status='running',module='geometry',
                        checks=['typography-patterns','redundant-copy'],viewports=['desktop-1440'],findings=[])
            app.state.repo.save(design)
            page.locator('.review-chart-bar[data-check-id="typography-patterns"]').wait_for(state='attached',timeout=10000)
            assert page.locator('[data-chart-view="current"]').get_attribute('aria-pressed') == 'true'
            assert page.locator('.review-chart-bar').count() == 2
            assert page.locator('.review-chart-bar').first.get_attribute('data-count') == ''
            design.update(status='completed',findings=[{'id':'d1','ruleId':'typography-patterns','type':'typography-patterns','severity':'low','viewport':{'id':'desktop-1440'}}])
            app.state.repo.save(design)
            page.locator('.review-chart-bar[data-check-id="typography-patterns"][data-count="1"]').wait_for(timeout=10000)
            assert page.locator('.review-chart-bar[data-check-id="redundant-copy"]').get_attribute('data-count') == '0'
            page.locator('[data-chart-view="history"]').click()
            assert page.locator('.review-chart-line').count() == 3
            assert page.locator('.review-chart-svg circle').count() == 3  # One AI review, three levels.
            page.screenshot(path=str(tmp_path/'dashboard-ai-history.png'),animations='disabled',full_page=True)
            app.state.repo.delete(design_id)
            page.locator('.review-chart-bar[data-check-id="occlusion"]').wait_for(timeout=10000)
            current['checks']=['text-clipping','media-sizing','resource-failures','scroll-anomaly','box-model','table-overflow','click-target','motion-focus']
            app.state.repo.save(current)
            page.locator('.review-chart-bar[data-check-id="click-target"][data-count="3"]').wait_for(timeout=10000)
            assert page.locator('.review-chart-bar').count() == 8
            for width in [320,390,768,1440]:
                page.set_viewport_size({'width':width,'height':1000})
                page.wait_for_timeout(100)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),width
            page.screenshot(path=str(tmp_path/'dashboard-eight-checks.png'),animations='disabled',full_page=True)
            page.locator('[data-chart-view="history"]').click()
            page.screenshot(path=str(tmp_path/'dashboard-severity-history.png'),animations='disabled',full_page=True)
            page.locator('[data-scan-id="'+shot['id']+'"]').click()
            page.get_by_text('截图已保存，视觉审查尚未配置。',exact=True).wait_for()
            saved['createdAt']='2026-11-03T12:00:00Z'; app.state.repo.save(saved)
            page.goto(base+'/#/dashboard')
            page.locator('.dash-review-state').wait_for()
            assert page.locator('.dash-review-state').inner_text()=='截图已保存，视觉审查尚未配置。'
            assert page.locator('.dash-viewport-count').all_text_contents()==['—','—']
            assert page.locator('[data-metric="zero-rate"]').inner_text()=='50%'
            page.screenshot(path=str(tmp_path/'dashboard-screenshot-state.png'),animations='disabled',full_page=True)
            page.locator('.dash-tabs a[href="#/history"]').click()
            page.locator('#history-search').wait_for()
            browser.close()
    finally:
        server.should_exit=True; thread.join(5)
