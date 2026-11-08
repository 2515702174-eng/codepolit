"""Lifecycle failure/rotation specifications for the user's deferred test run."""
import asyncio
import time

import pytest

from backend.browser_manager import BrowserManager
from backend.scan_settings import ScanSettings
from backend.network_observation import NetworkObservation


def test_shared_rotation_waits_for_all_active_leases():
    async def scenario():
        manager = BrowserManager(ScanSettings(browser_mode='shared', restart_tasks=1))
        manager.pw = object()
        manager.proxy = object()

        class Browser:
            def is_connected(self):
                return True

        manager.browser = Browser()
        manager.started = time.monotonic()
        rotations = []

        async def restart():
            manager.browser = Browser()
            manager.started = time.monotonic()
            manager.tasks = 0
            rotations.append(manager.browser)
            return 1.0

        manager._start_shared = restart
        async with manager.lease('https://example.test') as first:
            async with manager.lease('https://example.test') as second:
                assert first[0] is second[0]
                assert not rotations
        async with manager.lease('https://example.test') as third:
            assert third[0] is not first[0]
            assert len(rotations) == 1
    asyncio.run(scenario())


def test_context_creation_failure_releases_capacity():
    async def scenario():
        manager = BrowserManager(ScanSettings(max_contexts=1))

        class Context:
            async def close(self):
                pass

        class Browser:
            failed = False

            async def new_context(self, **kwargs):
                if not self.failed:
                    self.failed = True
                    raise RuntimeError('context creation failed')
                return Context()

        browser = Browser()
        with pytest.raises(RuntimeError):
            await manager.create_context(browser)
        context = await asyncio.wait_for(manager.create_context(browser), timeout=1)
        await manager.close_context(context)
        assert not manager._contexts
    asyncio.run(scenario())


def test_auto_mode_only_shares_explicitly_allowed_loopback():
    manager = BrowserManager(ScanSettings(), allow_loopback=True)
    assert manager._shared_for('http://127.0.0.1:8080/')
    assert not manager._shared_for('https://example.test/')
    assert not BrowserManager(ScanSettings())._shared_for('http://localhost/')


def test_failed_requests_leave_the_pending_network_set():
    class Request:
        resource_type = 'image'
    network = NetworkObservation()
    request = Request()
    network.start(request)
    assert network.state()['pending'] == 1
    network.finish(request)
    network.finish(request)
    assert network.state()['pending'] == 0
