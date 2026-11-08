"""Real-browser verification of the single-HTML import path.

Run with: ``python -m pytest tests/test_html_import_browser.py --run-browser``

The application under test deliberately uses ``allow_loopback=False``: a local
HTML upload must work through the private task-scoped document origin without
turning on the global loopback allowance.
"""
import json
import time
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.scanner import make_route_guard

HEADERS = {'X-CodePilot': 'layout-inspector'}
TERMINAL = {'completed', 'partial', 'failed', 'timeout', 'cancelled'}

INLINE_PAGE = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><title>导入的内联页面</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
  html,body{margin:0}
  body{font:16px/1.6 system-ui,sans-serif;color:#111}
  .wrap{padding:16px;max-width:100%}
  #cut{width:132px;height:40px;overflow:hidden;white-space:nowrap;border:1px solid #94a3b8;line-height:38px;padding:0 8px}
</style></head>
<body><main class="wrap">
  <h1 id="title">上传的单文件页面</h1>
  <p>这段说明文字使用内联样式，用于确认报告基于真实渲染结果。</p>
  <!-- 固定宽度裁切：真实缺陷，规则应能在两个视口检出 -->
  <div id="cut">立即提交完整订单并确认收货地址</div>
</main></body></html>
"""


def multipart(fields, file_name, mime, content, boundary='----cpBrowser'):
    parts = []
    for name, value in fields.items():
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file_name}"\r\n'
                 f'Content-Type: {mime}\r\n\r\n'.encode() + content.encode('utf-8') + b'\r\n')
    parts.append(f'--{boundary}--\r\n'.encode())
    return b''.join(parts), f'multipart/form-data; boundary={boundary}'


class FakeRoute:
    def __init__(self, url, method='GET'):
        self.request = type('Request', (), {'url': url, 'method': method})()
        self.actions = []

    async def continue_(self):
        self.actions.append('continue')

    async def abort(self):
        self.actions.append('abort')


def test_imported_page_cannot_reach_the_workbench_or_other_internal_addresses():
    import asyncio
    target = 'http://127.0.0.1:51234/i/token-abc'
    guard = make_route_guard(imported=True, target_url=target, allow_loopback=True)

    def decide(url, method='GET'):
        route = FakeRoute(url, method)
        asyncio.run(guard(route))
        return route.actions[-1]

    assert decide(target) == 'continue'                                  # its own document
    assert decide('http://127.0.0.1:8000/api/scans') == 'abort'          # workbench API
    assert decide('http://localhost:8000/api/history') == 'abort'        # workbench alias
    assert decide('http://127.0.0.1:51234/i/other-token') == 'abort'     # another import
    assert decide('http://127.0.0.1:51234/') == 'abort'                  # sibling path
    assert decide('http://192.168.1.10/admin') == 'abort'                # private network
    assert decide('http://169.254.169.254/latest/meta-data') == 'abort'  # link-local
    assert decide('data:image/png;base64,AAAA') == 'continue'            # inline, no network
    assert decide('blob:http://127.0.0.1:51234/x') == 'continue'
    assert decide(target, method='POST') == 'abort'                      # read-only

    # URL scans keep their previous behaviour untouched.
    url_guard_closed = make_route_guard(imported=False, target_url='', allow_loopback=False)
    route = FakeRoute('http://127.0.0.1:8000/')
    asyncio.run(url_guard_closed(route))
    assert route.actions[-1] == 'abort'
    url_guard_open = make_route_guard(imported=False, target_url='', allow_loopback=True)
    route = FakeRoute('http://127.0.0.1:8000/')
    asyncio.run(url_guard_open(route))
    assert route.actions[-1] == 'continue'


@pytest.mark.browser
def test_inline_html_upload_produces_a_real_multi_viewport_report(tmp_path):
    app = create_app(tmp_path / 'data', allow_loopback=False)
    with TestClient(app) as client:
        register = client.post('/api/auth/register',
                               json={'username': 'html_browser', 'password': 'Html1234'},
                               headers=HEADERS)
        assert register.status_code == 200, register.text

        body, ctype = multipart({'name': '内联 HTML 审查',
                                 'viewports': json.dumps(['desktop-1440', 'mobile-390']),
                                 'checks': json.dumps(['scroll-anomaly', 'text-clipping',
                                                       'occlusion', 'responsive-anomaly'])},
                                'inline-page.html', 'text/html', INLINE_PAGE)
        response = client.post('/api/html-scans', content=body,
                               headers={**HEADERS, 'Content-Type': ctype})
        assert response.status_code == 202, response.text
        created = response.json()
        assert created['inputSource'] == 'html-upload'
        assert created['originalFilename'] == 'inline-page.html'
        assert created['viewports'] == ['desktop-1440', 'mobile-390']

        scan_id = created['id']
        deadline = time.time() + 120
        status = created
        while time.time() < deadline:
            status = client.get(f'/api/scans/{scan_id}').json()
            if status['status'] in TERMINAL:
                break
            time.sleep(0.3)
        assert status['status'] in ('completed', 'partial'), status

        report = client.get(f'/api/scans/{scan_id}/report').json()
        findings = report['findings']
        # The fixed-width clipped label is a real defect and must be reported from
        # the rendered document, on both viewports.
        clipped = [item for item in findings if item['ruleId'] in ('text-clipping', 'content-clipped')]
        assert clipped, findings
        assert {item['selector'] for item in clipped} == {'#cut'}
        viewports = set()
        for item in clipped:
            viewports.update(v['id'] for v in item.get('affectedViewports') or [])
        assert viewports == {'desktop-1440', 'mobile-390'}, viewports

        # Screenshots are real PNGs served through the owned endpoint.
        shots = status['screenshots']
        assert len(shots) >= 2, shots
        for shot in shots[:2]:
            image = client.get(shot['url'])
            assert image.status_code == 200
            assert image.content.startswith(b'\x89PNG')
            assert shot['pixels'] and shot['pixels']['width'] in (1440, 390)

        # The report never carries the internal document origin, token or disk path.
        blob = json.dumps(report)
        assert 'imports/' not in blob
        assert '/i/' not in blob
        assert '127.0.0.1' not in blob

        # History keeps the original filename as display metadata only.
        history = client.get('/api/history').json()['items']
        entry = next(item for item in history if item['id'] == scan_id)
        assert entry['inputSource'] == 'html-upload'
        assert entry['originalFilename'] == 'inline-page.html'

        # Deleting cancels/finishes the scan and removes the uploaded document.
        deleted = client.delete(f'/api/scans/{scan_id}', headers=HEADERS)
        assert deleted.status_code == 200
        imports = tmp_path / 'data' / 'imports'
        assert not imports.exists() or not any(imports.iterdir())


@pytest.mark.browser
def test_url_scan_still_works_after_import_changes(tmp_path, target):
    app = create_app(tmp_path / 'data', allow_loopback=True)
    with TestClient(app) as client:
        client.post('/api/auth/register',
                    json={'username': 'url_browser', 'password': 'Url12345'}, headers=HEADERS)
        response = client.post('/api/scans',
                               json={'url': target + '/healthy.html',
                                     'viewports': ['desktop-1440'],
                                     'checks': ['scroll-anomaly']},
                               headers=HEADERS)
        assert response.status_code == 202, response.text
        scan_id = response.json()['id']
        deadline = time.time() + 120
        status = response.json()
        while time.time() < deadline:
            status = client.get(f'/api/scans/{scan_id}').json()
            if status['status'] in TERMINAL:
                break
            time.sleep(0.3)
        assert status['status'] == 'completed', status
        assert status['inputSource'] == 'url'
        assert status['url'].startswith('http://127.0.0.1:')
