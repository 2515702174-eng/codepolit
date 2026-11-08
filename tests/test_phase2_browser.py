"""Deferred real-browser parity and isolation checks; opt in with --run-browser."""
import asyncio
from pathlib import Path

import pytest

from backend.browser_manager import BrowserManager
from backend.scan_settings import ScanSettings
from backend.rules import evaluate


@pytest.mark.browser
def test_shared_browser_has_independent_contexts_and_tiered_keeps_dense_defect():
    async def scenario():
        root = Path(__file__).parents[1]
        manager = BrowserManager(ScanSettings(browser_mode='shared'), allow_loopback=True)
        try:
            await manager.start()
            async with manager.lease('http://127.0.0.1/') as (browser, proxy, pw, timing):
                first = await manager.create_context(browser, viewport={'width':390,'height':844})
                second = await manager.create_context(browser, viewport={'width':390,'height':844})
                try:
                    await first.add_cookies([{'name':'private', 'value':'first', 'url':'https://example.test/'}])
                    assert not await second.cookies('https://example.test/')
                    page = await first.new_page()
                    await page.set_content((root / 'benchmark/cases/pages/22-dense-candidates.html').read_text(encoding='utf-8'))
                    snapshots = []
                    for filename in ('dom_snapshot_full.js', 'dom_snapshot.js'):
                        snapshots.append(await page.evaluate((root / 'backend' / filename).read_text(encoding='utf-8')))
                    rule_sets = []
                    for snapshot in snapshots:
                        hits, _ = evaluate(snapshot, 'mobile-390', ['text-clipping','scroll-anomaly'], '/shot.png', 'scan')
                        rule_sets.append({(h['ruleId'], h['selector'], h['reliability']) for h in hits})
                    assert rule_sets[0] == rule_sets[1]
                    assert ('text-clipping', '#case22-clipped', 'confirmed') in rule_sets[1]
                    assert snapshots[1]['sampling']['deepSampleCount'] < snapshots[0]['sampling']['deepSampleCount']
                    assert len(snapshots[1]['lightNodes']) == snapshots[1]['totalElements']
                finally:
                    await manager.close_context(first)
                    await manager.close_context(second)
        finally:
            await manager.close()
    asyncio.run(scenario())
