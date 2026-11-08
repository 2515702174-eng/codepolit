"""Real DOM evidence for the two prompt-derived heading patterns."""
import os
from pathlib import Path

import pytest

pw_api = pytest.importorskip('playwright.sync_api')


@pytest.mark.browser
@pytest.mark.parametrize('filename', ['dom_snapshot.js', 'dom_snapshot_full.js'])
def test_heading_patterns_exclude_navigation_lists_and_plain_markup(filename):
    script = (Path(__file__).parents[1] / 'backend' / filename).read_text(encoding='utf-8')
    with pw_api.sync_playwright() as pw:
        channel = os.environ.get('CODEPILOT_BROWSER_CHANNEL')
        if not channel and not Path(pw.chromium.executable_path).exists():
            channel = 'chrome'
        browser = pw.chromium.launch(channel=channel, headless=True)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 2000})
            page.set_content("""
              <style>
                h2 {font: 24px Arial; margin: 4px 0}
                p {font: 12px Arial; margin: 0}
                section {margin: 12px 0}
                em {color: rgb(200,0,0)}
                strong {font-weight: inherit}
              </style>
              <main>
                <section><p>Overview</p><h2 id="a">Build <em>better</em> products</h2></section>
                <section><p>Details</p><h2 id="b">Ship <em>faster</em> today</h2></section>
                <section><p>Features</p><h2 id="c">Create <em>useful</em> tools</h2></section>
                <h2 id="plain">Our <strong>normal</strong> heading</h2>
                <p hidden>Hidden label</p><h2 id="hidden">Another heading</h2>
                <ul><li><p>List label</p><h2>List <em>styled</em> heading</h2></li></ul>
              </main>
              <nav><p>Navigation</p><h2>Menu <em>styled</em> heading</h2></nav>
            """)
            metrics = page.evaluate(script)['aesthetic']
            assert metrics['headings'] == 5
            assert metrics['eyebrowHeadings'] == 3
            assert metrics['accentedHeadings'] == 3
            assert {x['selector'] for x in metrics['patternExamples']} == {'#a', '#b', '#c'}
        finally:
            browser.close()
