"""Real-browser integration tests. Run explicitly with --run-browser."""
import time
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app


def scan(client,url,checks=None):
    if client.get('/api/auth/me').status_code==401:
        credentials={'username':'browser_tester','password':'Browser12'}
        response=client.post('/api/auth/register',json=credentials,headers={'X-CodePilot':'layout-inspector'})
        if response.status_code==409:
            response=client.post('/api/auth/login',json=credentials,headers={'X-CodePilot':'layout-inspector'})
        assert response.status_code==200,response.text
    body={'url':url,'viewports':['desktop-1440','mobile-375']}
    if checks: body['checks']=checks
    response=client.post('/api/scans',json=body,headers={'X-CodePilot':'layout-inspector'})
    assert response.status_code==202,response.text
    sid=response.json()['id']
    # Match ScanManager's 90 second task budget; Chromium cold start on Windows
    # can exceed the former 30 second test-only limit.
    for _ in range(450):
        result=client.get(f'/api/scans/{sid}').json()
        if result['status'] in ('completed','partial','failed','timeout','cancelled'):
            return client.get(f'/api/scans/{sid}/report').json()
        time.sleep(.2)
    pytest.fail('Browser task did not reach terminal state')


@pytest.mark.browser
def test_delayed_layout_settles_and_mobile_uses_device_environment(tmp_path,target):
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        report=scan(client,target+'/delayed.html',['layout-overflow','element-out-of-bounds'])
        assert report['scan']['status']=='completed',report
        # Mobile browsers may retain a wider scrollable document after initial overflow.
        # The delayed element itself must have reached its final, fitting geometry.
        assert not any(f['type']=='element-out-of-bounds' for f in report['findings']),report
        # Scroll attempts skipped at an already sampled position carry no new
        # readiness observation. Only actual snapshots participate here.
        coverage=[c for c in report['scan']['coverage'] if c.get('sampled', True)]
        assert coverage
        assert all(c['readiness']['stable'] for c in coverage)
        mobile=next(c for c in coverage if c['viewport']=='mobile-375')
        assert mobile['environment']['mobile'] and mobile['environment']['hasTouch']
        assert mobile['environment']['deviceScaleFactor'] > 1


@pytest.mark.browser
def test_real_defects_and_screenshot_persistence(tmp_path,target):
    app=create_app(tmp_path,allow_loopback=True)
    with TestClient(app) as client:
        # This test targets legacy overflow/occlusion rules, not the expanded default set.
        report=scan(client,target+'/broken.html',['layout-overflow','element-out-of-bounds','occlusion'])
        assert report['scan']['status']=='completed',report
        types={f['type'] for f in report['findings']}
        # Page overflow is one root cause; off-screen elements are merged into its
        # affected scopes; the covered button is the second finding.
        assert types=={'layout-overflow','occlusion'},report
        page=next(f for f in report['findings'] if f['ruleId']=='page-horizontal-overflow')
        assert page['evidence']['affected'],report
        assert any(f['selector']=='#critical' and f['type']=='occlusion' for f in report['findings'])
        screenshot=report['findings'][0]['evidence']['screenshot']
        response=client.get(screenshot)
        assert response.status_code==200 and response.content.startswith(b'\x89PNG')
        sid=report['scan']['id']
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        response=client.post('/api/auth/login',json={'username':'browser_tester','password':'Browser12'},headers={'X-CodePilot':'layout-inspector'})
        assert response.status_code==200
        assert client.get(f'/api/scans/{sid}/report').json()['findings']==report['findings']


@pytest.mark.browser
def test_legitimate_truncation_and_offcanvas_menu_are_quiet(tmp_path,target):
    # Negative fixtures: ellipsis/thumbnail/carousel clipping and a closed drawer
    # must not produce findings in any checked rule module.
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        for page_name in ('clip-soft.html','offscreen-menu.html'):
            report=scan(client,target+'/'+page_name)
            assert report['scan']['status']=='completed',report
            assert report['findings']==[],(page_name,report['findings'])


@pytest.mark.browser
def test_clipped_button_is_reported_as_suspected_clue(tmp_path,target):
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        # Legacy clipping remains supported and reports one clue per viewport.
        report=scan(client,target+'/clip-hard.html',['layout-overflow'])
        assert report['scan']['status']=='completed',report
        clipped=[f for f in report['findings'] if f['ruleId']=='content-clipped']
        assert len(clipped)==2,report
        assert {f['viewport']['id'] for f in clipped}=={'desktop-1440','mobile-375'}
        assert all(f['selector']=='#clipped-action' for f in clipped)
        assert all(f['reliability']=='suspected' for f in clipped)
        # The fixture clips more than the centralized severity threshold at both sizes.
        assert all(f['severity']=='high' for f in clipped)


@pytest.mark.browser
def test_lazy_grown_page_gets_bottom_sample(tmp_path,target):
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        report=scan(client,target+'/lazy-grow.html')
        assert report['scan']['status']=='completed',report
        mobile=[c for c in report['scan']['coverage'] if c['viewport']=='mobile-375']
        assert mobile,report
        # The scroll targets are recomputed per sample so the grown page still
        # reaches (close to) its real bottom.
        assert max(c['scrollY'] for c in mobile) > 1000,report


@pytest.mark.browser
def test_healthy_page_and_deliberate_carousel_do_not_overflow(tmp_path,target):
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        report=scan(client,target+'/healthy.html')
        assert report['scan']['status']=='completed',report
        assert report['findings']==[],report


@pytest.mark.browser
def test_selected_checks_and_cancellation(tmp_path,target):
    with TestClient(create_app(tmp_path,allow_loopback=True)) as client:
        report=scan(client,target+'/broken.html',['layout-overflow'])
        assert {f['type'] for f in report['findings']}=={'layout-overflow'}
        response=client.post('/api/scans',json={'url':target+'/healthy.html'},headers={'X-CodePilot':'layout-inspector'})
        sid=response.json()['id']
        response=client.post(f'/api/scans/{sid}/cancel',headers={'X-CodePilot':'layout-inspector'})
        assert response.json()['status']=='cancelled'
        assert client.get(f'/api/scans/{sid}').json()['status']=='cancelled'
