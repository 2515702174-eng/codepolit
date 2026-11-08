import asyncio
import ipaddress
import pytest
from backend.security import normalize_url, ip_allowed, resolve_public, UnsafeURL


@pytest.mark.parametrize('url',[
    'file:///etc/passwd','javascript:alert(1)','http://user:pass@example.com',
    'http://127.0.0.1','http://169.254.169.254/','http://10.0.0.1',
    'http://[::1]/','http://[::ffff:127.0.0.1]/','http://localhost',
    'http://example.com:22','http://example.com/\r\nHost:x','http://example.com\\@127.0.0.1',
])
def test_dangerous_urls(url):
    with pytest.raises(UnsafeURL):
        normalize_url(url)


def test_loopback_development_exception_is_not_private_network_exception():
    assert normalize_url('http://127.0.0.1:8767',True)=='http://127.0.0.1:8767/'
    with pytest.raises(UnsafeURL):
        normalize_url('http://10.0.0.1',True)
    assert not ip_allowed(ipaddress.ip_address('169.254.169.254'),True)


def test_mixed_public_private_dns_is_rejected(monkeypatch):
    import socket
    monkeypatch.setattr(socket,'getaddrinfo',lambda *args:[
        (2,1,6,'',('93.184.216.34',80)),(2,1,6,'',('127.0.0.1',80))])
    with pytest.raises(UnsafeURL):
        asyncio.run(resolve_public('example.com',80))
