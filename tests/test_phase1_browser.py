"""Independent geometry/scroll checks, prepared but not run during implementation."""
import os
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from benchmark.validate import FixtureValidator


@pytest.mark.browser
def test_scroll_coverage_and_overflow_against_actual_browser_geometry():
    scroll_js = (Path(__file__).parents[1] / 'backend' / 'scroll_observation.js').read_text(encoding='utf-8')
    with sync_playwright() as pw:
        channel = os.environ.get('CODEPILOT_BROWSER_CHANNEL')
        if not channel and not Path(pw.chromium.executable_path).exists():
            channel = 'chrome'
        browser = pw.chromium.launch(headless=True, channel=channel)
        try:
            for mobile in (False, True):
                device = dict(pw.devices['Pixel 7']) if mobile else {}
                device.pop('default_browser_type', None)
                device['viewport'] = {'width':390, 'height':844}
                context = browser.new_context(**device)
                try:
                    page = context.new_page()
                    page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1">'
                                     '<style>html,body{margin:0}</style><div style="width:410px;height:100px">wide</div>')
                    # Independent validator uses raw geometry, no rules imports.
                    validation = FixtureValidator(page).run([
                        {'kind':'page_overflow_min_px', 'minPx':20},
                        {'kind':'page_overflow_max_px', 'maxPx':20}])
                    assert validation['ok'], validation
                    attempt = page.evaluate(scroll_js, 100)
                    assert not attempt['scrollSucceeded']
                    assert attempt['failureReason'] == 'insufficient-root-scroll-height'

                    page.set_content('<style>html,body{margin:0}</style>'
                                     '<div id="scroller" style="height:100px;width:200px;overflow:auto">'
                                     '<div style="height:600px;width:600px">content</div></div>')
                    attempt = page.evaluate(scroll_js, 100)
                    assert attempt['actualScrollY'] == 0
                    assert attempt['coverageStatus'] == 'insufficient'
                    container = next(c for c in attempt['internalScrollContainers'] if c['target'] == '#scroller')
                    assert container['vertical'] and container['horizontal']
                    assert container['coverageStatus'] == 'not-sampled'
                    assert FixtureValidator(page).run([{'kind':'page_overflow_max_px', 'maxPx':2}])['ok']

                    page.set_content('<meta name="viewport" content="width=device-width,initial-scale=1">'
                                     '<style>html,body{margin:0}</style><div style="height:2400px">tall</div>')
                    attempt = page.evaluate(scroll_js, 200)
                    assert attempt['scrollSucceeded'] and abs(attempt['actualScrollY'] - 200) <= 4
                finally:
                    context.close()
        finally:
            browser.close()
