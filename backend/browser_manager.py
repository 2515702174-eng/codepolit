"""Own Playwright, guarded proxies, browser generations and context slots.

Context isolation is session isolation, not an OS security boundary. Isolated
mode launches another browser process; container isolation is still a TODO.
"""
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import time
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import async_playwright

from .security import GuardedProxy


def elapsed(start):
    return round((time.perf_counter() - start) * 1000, 2)


class BrowserManager:
    def __init__(self, settings, allow_loopback=False):
        self.settings = settings
        self.allow_loopback = allow_loopback
        self.pw = self.browser = self.proxy = None
        self._lock = asyncio.Lock()
        self._context_slots = asyncio.Semaphore(settings.max_contexts)
        self._contexts = set()
        self.generation = self.tasks = self.leases = 0
        self.started = 0
        self.startup_launch_ms = None
        self.service_instance_id = uuid4().hex

    async def start(self):
        async with self._lock:
            if self.pw is None:
                self.pw = await async_playwright().start()
            if self.settings.browser_mode == 'shared' or (self.settings.browser_mode == 'auto' and self.allow_loopback):
                if self.browser is None:
                    self.startup_launch_ms = await self._start_shared()

    async def _launch(self, proxy, extra_bypass=()):
        channel = os.environ.get('CODEPILOT_BROWSER_CHANNEL')
        if not channel and not Path(self.pw.chromium.executable_path).exists():
            chrome = Path(os.environ.get('PROGRAMFILES', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe'
            if chrome.exists():
                channel = 'chrome'
        bypass_entries = ['localhost', '127.0.0.1', '[::1]'] if self.allow_loopback else ['<-loopback>']
        # An imported document is served from its own loopback origin. Only that
        # exact authority is bypassed; the workbench origin stays behind the guard.
        for authority in extra_bypass:
            if authority and authority not in bypass_entries:
                bypass_entries.append(authority)
        bypass = ';'.join(bypass_entries)
        return await self.pw.chromium.launch(headless=True, channel=channel, chromium_sandbox=True,
            proxy={'server':proxy.url, 'bypass':bypass},
            args=['--disable-quic', '--force-webrtc-ip-handling-policy=disable_non_proxied_udp'])

    async def _stop_shared(self):
        browser, proxy = self.browser, self.proxy
        self.browser = self.proxy = None
        try:
            if browser is not None:
                await browser.close()
        finally:
            if proxy is not None:
                await proxy.__aexit__(None, None, None)

    async def _start_shared(self):
        await self._stop_shared()
        proxy = GuardedProxy(self.allow_loopback)
        await proxy.__aenter__()
        clock = time.perf_counter()
        try:
            browser = await self._launch(proxy)
        except BaseException:
            await proxy.__aexit__(None, None, None)
            raise
        self.proxy, self.browser = proxy, browser
        self.generation += 1
        self.tasks = 0
        self.started = time.monotonic()
        return elapsed(clock)

    def _shared_for(self, url):
        if self.settings.browser_mode == 'shared':
            return True  # Explicit operator opt-in for trusted workloads only.
        return (self.settings.browser_mode == 'auto' and self.allow_loopback
                and urlsplit(url).hostname in {'localhost', '127.0.0.1', '::1'})

    @asynccontextmanager
    async def lease(self, url, extra_bypass=(), force_isolated=False):
        if self.pw is None:
            await self.start()
        # An imported document must not ride the trusted shared browser: it is
        # untrusted markup, so it always gets its own process and proxy.
        if force_isolated or not self._shared_for(url):
            async with GuardedProxy(self.allow_loopback) as proxy:
                clock = time.perf_counter()
                browser = await self._launch(proxy, extra_bypass=extra_bypass)
                timings = {'browserMode':'cold', 'browserLaunchMs':elapsed(clock), 'browserCloseMs':None,
                           'isolation':'dedicated-browser-process; not-container-isolated'}
                try:
                    yield browser, proxy, self.pw, timings
                finally:
                    clock = time.perf_counter()
                    await browser.close()
                    timings['browserCloseMs'] = elapsed(clock)
            return
        async with self._lock:
            disconnected = self.browser is None or not self.browser.is_connected()
            expired = (self.tasks >= self.settings.restart_tasks
                       or time.monotonic() - self.started >= self.settings.restart_seconds)
            launch_ms = 0.0
            if disconnected or (expired and self.leases == 0):
                if self.leases:
                    raise RuntimeError('Shared browser disconnected while other tasks are active')
                launch_ms = await self._start_shared()
            browser, proxy = self.browser, self.proxy
            self.leases += 1
            self.tasks += 1
            timings = {'browserMode':'cold' if launch_ms else 'warm', 'browserLaunchMs':launch_ms,
                       'browserCloseMs':0.0, 'browserGeneration':self.generation,
                       'serviceStartupLaunchMs':self.startup_launch_ms,
                       'serviceInstanceId':self.service_instance_id,
                       'isolation':'shared-browser-independent-contexts',
                       'browserRecovery':disconnected, 'browserRotation':expired and bool(launch_ms)}
        try:
            yield browser, proxy, self.pw, timings
        finally:
            async with self._lock:
                self.leases -= 1

    async def create_context(self, browser, **kwargs):
        await self._context_slots.acquire()
        try:
            context = await browser.new_context(**kwargs)
            self._contexts.add(context)
            return context
        except BaseException:
            self._context_slots.release()
            raise

    async def close_context(self, context):
        try:
            await context.close()
        finally:
            if context in self._contexts:
                self._contexts.remove(context)
                self._context_slots.release()

    async def close(self):
        try:
            try:
                for context in list(self._contexts):
                    try:
                        await self.close_context(context)
                    except Exception:
                        # Continue releasing other contexts and browser resources.
                        pass
            finally:
                await self._stop_shared()
        finally:
            if self.pw is not None:
                await self.pw.stop()
                self.pw = None
