from backend.rules import analyze
import pytest


def snapshot(aesthetic):
    return {
        'url': 'https://example.com',
        'scrollY': 0,
        'documentWidth': 1440,
        'nodes': [],
        'aesthetic': aesthetic,
    }


def test_template_aesthetic_requires_multiple_signals():
    findings = analyze(snapshot({'cards': 12}), 'desktop-1440', ['template-aesthetic'], '/shot.png', 'scan')
    assert findings == []


def test_template_aesthetic_reports_evidence_not_ai_probability():
    findings = analyze(snapshot({'cards': 9, 'repeatedGroups': 5}), 'desktop-1440', ['template-aesthetic'], '/shot.png', 'scan')
    assert len(findings) == 1
    finding = findings[0]
    assert finding['type'] == 'template-aesthetic'
    assert finding['severity'] == 'low'
    assert finding['heuristic'] is True
    assert '不证明页面由 AI 生成' in finding['evidence']['summary']


def test_ai_style_signals_requires_combination_and_never_claims_origin():
    assert analyze(snapshot({'pills': 20}), 'desktop-1440', ['ai-style-signals'], '/shot.png', 'scan') == []
    findings = analyze(snapshot({'pills': 9, 'gradients': 4, 'shadows': 7}),
                       'desktop-1440', ['ai-style-signals'], '/shot.png', 'scan')
    assert len(findings) == 1
    finding = findings[0]
    assert finding['ruleId'] == 'ai-style-signal'
    assert finding['module'] == 'design'
    assert finding['reliability'] == 'suspected'
    assert '不是 AI 生成来源鉴定' in finding['evidence']['summary']


def test_repeated_eyebrows_require_another_signal_and_keep_source():
    metrics = {'headings': 4, 'eyebrowHeadings': 4}
    assert analyze(snapshot(metrics), 'desktop-1440', ['template-aesthetic'], '/s.png', 's') == []
    metrics.update(cards=6, patternExamples=[{'selector': '#heading', 'eyebrow': True}])
    hit, = analyze(snapshot(metrics), 'desktop-1440', ['template-aesthetic'], '/s.png', 's')
    assert hit['reliability'] == 'suspected'
    assert hit['ruleVersion'] == '2.1.0'
    assert hit['evidence']['measured']['eyebrowHeadings'] == 4
    assert hit['evidence']['ruleSources'][0]['kind'] == 'design-guidance'
    assert hit['evidence']['patternExamples'][0]['selector'] == '#heading'


@pytest.mark.parametrize('total,count', [(3, 3), (8, 4), (0, 5), (4, 5)])
def test_eyebrow_small_low_share_or_invalid_counts_are_quiet(total, count):
    metrics = {'cards': 6, 'headings': total, 'eyebrowHeadings': count}
    assert analyze(snapshot(metrics), 'desktop-1440', ['template-aesthetic'], '/s.png', 's') == []


def test_accents_need_three_signal_families_and_sufficient_share():
    metrics = {'headings': 5, 'accentedHeadings': 3, 'pills': 8}
    assert analyze(snapshot(metrics), 'desktop-1440', ['ai-style-signals'], '/s.png', 's') == []
    metrics['gradients'] = 3
    hit, = analyze(snapshot(metrics), 'desktop-1440', ['ai-style-signals'], '/s.png', 's')
    assert hit['reliability'] == 'suspected' and hit['severity'] == 'low'
    assert hit['evidence']['measured']['accentedHeadings'] == 3
    metrics['headings'] = 6
    assert analyze(snapshot(metrics), 'desktop-1440', ['ai-style-signals'], '/s.png', 's') == []

