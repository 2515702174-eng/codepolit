import functools
import http.server
from pathlib import Path
import threading
import pytest


@pytest.fixture
def target():
    handler=functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(Path(__file__).parent/'fixtures'))
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()
    server.server_close()


def pytest_addoption(parser):
    parser.addoption('--run-browser',action='store_true',default=False)


def pytest_collection_modifyitems(config,items):
    if not config.getoption('--run-browser'):
        import pytest
        for item in items:
            if 'browser' in item.keywords:
                item.add_marker(pytest.mark.skip(reason='Use --run-browser to execute real browser tests'))
