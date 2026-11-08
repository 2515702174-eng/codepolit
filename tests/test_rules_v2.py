"""Rule-registry baseline: four-level statuses, root-cause dedup, evidence, titles.

These tests target the executable rules in backend/rules.py; no browser needed.
"""
from backend.rules import evaluate, analyze, responsive_findings


def node(sel, left, right, top=10, bottom=40, text='', tag='div', stable='x',
         role=None, aria_name=None, important=False, clipped=False, in_view=None,
         ancestors=None, extra=None):
    n = dict(selector=sel, tag=tag, text=text, stableId=stable, role=role, ariaName=aria_name,
             rect=dict(left=left, right=right, top=top, bottom=bottom,
                       width=right - left, height=bottom - top),
             clipped=clipped,
             inViewport=in_view if in_view is not None else (right > 0 and left < 390),
             important=important, scrollWidth=10, clientWidth=10, overflowX='visible',
             ancestors=ancestors or [], visibleAreaRatio=1)
    if extra:
        n.update(extra)
    return n


def snap(nodes, width=390, height=844, doc_width=None, scroll=0, aesthetic=None):
    return dict(url='https://example.test/', width=width, height=height, scrollY=scroll,
                innerWidth=width, clientWidth=width,
                documentWidth=doc_width if doc_width is not None else width,
                documentHeight=1200, nodes=nodes, aesthetic=aesthetic or {})


def run(snapshot, checks, context=None):
    return evaluate(snapshot, 'mobile-390', checks, '/s.png', 'scan', context)


def test_page_overflow_absorbs_element_offenders_as_affected_scopes():
    # 页面横向滚动是主问题；越界元素只作为影响范围，不再单独计数。
    findings, statuses = run(snap([node('#wide', 0, 900, text='Fixed width content')], doc_width=900),
                             ['layout-overflow', 'element-out-of-bounds'])
    assert [f['type'] for f in findings] == ['layout-overflow']
    page = findings[0]
    assert page['ruleId'] == 'page-horizontal-overflow'
    assert page['reliability'] == 'confirmed'
    assert page['severity'] == 'high'
    assert '510px' in page['title']
    assert {a['selector'] for a in page['evidence']['affected']} == {'#wide'}
    assert statuses['page-horizontal-overflow'] == 'confirmed'
    assert statuses['element-out-of-bounds'] == 'suspected' or statuses['element-out-of-bounds'] == 'not-triggered'


def test_standalone_offscreen_element_is_suspected_with_measured_px():
    findings, statuses = run(snap([node('#drawer', -200, 60, text='Menu', tag='nav')]),
                             ['element-out-of-bounds'])
    assert len(findings) == 1
    finding = findings[0]
    assert finding['type'] == 'element-out-of-bounds'
    assert finding['reliability'] == 'suspected'
    assert '超出视口 200px' in finding['title']
    assert finding['evidence']['measured']['overshoot'] == 200
    assert statuses['element-out-of-bounds'] == 'suspected'


def test_fully_offscreen_elements_are_not_bounds_errors():
    findings, statuses = run(snap([node('#drawer', -300, 0, text='Menu', tag='nav'),
                                   node('#next', 390, 640, text='Next')]),
                             ['element-out-of-bounds'])
    assert findings == []
    assert statuses['element-out-of-bounds'] == 'not-triggered'


def test_clipped_text_on_non_important_element_is_not_reported():
    findings, statuses = run(snap([node('#clip', 10, 100, text='Long clipped paragraph',
                                         extra=dict(important=False, scrollWidth=340, clientWidth=90, overflowX='hidden'))]),
                             ['layout-overflow'])
    assert findings == []
    assert statuses['content-clipped'] == 'not-triggered'


def test_clipped_button_is_reported_as_suspected_clue():
    findings, statuses = run(snap([node('#submit', 10, 100, text='Submit', tag='button',
                                         important=True,
                                         extra=dict(scrollWidth=180, clientWidth=90, overflowX='hidden'))]),
                             ['layout-overflow'])
    assert len(findings) == 1
    finding = findings[0]
    assert finding['ruleId'] == 'content-clipped'
    assert finding['type'] == 'layout-overflow'
    assert finding['reliability'] == 'suspected'
    assert '90px' in finding['title']
    assert statuses['content-clipped'] == 'suspected'


def test_occlusion_keeps_cover_and_hit_point_evidence():
    hits = [{'x': 50, 'y': 20, 'hit': '#cover', 'rect': {'left': 0, 'right': 100, 'top': 0, 'bottom': 50}}]
    findings, statuses = run(snap([node('#save', 20, 90, text='Save', tag='button', important=True,
                                         extra=dict(coveredBy='#cover', occlusionPoints=hits))]),
                             ['occlusion'])
    assert len(findings) == 1
    finding = findings[0]
    assert finding['reliability'] == 'suspected'
    assert finding['evidence']['observed']['cover'] == '#cover'
    assert finding['evidence']['observed']['hitPoints'][0]['rect']['right'] == 100
    assert '疑似' in finding['title']
    assert statuses['occlusion'] == 'suspected'


def test_unstable_sampling_downgrades_confirmed_rules_to_suspected():
    findings, statuses = run(snap([node('#wide', 0, 900, text='Wide')], doc_width=900),
                             ['layout-overflow'],
                             context={'stable': False, 'truncated': False, 'failedResources': 0, 'brokenImages': 0})
    assert findings[0]['reliability'] == 'suspected'
    assert statuses['page-horizontal-overflow'] == 'suspected'


def test_incomplete_sampling_marks_rules_unknown_not_not_triggered():
    findings, statuses = run(snap([node('#ok', 10, 100)], doc_width=390),
                             ['layout-overflow', 'element-out-of-bounds'],
                             context={'stable': True, 'truncated': True, 'failedResources': 0, 'brokenImages': 0})
    assert findings == []
    assert statuses['page-horizontal-overflow'] == 'unknown'
    assert statuses['element-out-of-bounds'] == 'unknown'


def test_real_resources_failure_marks_rules_unknown():
    _, statuses = run(snap([node('#ok', 10, 100)]),
                      ['occlusion', 'layout-overflow'],
                      context={'stable': True, 'truncated': False, 'failedResources': 2, 'brokenImages': 1})
    assert statuses['occlusion'] == 'unknown'
    assert statuses['content-clipped'] == 'unknown'


def test_fingerprints_are_stable_across_scans_and_ids_are_stable_per_position():
    snapshot = snap([node('#panel', 300, 450, text='Panel')])
    first = run(snapshot, ['element-out-of-bounds'])[0][0]
    second = run(snapshot, ['element-out-of-bounds'])[0][0]
    assert first['id'] == second['id']          # same position -> same instance id
    assert first['fingerprint'] == second['fingerprint']
    # 断言"发现声明的版本 == 规则注册表声明的版本"：升版时不需要再改这里的字面量。
    from backend.rules import RULE_VERSION
    assert first['ruleVersion'] == RULE_VERSION['element-out-of-bounds']


def test_mobile_expanded_inner_width_does_not_hide_page_overflow():
    # Emulated mobile: window.innerWidth expands to the overflowing document
    # width (956) while the layout viewport stays 375. The layout viewport is
    # the honest reference, so horizontal scrolling must still be reported.
    data = snap([node('#wide', 0, 900, text='Wide content')], doc_width=956)
    data['width'] = 375
    data['clientWidth'] = 375
    data['innerWidth'] = 956
    findings, statuses = run(data, ['layout-overflow'])
    assert len(findings) == 1
    assert findings[0]['ruleId'] == 'page-horizontal-overflow'
    assert '581px' in findings[0]['title']
    assert statuses['page-horizontal-overflow'] == 'confirmed'


def test_classic_scrollbar_width_does_not_fake_overflow():
    # A classic scrollbar reduces the content viewport to 1425. A fitting
    # document also has scrollWidth=1425; 1440 here would be real 15px overflow.
    data = snap([node('#full', 0, 1425, text='Full width')], width=1425, doc_width=1425)
    data['width'] = 1425
    data['clientWidth'] = 1425
    data['innerWidth'] = 1440
    findings, _ = run(data, ['layout-overflow', 'element-out-of-bounds'])
    assert findings == []


def test_analyze_wrapper_stays_backward_compatible():
    findings = analyze(snap([node('#wide', 0, 900)], doc_width=900), 'mobile-390', ['layout-overflow'], '/s.png', 'scan')
    assert isinstance(findings, list) and findings[0]['type'] == 'layout-overflow'


def test_aesthetic_rule_requires_multiple_signals_and_is_a_low_clue():
    single = run(snap([], width=1440, aesthetic={'cards': 12}), ['template-aesthetic'], )
    assert single[0] == []
    merged = run(snap([], width=1440, aesthetic={'cards': 9, 'repeatedGroups': 5}), ['template-aesthetic'])
    findings = merged[0]
    assert len(findings) == 1
    assert findings[0]['severity'] == 'low'
    assert findings[0]['reliability'] == 'suspected'
    assert '不证明页面由 AI 生成' in findings[0]['evidence']['summary']


def test_responsive_uses_layout_viewport_not_expanded_inner_width():
    # Same emulated-mobile expansion as the page-overflow rule: innerWidth=956
    # must not be used to decide whether the element breaks the 375 viewport.
    small_node = node('header > button', 300, 624, text='Wide action', stable='wide-btn',
                      role=None, aria_name=None, important=True)
    large_node = node('header > button', 1300, 1430, text='Wide action', stable='wide-btn',
                      role=None, aria_name=None, important=True)
    small = snap([small_node])
    small['width'] = 375
    small['innerWidth'] = 956
    small['documentWidth'] = 956
    large = snap([large_node], width=1440, height=900, doc_width=1440)
    findings = responsive_findings([dict(snapshot=small, viewport='mobile-390', screenshot='/a'),
                                    dict(snapshot=large, viewport='desktop-1440', screenshot='/b')],
                                   ['responsive-anomaly'], 'scan')
    assert len(findings) == 1
    assert findings[0]['ruleId'] == 'responsive-regression'


def test_responsive_identity_must_include_role_and_name():
    small_node = node('header > div', 300, 420, text='Logo', stable='brand', role='link',
                      aria_name='品牌', important=True)
    large_node = node('header > div', 1300, 1430, text='Logo', stable='brand', role='link',
                      aria_name='品牌', important=True)
    small = snap([small_node])
    large = snap([large_node], width=1440, height=900, doc_width=1440)
    # 角色与名称相同，但文本相同、id 相同，窄屏越界 → 可比较并报告（疑似）
    findings = responsive_findings([dict(snapshot=small, viewport='mobile-390', screenshot='/a'),
                                    dict(snapshot=large, viewport='desktop-1440', screenshot='/b')],
                                   ['responsive-anomaly'], 'scan')
    assert len(findings) == 1 and findings[0]['reliability'] == 'suspected'
    # role 不同 → 身份不确定，不比较
    large['nodes'][0]['role'] = 'img'
    assert responsive_findings([dict(snapshot=small, viewport='mobile-390', screenshot='/a'),
                                dict(snapshot=large, viewport='desktop-1440', screenshot='/b')],
                               ['responsive-anomaly'], 'scan') == []
