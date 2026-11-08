"""Task-scoped internal HTTP origin that serves exactly one imported document.

Why a private server instead of mounting ``data/imports``:

- the workbench origin carries the session cookie; the inspected page must never
  share that origin (``document.cookie``, ``fetch('/api/...')`` with cookies);
- ``file:///`` is rejected by the scanner, and it would let a page read sibling
  files;
- a public ``StaticFiles`` mount would expose every import to every account and
  allow directory listing.

Design: one loopback server per application instance, serving only
``GET|HEAD /i/<token>`` where the token is generated per scan, is unguessable,
and is revoked when the scan reaches a terminal state. Everything else gets 404,
non-GET/HEAD gets 405, and no path/credential is ever echoed back.
"""
from __future__ import annotations

import asyncio
import hmac
import secrets
from datetime import datetime, timezone
from pathlib import Path

_PATH_PREFIX = '/i/'
_MAX_HEAD = 8192


class ImportDocumentServer:
    def __init__(self):
        self.server = None
        self.port = None
        self._entries = {}

    # -- lifecycle --------------------------------------------------------- #
    async def start(self):
        if self.server is not None:
            return
        self.server = await asyncio.start_server(self._handle, '127.0.0.1', 0, limit=_MAX_HEAD * 2)
        self.port = self.server.sockets[0].getsockname()[1]

    async def stop(self):
        if self.server is None:
            return
        self.server.close()
        try:
            await asyncio.wait_for(self.server.wait_closed(), 5)
        except (asyncio.TimeoutError, OSError):
            pass
        self.server = None
        self._entries.clear()

    @property
    def running(self):
        return self.server is not None and self.port is not None

    # -- tokens ------------------------------------------------------------ #
    def publish(self, scan_id: str, document: Path) -> dict:
        """Register one document for one scan and return its private URL."""
        if not self.running:
            raise RuntimeError('内部文档服务未启动')
        token = secrets.token_urlsafe(24)
        self._entries[token] = {
            'scanId': scan_id,
            'path': Path(document),
            'createdAt': datetime.now(timezone.utc).isoformat(),
        }
        return {'token': token, 'url': f'http://127.0.0.1:{self.port}{_PATH_PREFIX}{token}',
                'origin': f'http://127.0.0.1:{self.port}'}

    def revoke(self, token: str) -> None:
        self._entries.pop(token, None)

    def revoke_scan(self, scan_id: str) -> None:
        for token, entry in list(self._entries.items()):
            if entry.get('scanId') == scan_id:
                self._entries.pop(token, None)

    def active_count(self):
        return len(self._entries)

    # -- request handling -------------------------------------------------- #
    def _lookup(self, path: str):
        if not path.startswith(_PATH_PREFIX):
            return None
        offered = path[len(_PATH_PREFIX):]
        if not offered or '?' in offered or '/' in offered or len(offered) > 128:
            return None
        for token, entry in self._entries.items():
            if hmac.compare_digest(token, offered):
                return entry
        return None

    async def _handle(self, reader, writer):
        try:
            try:
                head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 8)
            except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError):
                await self._reply(writer, 400, b'Bad Request')
                return
            lines = head.split(b'\r\n')
            try:
                method, target, _version = lines[0].decode('latin-1').split(' ', 2)
            except ValueError:
                await self._reply(writer, 400, b'Bad Request')
                return
            path = target.split('?', 1)[0]
            if method not in ('GET', 'HEAD'):
                await self._reply(writer, 405, b'Method Not Allowed', extra=(b'Allow: GET, HEAD\r\n',),
                                  head_only=False)
                return
            entry = self._lookup(path)
            if entry is None:
                await self._reply(writer, 404, b'Not Found', head_only=method == 'HEAD')
                return
            document = entry['path']
            if not document.is_file() or document.is_symlink():
                await self._reply(writer, 404, b'Not Found', head_only=method == 'HEAD')
                return
            body = document.read_bytes()
            await self._reply(writer, 200, body,
                              content_type=b'text/html; charset=utf-8',
                              head_only=method == 'HEAD')
        except (OSError, ConnectionError):
            pass
        finally:
            try:
                writer.close()
            except OSError:
                pass

    async def _reply(self, writer, status: int, body: bytes, content_type=b'text/plain; charset=utf-8',
                     extra=(), head_only: bool = False):
        reason = {200: 'OK', 400: 'Bad Request', 404: 'Not Found', 405: 'Method Not Allowed'}.get(status, 'Error')
        headers = [
            f'HTTP/1.1 {status} {reason}'.encode('latin-1'),
            b'Content-Type: ' + content_type,
            f'Content-Length: {len(body)}'.encode('latin-1'),
            b'Cache-Control: no-store',
            b'X-Content-Type-Options: nosniff',
            b'Referrer-Policy: no-referrer',
            b'Connection: close',
        ]
        headers.extend(extra)
        try:
            writer.write(b'\r\n'.join(headers) + b'\r\n\r\n')
            if not head_only:
                writer.write(body)
            await writer.drain()
        except (OSError, ConnectionError):
            pass
