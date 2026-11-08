"""Accessibility conversion, coverage and real scanner integration."""
import asyncio

import pytest

from backend.axe_review import axe_findings, run_axe
from backend.chart_summary import chart_summary
from backend.config import DESIGN_CHECKS, DESIGN_ENTRY_CHECKS
from backend.finding_manager import build_findings
from backend.main import ScanInput


def result():
    return {'testEngine': {'name':'axe-core', 'version':'4.14.0'},
            'violations': [{'id':'button-name', 'impact':'critical', 'help':'Button needs a name',
                            'description':'A screen reader needs a name', 'tags':['wcag2a'],
                            'nodes':[{'target':['#unnamed'], 'html':'<button id="unnamed"></button>',
                                      'failureSummary':'Add an accessible name'}]}],
            'incomplete':[{'id':'color-contrast', 'nodes':[{'target':['#text']}]}]}


def convert(data=None, viewport='desktop-1440'):
    return axe_findings(data or result(), 'scan1', {'url':'import://safe', 'scrollY':0},
                        viewport, '/shot.png')


def test_conversion_preserves_rule_node_evidence_and_deduplicates():
    data = result()
    data['violations'][0]['nodes'] *= 2
    hits = convert(data)
    assert len(hits) == 1  # incomplete is not a confirmed violation
    hit = hits[0]
    assert hit['source'] == 'axe-core' and hit['type'] == 'axe-accessibility'
    assert hit['severity'] == 'critical' and hit['selector'] == '#unnamed'
    assert hit['evidence']['html'] == '<button id="unnamed"></button>'
    assert hit['url'] == 'import://safe' and hit['module'] == 'accessibility'
    managed = build_findings(hits + convert(viewport='mobile-390'))
    assert len(managed) == 2 and all(f['findingId'] for f in managed)


def test_nested_targets_are_not_flattened_to_wrong_document_selector():
    data = result()
    data['violations'][0]['nodes'][0]['target'] = [['#host', 'button']]
    hit = convert(data)[0]
    assert hit['evidence']['target'] == [['#host', 'button']]
    assert hit['selector'] == '[["#host", "button"]]'


def test_selection_group_does_not_register_accessibility_as_design_signal():
    assert ScanInput(url='https://example.com', checks=['axe-accessibility'])
    assert 'axe-accessibility' in DESIGN_ENTRY_CHECKS
    assert 'axe-accessibility' not in DESIGN_CHECKS


def test_incomplete_and_failed_coverage_do_not_become_clean_zero():
    scan = {'status':'completed', 'checks':['axe-accessibility'],
            'coverage':[{'rules':{'axe-accessibility':'unknown'}}]}
    chart = chart_summary(scan, [])
    assert chart['business'] == 'design'
    assert chart['checks'] == [{'id':'axe-accessibility', 'count':None, 'complete':False}]
    scan['coverage'][0]['rules']['axe-accessibility'] = 'not-triggered'
    assert chart_summary(scan, [])['checks'][0]['count'] == 0
    assert chart_summary(scan, convert())['checks'][0]['count'] == 1


def test_missing_engine_is_reported_without_browser(monkeypatch, tmp_path):
    monkeypatch.setattr('backend.axe_review.AXE_PATH', tmp_path / 'absent.js')
    with pytest.raises(FileNotFoundError):
        asyncio.run(run_axe(None))


@pytest.mark.browser
def test_axe_real_scanner_report_and_persistence(tmp_path, target):
    from fastapi.testclient import TestClient
    from backend.main import create_app
    from tests.test_browser import scan

    with TestClient(create_app(tmp_path, allow_loopback=True)) as client:
        report = scan(client, target + '/axe-accessibility.html', ['axe-accessibility'])
        assert report['scan']['status'] == 'completed', report
        hits = report['findings']
        assert hits and all(f['type'] == 'axe-accessibility' for f in hits)
        assert {'axe-button-name', 'axe-label'} <= {f['ruleId'] for f in hits}
        assert len(report['scan']['accessibility']) == 2
        assert report['scan']['module'] == 'design'
        assert report['scan']['chartSummary']['unclassified'] == 0
        assert all(f['findingId'] and f['relatedRuleHits'] for f in hits)
        sid = report['scan']['id']
    with TestClient(create_app(tmp_path, allow_loopback=True)) as client:
        login = client.post('/api/auth/login', json={'username':'browser_tester','password':'Browser12'},
                            headers={'X-CodePilot':'layout-inspector'})
        assert login.status_code == 200
        saved = client.get(f'/api/scans/{sid}/report').json()
        assert saved['findings'] == hits
        assert saved['scan']['accessibility'] == report['scan']['accessibility']

    # Inspect the actual persisted report and the option at desktop/tablet/mobile.
    import socket
    import threading
    import time
    from pathlib import Path
    import uvicorn
    from playwright.sync_api import sync_playwright

    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    port = listener.getsockname()[1]
    listener.close()
    server = uvicorn.Server(uvicorn.Config(create_app(tmp_path), host='127.0.0.1',
                                         port=port, log_level='error'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    screenshots = Path('test-results/axe-ui')
    screenshots.mkdir(parents=True, exist_ok=True)
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='msedge')
            page = browser.new_page(reduced_motion='reduce')
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            base = f'http://127.0.0.1:{port}'
            response = page.request.post(base + '/api/auth/login',
                data={'username':'browser_tester', 'password':'Browser12'},
                headers={'X-CodePilot':'layout-inspector'})
            assert response.ok
            for width in (1440, 768, 390):
                page.set_viewport_size({'width':width, 'height':1000})
                page.goto(base + '/#/scan/design')
                option = page.locator('input[value="axe-accessibility"]')
                option.wait_for(state='attached')
                assert option.is_enabled() and option.is_checked()
                assert page.locator('label').filter(has=option).locator('svg').count() == 1
                assert page.locator('.check-grid > label').count() == 8
                assert page.locator('input[value="brand-specificity"], input[value="responsive-state-design"]').count() == 0
                assert page.locator('.check-independent').count() == 0
                boxes = page.locator('.check-grid > label').evaluate_all('(els) => els.map(e => {const r=e.getBoundingClientRect();return {x:r.x,y:r.y};})')
                for index in range(0, 8, 2):
                    assert abs(boxes[index]['y'] - boxes[index + 1]['y']) < 2
                    assert boxes[index + 1]['x'] > boxes[index]['x']
                option.uncheck()
                assert not option.is_checked()
                option.check()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.evaluate('window.scrollTo(0, 0)')
                page.screenshot(path=str(screenshots / f'entry-{width}.png'), full_page=True)
            page.goto(base + '/#/history')
            page.locator(f'[data-scan-id="{sid}"]').click()
            page.locator('#finding-list li').first.wait_for()
            assert page.locator('#axe-report-title').count() == 0
            page.locator('#filter-type').select_option('axe-accessibility')
            assert page.locator('#finding-list li').count() == len(hits)
            page.screenshot(path=str(screenshots / 'report-mobile.png'), full_page=True)
            page.set_viewport_size({'width':1440, 'height':1000})
            page.screenshot(path=str(screenshots / 'report-desktop.png'), full_page=True)
            page.goto(base + '/#/scan/new')
            page.locator('input[value="text-clipping"]').wait_for(state='attached')
            assert page.locator('input[value="axe-accessibility"]').count() == 0
            assert not errors, errors
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
