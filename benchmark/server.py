"""Local, deterministic fixture server for the CodePilot web-layout benchmark.

Design constraints (see README):
- binds to 127.0.0.1 only, never to a public interface;
- no network access is needed: every case resource lives under benchmark/cases;
- delays are fixed constants per path, so "slow" assets stay reproducible;
- every response is recorded with a timestamp so fixture validity can be checked
  independently of the detector ("the font really did arrive late").
"""
from __future__ import annotations

import argparse
import http.server
import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASES = ROOT / 'cases'

# Fixed, documented response delays (milliseconds). No randomness: a rerun with
# the same commit sees the same timings.
DELAYS_MS = {
    '/assets/fonts/DejaVuSans.ttf': 900,
    '/assets/shift-image.png': 900,
}

MIME = {
    '.html': 'text/html; charset=utf-8',
    '.css': 'text/css; charset=utf-8',
    '.js': 'text/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.png': 'image/png',
    '.svg': 'image/svg+xml',
    '.ttf': 'font/ttf',
}


class FixtureHandler(http.server.BaseHTTPRequestHandler):
    server_version = 'CodePilotBenchmarkFixture/1.0'
    protocol_version = 'HTTP/1.1'
    # Filled in by make_server().
    cases_root: Path = CASES
    log_path: Path | None = None
    log_lock = threading.Lock()
    requests: list = []

    def log_message(self, fmt, *args):  # keep stdout clean; the JSONL log is canonical
        return

    def _record(self, path, delay_ms, status, size):
        entry = {
            'ts': round(time.time() * 1000),
            'path': path,
            'delayMs': delay_ms,
            'status': status,
            'bytes': size,
        }
        with self.log_lock:
            self.requests.append(entry)
            if self.log_path is not None:
                with self.log_path.open('a', encoding='utf-8') as handle:
                    handle.write(json.dumps(entry, ensure_ascii=False) + '\n')

    def _send(self, status, body=b'', content_type='text/plain; charset=utf-8', extra=None):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate')
        self.send_header('X-Fixture-Server', 'codepilot-benchmark')
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET(head_only=True)

    def do_GET(self, head_only=False):
        raw = self.path or '/'
        path = raw.split('?', 1)[0]
        if path == '/__health':
            self._record(path, 0, 200, 0)
            self._send(200, json.dumps({'ok': True}).encode(), 'application/json; charset=utf-8')
            return
        if path == '/__requests':
            with self.log_lock:
                payload = json.dumps({'requests': list(self.requests)}, ensure_ascii=False).encode()
            self._send(200, payload, 'application/json; charset=utf-8')
            return
        delay_ms = DELAYS_MS.get(path, 0)
        if delay_ms:
            time.sleep(delay_ms / 1000)
        root = Path(self.cases_root).resolve()
        target = (root / path.lstrip('/')).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            self._record(path, delay_ms, 403, 0)
            self._send(403, b'forbidden')
            return
        if not target.is_file():
            self._record(path, delay_ms, 404, 0)
            self._send(404, b'not found: ' + path.encode())
            return
        body = target.read_bytes()
        content_type = MIME.get(target.suffix.lower(), 'application/octet-stream')
        self._record(path, delay_ms, 200, len(body))
        if head_only:
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            return
        self._send(200, body, content_type)


def make_server(port=0, log_path: Path | None = None, cases_root: Path | None = None):
    """Create (but do not start) a threaded fixture server bound to 127.0.0.1."""
    FixtureHandler.cases_root = Path(cases_root or CASES)
    FixtureHandler.log_path = Path(log_path) if log_path else None
    FixtureHandler.requests = []
    server = http.server.ThreadingHTTPServer(('127.0.0.1', port), FixtureHandler)
    server.daemon_threads = True
    return server


def serve_in_thread(port=0, log_path: Path | None = None):
    server = make_server(port=port, log_path=log_path)
    thread = threading.Thread(target=server.serve_forever, name='fixture-server', daemon=True)
    thread.start()
    port = server.server_address[1]
    return server, thread, f'http://127.0.0.1:{port}'


def main():
    parser = argparse.ArgumentParser(description='CodePilot benchmark fixture server (127.0.0.1 only).')
    parser.add_argument('--port', type=int, default=8099)
    parser.add_argument('--log', type=Path, default=None)
    args = parser.parse_args()
    server, _thread, base_url = serve_in_thread(port=args.port, log_path=args.log)
    print(f'fixture server: {base_url}', flush=True)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    main()
