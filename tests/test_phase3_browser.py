"""Deferred integration specifications; --run-browser opts in to execution."""
import asyncio
from pathlib import Path

import pytest

from backend.browser_manager import BrowserManager
from backend.scan_settings import ScanSettings
from backend.rules import evaluate


@pytest.mark.browser
def test_hidden_internal_text_and_overlay_corroboration():
    async def scenario():
        root = Path(__file__).parents[1]
        scripts = {name:(root/'backend'/name).read_text(encoding='utf-8') for name in
                   ('dom_snapshot.js','dom_snapshot_full.js','scroll_observation.js','internal_scroll.js','occlusion_probe.js')}
        manager = BrowserManager(ScanSettings(browser_mode='shared'), allow_loopback=True)
        try:
            await manager.start()
            async with manager.lease('http://127.0.0.1/') as (browser, proxy, pw, timing):
                for mobile in (False, True):
                    device = dict(pw.devices['Pixel 7']) if mobile else {}
                    device.pop('default_browser_type',None)
                    context = await manager.create_context(browser, **{**device, 'viewport':{'width':390,'height':844}})
                    try:
                        page = await context.new_page()
                        html=(root/'benchmark/cases/pages/h01-hidden-internal-text.html').read_text(encoding='utf-8')
                        await page.set_content(html)
                        for script in ('dom_snapshot.js','dom_snapshot_full.js'):
                            snapshot = await page.evaluate(scripts[script])
                            hidden = next(n for n in snapshot['nodes'] if n['selector']=='#hold-tail')
                            assert not hidden['inViewport']
                        observed = await page.evaluate(scripts['scroll_observation.js'],0)
                        container = next(c for c in observed['internalScrollContainers'] if c['target']=='#hold-pane')
                        attempt = await page.evaluate(scripts['internal_scroll.js'],{'container':container,'position':'end'})
                        assert attempt['scrollSucceeded'] and attempt['actualScrollY']==0
                        snapshot = await page.evaluate(scripts['dom_snapshot.js'])
                        hits,_=evaluate(snapshot,'mobile-390',['text-clipping'],'/internal.png','scan',{'stable':True})
                        assert any(h['selector']=='#hold-tail' and h['reliability']=='confirmed' for h in hits)
                        await page.set_content((root/'benchmark/cases/pages/h04-valid-modal-overlay.html').read_text(encoding='utf-8'))
                        probe = await page.evaluate(scripts['occlusion_probe.js'],{'selectors':['#hold-action'],'frames':3})
                        assert probe['#hold-action']['overlayIntentNeedsReview']
                        assert probe['#hold-action']['reliability']=='suspected'
                        await page.set_content((root/'benchmark/cases/pages/h03-pointer-events-overlay.html').read_text(encoding='utf-8'))
                        probe = await page.evaluate(scripts['occlusion_probe.js'],{'selectors':['#hold-action'],'frames':3})
                        assert not probe['#hold-action']['allSamplePointsBlocked']
                    finally:
                        await manager.close_context(context)
        finally:
            await manager.close()
    asyncio.run(scenario())
