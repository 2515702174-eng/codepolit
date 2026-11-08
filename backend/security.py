"""URL validation and an HTTP CONNECT proxy which connects to validated IPs.

Validation is repeated on each connection, including redirects and subresources.
Connecting to the resolved IP avoids a separate browser DNS lookup/rebinding race.
This is an application guard for a local tool, not a hostile-code sandbox.
"""
import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit, urlunsplit


class UnsafeURL(ValueError):
    pass


def normalize_url(value: str, allow_loopback: bool = False) -> str:
    if not isinstance(value, str) or len(value) > 2048 or any(ord(c) <= 32 or ord(c) == 127 for c in value):
        raise UnsafeURL('URL 为空、过长或包含空白/控制字符。')
    try:
        p = urlsplit(value)
        if p.scheme not in ('http', 'https') or not p.hostname or p.username is not None or p.password is not None:
            raise UnsafeURL('仅支持不含账号密码的 HTTP/HTTPS URL。')
        host = p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
        port = p.port or (443 if p.scheme == 'https' else 80)
        if not 1 <= port <= 65535 or '%' in host or '\\' in value:
            raise UnsafeURL('URL 主机或端口不受支持。')
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        local = host == 'localhost' or (ip is not None and ip.is_loopback)
        if ip is not None and not ip_allowed(ip, allow_loopback):
            raise UnsafeURL('默认禁止访问内网、回环及保留地址。')
        if host.endswith(('.localhost', '.local', '.internal')) or (host == 'localhost' and not allow_loopback):
            raise UnsafeURL('默认禁止本地主机名。')
        if port not in (80, 443) and not (allow_loopback and local):
            raise UnsafeURL('公网目标仅支持 80/443 端口；本地测试需显式启用回环访问。')
        authority = f'[{host}]' if ':' in host else host
        if p.port is not None:
            authority += f':{port}'
        return urlunsplit((p.scheme, authority, p.path or '/', p.query, p.fragment))
    except (ValueError, UnicodeError) as exc:
        if isinstance(exc, UnsafeURL):
            raise
        raise UnsafeURL('URL 格式不正确。') from exc


def ip_allowed(ip, allow_loopback=False):
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_global or (allow_loopback and ip.is_loopback)


async def resolve_public(host, port, allow_loopback=False):
    try:
        infos = await asyncio.wait_for(asyncio.to_thread(socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM), 5)
    except (OSError, TimeoutError) as exc:
        raise UnsafeURL('目标域名解析失败或超时。') from exc
    addresses = list(dict.fromkeys(info[4][0] for info in infos))
    if not addresses or any(not ip_allowed(ipaddress.ip_address(ip), allow_loopback) for ip in addresses):
        raise UnsafeURL('域名解析到了禁止访问的地址。')
    return addresses


class GuardedProxy:
    def __init__(self, allow_loopback=False):
        self.allow_loopback = allow_loopback
        self.server = None
        self.connections = set()
        self.blocked = 0
        self.requests = 0

    async def __aenter__(self):
        self.server = await asyncio.start_server(self.handle, '127.0.0.1', 0, limit=32768)
        self.url = f'http://127.0.0.1:{self.server.sockets[0].getsockname()[1]}'
        return self

    async def __aexit__(self, *args):
        self.server.close()
        await self.server.wait_closed()
        for writer in tuple(self.connections):
            writer.close()

    async def handle(self, reader, writer):
        self.connections.add(writer)
        upstream = None
        try:
            async with asyncio.timeout(60):
                head = await asyncio.wait_for(reader.readuntil(b'\r\n\r\n'), 10)
                method, target, _ = head.split(b'\r\n', 1)[0].decode('ascii').split(' ', 2)
                self.requests += 1
                if self.requests > 400 or len(self.connections) > 40:
                    raise UnsafeURL('页面请求超过限制。')
                if method == 'CONNECT':
                    # Bracketed IPv6 authorities are parsed by urlsplit.
                    parsed = urlsplit('//'+target)
                    host, port = parsed.hostname, parsed.port or 443
                    normalized = normalize_url('https://'+target, self.allow_loopback)
                elif method in ('GET', 'HEAD'):
                    normalized = normalize_url(target, self.allow_loopback)
                    parsed = urlsplit(normalized)
                    host, port = parsed.hostname, parsed.port or (443 if parsed.scheme == 'https' else 80)
                    if parsed.scheme != 'http':
                        raise UnsafeURL('HTTPS 必须使用 CONNECT。')
                else:
                    raise UnsafeURL('审查仅允许只读 GET/HEAD 请求。')
                addresses = await resolve_public(host, port, self.allow_loopback)
                remote_reader, upstream = await asyncio.wait_for(asyncio.open_connection(addresses[0], port), 8)
                self.connections.add(upstream)
                if method == 'CONNECT':
                    writer.write(b'HTTP/1.1 200 Connection Established\r\n\r\n')
                    await writer.drain()
                else:
                    path = urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
                    headers = []
                    for line in head.split(b'\r\n')[1:]:
                        if b':' not in line:
                            continue
                        key = line.split(b':', 1)[0].lower()
                        if key not in {b'connection', b'proxy-connection', b'proxy-authorization', b'content-length', b'transfer-encoding', b'upgrade'}:
                            headers.append(line)
                    upstream.write(f'{method} {path} HTTP/1.1\r\n'.encode('ascii') + b'\r\n'.join(headers) + b'\r\nConnection: close\r\n\r\n')
                    await upstream.drain()

                async def pipe(src, dst):
                    total = 0
                    while chunk := await src.read(65536):
                        total += len(chunk)
                        if total > 32 * 1024 * 1024:
                            return
                        dst.write(chunk)
                        await dst.drain()

                tasks = [asyncio.create_task(pipe(reader, upstream)), asyncio.create_task(pipe(remote_reader, writer))]
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (UnsafeURL, ValueError, UnicodeError):
            self.blocked += 1
            try:
                writer.write(b'HTTP/1.1 403 Forbidden\r\nConnection: close\r\nContent-Length: 0\r\n\r\n')
                await writer.drain()
            except OSError:
                pass
        except (OSError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            pass
        finally:
            for conn in (writer, upstream):
                if conn:
                    conn.close()
                    self.connections.discard(conn)
