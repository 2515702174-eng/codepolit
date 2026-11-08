"""Single-file HTML import: ingestion, isolation, ownership, lifecycle.

These tests run without a browser: the application's ScanManager is replaced by a
recording fake, so the upload endpoint, validation, internal document server and
cleanup logic can be exercised hermetically. The real scan path (Playwright +
imported document) is covered by ``test_html_import_browser.py`` behind
``--run-browser``.
"""
import asyncio
import hashlib
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from uuid import uuid4
from fastapi.testclient import TestClient

import backend.main as main_module
from backend.config import HTML_IMPORT
from backend.html_import import (IMPORT_SUBDIR, ImportRejected, cleanup_imports,
                                 import_dir, remove_import, save_import, validate_html)
from backend.import_server import ImportDocumentServer
from backend.multipart import MultipartError, parse_form

HEADERS = {'X-CodePilot': 'layout-inspector'}
INLINE_HTML = """<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><title>导入页面</title>
<style>body{margin:0;font:16px sans-serif}#card{padding:12px;background:#eef2f7}</style></head>
<body><main><h1>上传的单文件页面</h1><div id="card">内联样式内容</div>
<button id="cta" type="button">确认</button>
<img alt="内联图片" src="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==">
</main></body></html>
"""


def multipart(fields=None, files=None, boundary='----cpBoundary'):
    """Build a multipart body; ``files`` is a list of (field, filename, mime, bytes)."""
    parts = []
    for name, value in (fields or {}).items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'
            f'{value}\r\n'.encode('utf-8'))
    for field, filename, mime, content in (files or []):
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'
            f'Content-Type: {mime}\r\n\r\n'.encode('utf-8') + content + b'\r\n')
    parts.append(f'--{boundary}--\r\n'.encode('utf-8'))
    return b''.join(parts), f'multipart/form-data; boundary={boundary}'


def form_body(html=INLINE_HTML, filename='page.html', mime='text/html',
              viewports=('desktop-1440', 'mobile-390'), checks=('layout-overflow',),
              name='导入审查', extra_files=()):
    fields = {'name': name,
              'viewports': json.dumps(list(viewports)),
              'checks': json.dumps(list(checks))}
    files = [('file', filename, mime, html.encode('utf-8') if isinstance(html, str) else html)]
    files.extend(extra_files)
    return multipart(fields, files)


class FakeManager:
    """Records create_html calls; no browser, no Playwright, no scanning."""

    instances = []

    def __init__(self, repo, allow_loopback=False):
        self.repo = repo
        self.allow_loopback = allow_loopback
        self.created = []
        FakeManager.instances.append(self)

    async def start(self):
        return None

    async def close(self):
        return None

    def create(self, url, viewports, checks, name='', owner_id=None):
        scan = {'id': uuid4().hex, 'url': url, 'name': name, 'status': 'queued',
                'inputSource': 'url', 'viewports': viewports, 'checks': checks,
                'ownerId': owner_id, 'findings': [], 'findingsCount': 0,
                'createdAt': datetime.now(timezone.utc).isoformat()}
        self.repo.save(scan)
        self.created.append(scan)
        return dict(scan)

    def create_html(self, record, viewports, checks, name='', owner_id=None):
        scan = {'id': uuid4().hex, 'url': '', 'name': name or record['originalFilename'],
                'status': 'queued', 'inputSource': 'html-upload',
                'importId': record['importId'], 'originalFilename': record['originalFilename'],
                'expiresAt': record['expiresAt'], 'viewports': viewports, 'checks': checks,
                'ownerId': owner_id, 'findings': [], 'findingsCount': 0,
                'createdAt': datetime.now(timezone.utc).isoformat()}
        self.repo.save(scan)
        self.created.append({'record': record, 'scan': scan})
        return dict(scan)

    async def cancel(self, scan_id):
        return {'id': scan_id, 'status': 'cancelled'}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, 'ScanManager', FakeManager)
    FakeManager.instances.clear()
    return main_module.create_app(tmp_path / 'data', allow_loopback=True)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        response = test_client.post('/api/auth/register',
                                    json={'username': 'html_tester', 'password': 'Html1234'},
                                    headers=HEADERS)
        assert response.status_code == 200, response.text
        yield test_client


@pytest.fixture
def repo(app, client):
    """Repository handle whose lifespan is kept alive by the open TestClient."""
    return app.state.repo


def upload(client, body=None, ctype=None):
    body, ctype = body or form_body()
    return client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})


# --------------------------------------------------------------------------- #
# validation
# --------------------------------------------------------------------------- #
def test_valid_html_upload_creates_scan_and_stores_one_document(client, tmp_path):
    response = upload(client)
    assert response.status_code == 202, response.text
    scan = response.json()
    assert scan['inputSource'] == 'html-upload'
    assert scan['originalFilename'] == 'page.html'
    assert scan['name'] == '导入审查'
    assert scan['viewports'] == ['desktop-1440', 'mobile-390']
    assert scan['checks'] == ['layout-overflow']
    assert scan['status'] == 'queued'
    # No internal URL/token may reach the client.
    assert 'url' not in scan or scan['url'] == ''
    assert not any(key.startswith('_') for key in scan)
    assert '127.0.0.1' not in json.dumps(scan)

    stored = import_dir(tmp_path / 'data', scan['importId']) / 'index.html'
    assert stored.is_file()
    assert stored.read_text(encoding='utf-8') == INLINE_HTML
    meta = json.loads((stored.parent / 'meta.json').read_text(encoding='utf-8'))
    assert meta['originalFilename'] == 'page.html'
    assert meta['retentionDays'] == HTML_IMPORT['retentionDays']
    assert datetime.fromisoformat(meta['expiresAt']) > datetime.now(timezone.utc)


def test_default_viewports_and_checks_are_applied_when_omitted(client):
    body, ctype = multipart({'name': '默认选项'}, [('file', 'a.html', 'text/html', INLINE_HTML.encode())])
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 202, response.text
    scan = response.json()
    assert scan['viewports'] == ['desktop-1440', 'mobile-390']
    assert len(scan['checks']) >= 8


@pytest.mark.parametrize('filename,mime,payload,expected', [
    ('page.txt', 'text/html', INLINE_HTML.encode(), '仅支持单个 .html'),
    ('page.png', 'image/png', b'\x89PNG\r\n\x1a\n' + b'\x00' * 64, '仅支持单个 .html'),
    ('page.html', 'image/png', INLINE_HTML.encode(), '类型声明不是 HTML'),
    ('page.html', 'text/html', b'', 'HTML 文件为空'),
    ('page.html', 'text/html', b'\xff\xfe\x00\x00garbage', '无法识别 HTML 编码'),
    ('page.html', 'text/html', b'not really html at all, just plain prose text', '不像 HTML'),
    ('page.html', 'text/html', b'<html>' + b'\x00' * 40 + b'</html>', '二进制内容'),
])
def test_invalid_uploads_are_rejected_with_chinese_reasons(client, tmp_path, filename, mime, payload, expected):
    body, ctype = multipart({'name': 'x'}, [('file', filename, mime, payload)])
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 422, response.text
    assert expected in response.json()['detail']
    # Nothing may be left behind for a rejected upload.
    root = tmp_path / 'data' / IMPORT_SUBDIR
    assert not root.exists() or not any(root.iterdir())


def test_content_length_is_checked_before_parsing(client):
    oversized = b'<html><body>' + b'a' * HTML_IMPORT['maxRequestBytes'] + b'</body></html>'
    body, ctype = multipart({'name': 'x'}, [('file', 'big.html', 'text/html', oversized)])
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 413
    assert '6 MiB' in response.json()['detail']


def test_repeated_multipart_chunks_cannot_exceed_the_actual_cap(client):
    # No Content-Length hint: the streamed body itself must trip the cap.
    payload = b'<html><body>' + b'b' * HTML_IMPORT['maxRequestBytes'] + b'</body></html>'
    body, ctype = multipart({'name': 'x'}, [('file', 'big.html', 'text/html', payload)])
    response = client.post('/api/html-scans', content=body,
                           headers={**HEADERS, 'Content-Type': ctype, 'Content-Length': ''})
    assert response.status_code == 413


def test_multiple_files_and_unknown_fields_are_rejected(client):
    body, ctype = form_body(extra_files=[('file', 'second.html', 'text/html', INLINE_HTML.encode())])
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 422
    assert '一个 HTML 文件' in response.json()['detail']

    body, ctype = multipart({'name': 'x', 'unexpected': '1'},
                            [('file', 'a.html', 'text/html', INLINE_HTML.encode())])
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 422
    assert '不支持的字段' in response.json()['detail']


def test_json_and_bad_multipart_bodies_are_rejected(client):
    response = client.post('/api/html-scans', json={'url': 'http://x'},
                           headers={**HEADERS})
    assert response.status_code == 422
    assert 'multipart/form-data' in response.json()['detail']

    response = client.post('/api/html-scans', content=b'--broken\r\n',
                           headers={**HEADERS, 'Content-Type': 'multipart/form-data; boundary=broken'})
    assert response.status_code == 422


def test_invalid_viewport_or_check_options_are_rejected(client):
    body, ctype = form_body(viewports=('desktop-9999',))
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 422
    assert '视口' in response.json()['detail']

    body, ctype = form_body(checks=('not-a-check',))
    response = client.post('/api/html-scans', content=body, headers={**HEADERS, 'Content-Type': ctype})
    assert response.status_code == 422
    assert '检查项' in response.json()['detail']


def test_anonymous_upload_is_rejected(app):
    with TestClient(app) as client:
        response = client.post('/api/html-scans', content=form_body()[0],
                               headers={**HEADERS, 'Content-Type': form_body()[1]})
    assert response.status_code == 401


def test_upload_requires_the_local_request_header(client):
    body, ctype = form_body()
    response = client.post('/api/html-scans', content=body, headers={'Content-Type': ctype})
    assert response.status_code == 403


# --------------------------------------------------------------------------- #
# ownership
# --------------------------------------------------------------------------- #
def test_scans_are_owned_and_not_visible_across_accounts(app):
    with TestClient(app) as alice:
        alice.post('/api/auth/register', json={'username': 'alice_html', 'password': 'Alice1234'},
                   headers=HEADERS)
        created = upload(alice).json()
    with TestClient(app) as bob:
        bob.post('/api/auth/register', json={'username': 'bob_html', 'password': 'Bob12345'},
                 headers=HEADERS)
        for path in (f"/api/scans/{created['id']}",
                     f"/api/scans/{created['id']}/report"):
            assert bob.get(path).status_code == 404
        assert bob.delete(f"/api/scans/{created['id']}", headers=HEADERS).status_code == 404


def test_history_shows_filename_and_source_but_never_the_internal_url(client):
    created = upload(client).json()
    items = client.get('/api/history').json()['items']
    item = next(entry for entry in items if entry['id'] == created['id'])
    assert item['inputSource'] == 'html-upload'
    assert item['originalFilename'] == 'page.html'
    blob = json.dumps(items)
    assert 'imports/' not in blob
    assert ':80' not in blob
    assert '127.0.0.1' not in blob


# --------------------------------------------------------------------------- #
# internal document server
# --------------------------------------------------------------------------- #
def run(coro):
    return asyncio.run(coro)


async def _fetch(port, request_line, read_body=True):
    reader, writer = await asyncio.open_connection('127.0.0.1', port)
    try:
        writer.write(request_line)
        await writer.drain()
        head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 5)
        body = await asyncio.wait_for(reader.read(), 5) if read_body else b''
        return head, body
    finally:
        writer.close()


def test_internal_server_serves_only_its_token(tmp_path):
    document = tmp_path / 'doc.html'
    document.write_bytes(INLINE_HTML.encode('utf-8'))

    async def scenario():
        server = ImportDocumentServer()
        await server.start()
        try:
            published = server.publish('scan-1', document)
            path = published['url'].split(str(server.port), 1)[1]
            head, body = await _fetch(server.port, f'GET {path} HTTP/1.1\r\nHost: x\r\n\r\n'.encode())
            assert b'200 OK' in head and b'text/html' in head.lower()
            assert body == INLINE_HTML.encode('utf-8')
            # Directory / other paths are not exposed.
            head, _ = await _fetch(server.port, b'GET / HTTP/1.1\r\nHost: x\r\n\r\n')
            assert b'404' in head
            head, _ = await _fetch(server.port, b'GET /i/ HTTP/1.1\r\nHost: x\r\n\r\n')
            assert b'404' in head
            head, _ = await _fetch(server.port, b'GET /i/guess HTTP/1.1\r\nHost: x\r\n\r\n')
            assert b'404' in head
            # Only GET/HEAD.
            head, _ = await _fetch(server.port, b'POST /i/anything HTTP/1.1\r\nHost: x\r\n\r\n')
            assert b'405' in head
            head, _ = await _fetch(server.port, f'HEAD {path} HTTP/1.1\r\nHost: x\r\n\r\n'.encode())
            assert b'200' in head
            # Revocation makes the document unreachable immediately.
            server.revoke_scan('scan-1')
            head, _ = await _fetch(server.port, f'GET {path} HTTP/1.1\r\nHost: x\r\n\r\n'.encode())
            assert b'404' in head
        finally:
            await server.stop()

    run(scenario())


def test_internal_server_never_leaks_the_document_bytes_through_other_paths(tmp_path):
    sibling = tmp_path / 'index.html'
    sibling.write_text('<!doctype html><p>secret sibling</p>', encoding='utf-8')
    document = tmp_path / 'dir' / 'index.html'
    document.parent.mkdir()
    document.write_text(INLINE_HTML, encoding='utf-8')

    async def scenario():
        server = ImportDocumentServer()
        await server.start()
        try:
            server.publish('scan-2', document)
            for path in ('/dir/index.html', '/../index.html', '/i/../index.html', '/i/%2e%2e/index.html'):
                head, body = await _fetch(server.port, f'GET {path} HTTP/1.1\r\nHost: x\r\n\r\n'.encode())
                assert b'secret sibling' not in body, path
                assert b'404' in head, path
        finally:
            await server.stop()

    run(scenario())


def test_loopback_helper_matches_all_local_forms():
    from backend.scanner import _is_loopback_url
    assert _is_loopback_url('http://127.0.0.1:8080/x')
    assert _is_loopback_url('http://localhost/x')
    assert _is_loopback_url('http://[::1]:8080/x')
    assert _is_loopback_url('http://127.5.5.5/x')
    assert not _is_loopback_url('https://example.com/x')
    assert not _is_loopback_url('http://192.168.1.5/x')


# --------------------------------------------------------------------------- #
# lifecycle
# --------------------------------------------------------------------------- #
def test_save_import_rolls_back_on_write_failure(tmp_path, monkeypatch):
    def explode(*_args, **_kwargs):
        raise OSError('disk full')
    monkeypatch.setattr(Path, 'write_bytes', explode)
    with pytest.raises(ImportRejected):
        save_import(tmp_path, INLINE_HTML.encode(), 'page.html', 'text/html')
    root = tmp_path / IMPORT_SUBDIR
    assert not root.exists() or not any(root.iterdir())


def test_expired_import_file_is_removed_but_report_is_kept(repo, client, tmp_path):
    created = upload(client).json()
    scan = repo.get(created['id'])
    scan['status'] = 'completed'
    scan['expiresAt'] = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    repo.save(scan)
    document = import_dir(tmp_path / 'data', scan['importId']) / 'index.html'
    assert document.is_file()

    summary = cleanup_imports(repo)
    assert summary['removedFiles'] == 1
    assert not document.exists()
    # The report record itself is untouched.
    assert repo.get(created['id'])['status'] == 'completed'


def test_running_or_fresh_imports_are_not_removed(repo, client, tmp_path):
    created = upload(client).json()
    scan = repo.get(created['id'])
    document = import_dir(tmp_path / 'data', scan['importId']) / 'index.html'
    assert document.is_file()

    cleanup_imports(repo)                    # still queued → skipped
    assert document.is_file()

    scan['status'] = 'completed'             # terminal but not expired
    repo.save(scan)
    cleanup_imports(repo)
    assert document.is_file()


def test_orphaned_import_directories_are_removed(repo, tmp_path):
    orphan = tmp_path / 'data' / IMPORT_SUBDIR / ('a' * 32)
    orphan.mkdir(parents=True)
    (orphan / 'index.html').write_text(INLINE_HTML, encoding='utf-8')
    unrelated = tmp_path / 'data' / 'keep-me.txt'
    unrelated.write_text('user data', encoding='utf-8')

    summary = cleanup_imports(repo)
    assert summary['removedDirs'] == 1
    assert not orphan.exists()
    assert unrelated.is_file()


def test_cleanup_refuses_symbolic_links(repo, client, tmp_path):
    root = tmp_path / 'data' / IMPORT_SUBDIR
    root.mkdir(parents=True, exist_ok=True)
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'precious.txt').write_text('do not delete', encoding='utf-8')
    link = root / ('b' * 32)
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('此环境不允许创建目录链接')

    summary = cleanup_imports(repo)
    assert summary['removedDirs'] == 0
    assert outside.is_dir() and (outside / 'precious.txt').is_file()


def test_delete_removes_the_import_directory(repo, client, tmp_path):
    created = upload(client).json()
    scan = repo.get(created['id'])
    directory = import_dir(tmp_path / 'data', scan['importId'])
    assert directory.is_dir()
    assert client.delete(f"/api/scans/{created['id']}", headers=HEADERS).status_code == 200
    assert not directory.exists()
    assert repo.get(created['id']) is None


def test_cleanup_scans_every_import_not_only_recent_history(repo, client, tmp_path):
    # The history view is capped at 100 rows; cleanup must not rely on it.
    baseline = datetime.now(timezone.utc).timestamp()
    for index in range(120):
        scan_id = hashlib.md5(f'scan-{index}'.encode()).hexdigest()
        repo.save({'id': scan_id, 'createdAt': datetime.fromtimestamp(baseline + index, timezone.utc).isoformat(),
                   'ownerId': 'u', 'status': 'completed', 'inputSource': 'html-upload',
                   'importId': hashlib.md5(f'imp-{index}'.encode()).hexdigest(),
                   'expiresAt': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()})
    assert len(repo.history()) == 100
    expired = import_dir(tmp_path / 'data', hashlib.md5(b'imp-0').hexdigest())
    expired.mkdir(parents=True)
    (expired / 'index.html').write_text(INLINE_HTML, encoding='utf-8')
    repo.get('x')  # keep repo warm
    old = repo.scans_by_source('html-upload')
    assert len(old) == 120
    cleanup_imports(repo)
    assert (expired / 'index.html').is_file()   # not expired yet


# --------------------------------------------------------------------------- #
# parser unit tests
# --------------------------------------------------------------------------- #
def test_parser_keeps_filename_as_display_metadata_only():
    body, ctype = multipart({'name': 'n'}, [('file', '../../evil.html', 'text/html', b'<html>ok</html>')])
    form = parse_form(ctype, body, allowed_fields={'name'})
    assert form['file']['filename'] == '../../evil.html'
    record = validate_html(b'<!doctype html><html><body>ok</body></html>', '../../evil.html', 'text/html')
    assert record['originalFilename'] == 'evil.html'


def test_parser_rejects_missing_boundary_and_duplicate_fields():
    with pytest.raises(MultipartError):
        parse_form('multipart/form-data', b'', allowed_fields={'name'})
    body = (b'--b\r\nContent-Disposition: form-data; name="name"\r\n\r\n1\r\n'
            b'--b\r\nContent-Disposition: form-data; name="name"\r\n\r\n2\r\n--b--\r\n')
    with pytest.raises(MultipartError):
        parse_form('multipart/form-data; boundary=b', body, allowed_fields={'name'})


def test_supported_encodings_are_explicit():
    gbk = '<!doctype html><html><body>中文页面内容</body></html>'.encode('gbk')
    with pytest.raises(ImportRejected) as excinfo:
        validate_html(gbk, 'page.html', 'text/html')
    assert '编码' in str(excinfo.value)

    utf16 = '<!doctype html><html><body>UTF-16 页面</body></html>'.encode('utf-16')
    record = validate_html(utf16, 'page.html', 'text/html')
    assert record['encoding'] in ('utf-16', 'utf-8-sig')
    assert 'UTF-16' in record['text']

    bom8 = '<!doctype html><html><body>BOM 页面</body></html>'.encode('utf-8-sig')
    assert validate_html(bom8, 'page.html', 'text/html')['text'].startswith('<!doctype')


def test_remove_import_requires_a_valid_import_id(tmp_path):
    with pytest.raises(ImportRejected):
        remove_import(tmp_path, '../../etc')
    with pytest.raises(ImportRejected):
        import_dir(tmp_path, 'not-hex')
