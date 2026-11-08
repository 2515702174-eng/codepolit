"""Local axe-core bridge for the existing Python Playwright scanner.

Accessibility evidence is independent of design heuristics. Only explicit
violations become findings; incomplete checks remain manual-review evidence.
"""
import asyncio
from hashlib import sha256
import json

from .config import ROOT, VIEWPORTS

AXE_PATH = ROOT / 'node_modules' / 'axe-core' / 'axe.min.js'
CHECK = 'axe-accessibility'


async def run_axe(page):
    if not AXE_PATH.is_file():
        raise FileNotFoundError('Install axe-core with npm ci in the project root.')
    source = AXE_PATH.read_text(encoding='utf-8')
    locale_path = AXE_PATH.parent / 'locales' / 'zh_CN.json'
    locale = json.loads(locale_path.read_text(encoding='utf-8')) if locale_path.is_file() else None

    async def execute():
        # Execute locally through Playwright, including on pages with strict CSP.
        # No CDN request or additional network permission is needed.
        await page.evaluate(source)
        if locale:
            await page.evaluate('locale => window.axe.configure({locale})', locale)
        return await page.evaluate("""async () => {
            const result = await window.axe.run(document, {
                runOnly: {type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']},
                iframes: false
            });
            const project = rule => ({
                id: rule.id, impact: rule.impact, help: rule.help,
                helpUrl: rule.helpUrl, description: rule.description, tags: rule.tags,
                nodes: rule.nodes.map(node => {
                    let rect = null;
                    try {
                        if (node.target.length === 1 && typeof node.target[0] === 'string') {
                            const element = document.querySelector(node.target[0]);
                            if (element) {
                                const r = element.getBoundingClientRect();
                                rect = {x:r.x, y:r.y, width:r.width, height:r.height};
                            }
                        }
                    } catch (_) {}
                    return {target:node.target, html:node.html,
                        failureSummary:node.failureSummary, rect};
                })
            });
            return {testEngine:result.testEngine,
                violations:result.violations.map(project),
                incomplete:result.incomplete.map(project)};
        }""")

    return await asyncio.wait_for(execute(), timeout=15)


def axe_findings(result, scan_id, snapshot, viewport_id, screenshot, stable=True):
    """One finding per rule and target, retaining nested target paths verbatim."""
    width, height, label = VIEWPORTS[viewport_id]
    url = snapshot.get('url', '')
    engine = result.get('testEngine') or {}
    findings = []
    seen = set()
    for rule in result.get('violations', []):
        rule_id = 'axe-' + rule['id']
        for node in rule.get('nodes', []):
            target = node.get('target') or []
            target_key = json.dumps(target, ensure_ascii=False, sort_keys=True)
            key = (rule_id, target_key)
            if key in seen:
                continue
            seen.add(key)
            selector = (target[0] if len(target) == 1 and isinstance(target[0], str)
                        else target_key)
            fingerprint = sha256(f'{url}|{rule_id}|{target_key}'.encode()).hexdigest()[:24]
            digest = sha256(f'{scan_id}|{viewport_id}|{fingerprint}'.encode()).hexdigest()[:24]
            summary = node.get('failureSummary') or rule.get('description') or rule['help']
            reliability = 'confirmed' if stable else 'suspected'
            evidence = {
                'summary': summary, 'impact': rule.get('description', ''),
                'trigger': f'{label}；axe-core {engine.get("version", "unknown")} 自动检测',
                'reliability': reliability, 'confidence': .95 if stable else .5,
                'rect': node.get('rect'), 'screenshot': screenshot,
                'scrollY': snapshot.get('scrollY', 0),
                'sampleScope': snapshot.get('sampleScope', {'kind':'root'}),
                'axeRuleId': rule['id'], 'axeImpact': rule.get('impact'),
                'target': target, 'html': node.get('html', ''),
                'helpUrl': rule.get('helpUrl', ''), 'tags': rule.get('tags', []),
                'engine': engine,
            }
            findings.append({
                'id': 'f-' + digest, 'fingerprint': fingerprint,
                'ruleId': rule_id, 'rule_id': rule_id,
                'ruleVersion': engine.get('version', 'unknown'),
                'module': 'accessibility', 'category': 'accessibility', 'type': CHECK,
                'scanId': scan_id, 'title': '无障碍：' + rule['help'],
                'severity': {'critical':'critical', 'serious':'high', 'moderate':'medium',
                             'minor':'low'}.get(rule.get('impact'), 'low'),
                'confidence': evidence['confidence'], 'reliability': reliability,
                'rootCause': rule_id, 'selector': selector, 'url': url,
                'viewport': {'id':viewport_id, 'width':width, 'height':height, 'label':label},
                'evidence': evidence, 'suggestion': summary,
                'impact': rule.get('description', ''), 'status':'open',
                'screenshot': screenshot, 'source':'axe-core', 'heuristic':not stable,
                'review': {'mode':'deterministic', 'status':'not-required' if stable else 'pending'},
            })
    return findings
