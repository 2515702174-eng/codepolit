"""Design reviewers: typography-patterns and redundant-copy.

These are pure-data tests (no browser): they exercise the analyzers with synthetic
samples, plus the finding factory that connects them to the existing rule/finding
chain. Browser collection is covered by ``tests/test_design_review_browser.py``.
"""
import pytest

from backend.config import CHECKS, DESIGN_CHECKS
from backend.copy_review import THRESHOLDS as COPY_THRESHOLDS
from backend.copy_review import analyze_copy
from backend.rules import RULES, make_design_finding
from backend.typography_review import THRESHOLDS as TYPO_THRESHOLDS
from backend.typography_review import analyze_typography


def heading(selector, level, size=24, weight=700, line_height=1.3, section='#s1'):
    return {'selector': selector, 'role': f'h{level}', 'isHeading': True, 'section': section,
            'fontSize': size, 'fontWeight': weight, 'lineHeight': size * line_height,
            'letterSpacing': 0, 'textAlign': 'start', 'width': 600, 'textLength': 10,
            'listItem': False, 'rect': {'top': 0, 'left': 0}}


def text(selector, body, size=16, weight=400, line_height=1.6, section='#s1', align='start',
         list_item=False, detail=None, zone='main', role=None, live=None, error_style=False, top=0):
    return {'selector': selector, 'role': 'body-text', 'isHeading': False, 'section': section,
            'fontSize': size, 'fontWeight': weight, 'lineHeight': size * line_height,
            'letterSpacing': 0, 'textAlign': align, 'width': 600, 'textLength': len(body),
            'listItem': list_item, 'rect': {'top': top, 'left': 0},
            'text': body, 'zone': zone, 'detailState': detail or 'always-visible',
            'live': live, 'errorStyle': error_style}


def sample(blocks=None, copy_blocks=None, ctas=None, truncated=False, scroll=0):
    return {'scrollY': scroll, 'screenshot': '/shot.png', 'truncated': truncated,
            'typography': blocks or [], 'copyBlocks': copy_blocks or [], 'ctaBlocks': ctas or [],
            'collection': {'coverageStatus': 'truncated' if truncated else 'complete'}}


def cta(selector, body, href=None, zone='main', top=0, kind=None):
    target = {'kind': kind or ('link' if href else 'unknown'), 'href': href}
    return {'selector': selector, 'text': body, 'accessibilityName': None, 'zone': zone,
            'detailState': 'always-visible', 'target': target, 'rect': {'top': top, 'left': 0}}


# --------------------------------------------------------------------------- #
# 检查项注册
# --------------------------------------------------------------------------- #
def test_design_checks_registered_without_changing_defaults():
    assert 'typography-patterns' in CHECKS and 'redundant-copy' in CHECKS
    assert set(DESIGN_CHECKS) == {'template-aesthetic', 'ai-style-signals',
                                  'typography-patterns', 'redundant-copy'}
    from backend.config import DEFAULT_CHECKS
    assert not {'typography-patterns', 'redundant-copy'} & set(DEFAULT_CHECKS)
    for rule_id in ('typography-patterns', 'redundant-copy'):
        assert RULES[rule_id]['module'] == 'design'
        assert RULES[rule_id]['severity'].startswith('low')
        assert RULES[rule_id]['levels'].startswith('suspected')


# --------------------------------------------------------------------------- #
# 排版模板化
# --------------------------------------------------------------------------- #
def test_flat_heading_hierarchy_is_flagged():
    blocks = [heading('#h1', 1, size=30), heading('#h2', 2, size=22),
              heading('#h3', 3, size=22), heading('#h4', 4, size=22)]
    blocks += [text(f'#p{i}', f'正文段落内容 {i} 号', section='#s1') for i in range(4)]
    result = analyze_typography([sample(blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'suspected'
    kinds = {signal['kind'] for signal in result['signals']}
    assert 'heading-hierarchy-flat' in kinds
    signal = next(s for s in result['signals'] if s['kind'] == 'heading-hierarchy-flat')
    assert signal['selectors'][:2] == ['#h2', '#h3']
    assert signal['measured']['fontSize'] == [22, 22]


def test_distinct_heading_hierarchy_is_quiet():
    blocks = [heading('#h1', 1, size=32), heading('#h2', 2, size=24),
              heading('#h3', 3, size=18)]
    blocks += [text(f'#p{i}', f'不同章节的正文 {i}', section=f'#s{i}', size=16) for i in range(4)]
    result = analyze_typography([sample(blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'not-triggered'
    assert result['signals'] == []


def test_repeated_typography_across_sections_is_flagged():
    blocks = [heading('#h2', 2, size=26)]
    for index in range(3):
        blocks.append(text(f'#s{index}-a', f'章节 {index} 的第一段说明文字', section=f'#s{index}'))
        blocks.append(text(f'#s{index}-b', f'章节 {index} 的第二段说明文字', section=f'#s{index}'))
    result = analyze_typography([sample(blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'suspected'
    signal = next(s for s in result['signals'] if s['kind'] == 'shared-typography-combo')
    assert signal['measured']['sections'] == 3
    assert signal['measured']['blocks'] >= TYPO_THRESHOLDS['repeatMinBlocks']


def test_normal_list_repetition_is_not_flagged():
    blocks = [heading('#h2', 2, size=26)]
    blocks += [text(f'#li{i}', f'商品条目 {i} 的短说明', list_item=True, section='#list')
               for i in range(10)]
    result = analyze_typography([sample(blocks=blocks)], 'mobile-390')
    assert result['status'] == 'not-triggered'


def test_uniform_typography_with_nowrap_and_centered_heading_is_quiet():
    # 统一字体/间距、居中标题本身不是排版模板化问题。
    blocks = [heading('#h1', 1, size=28), heading('#h2', 2, size=20)]
    blocks += [text(f'#p{i}', f'同字号正文 {i}', size=15, align='center', section=f'#s{i}')
               for i in range(5)]
    result = analyze_typography([sample(blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'not-triggered'


def test_same_element_across_scroll_positions_is_counted_once():
    blocks = [heading('#h2', 2, size=26)]
    for index in range(3):
        blocks.append(text(f'#s{index}', f'章节 {index} 的说明文字', section=f'#s{index}'))
    for index in range(3):
        blocks.append(text(f'#t{index}', f'补充说明 {index}', section=f'#s{index}'))
    result = analyze_typography([sample(blocks=blocks, scroll=0), sample(blocks=blocks, scroll=800)],
                                'desktop-1440')
    coverage = result['coverage']
    assert coverage['samples'] == 2
    assert coverage['blocks'] == len({b['selector'] for b in blocks})


def test_insufficient_or_truncated_typography_is_unknown_not_clean():
    few = [heading('#h2', 2, size=24)]
    assert analyze_typography([sample(blocks=few)], 'desktop-1440')['status'] == 'unknown'
    many = [heading('#h2', 2, size=26)] + [
        text(f'#p{i}', f'普通正文内容 {i}', section=f'#s{i}') for i in range(8)]
    truncated = analyze_typography([sample(blocks=many, truncated=True)], 'desktop-1440')
    assert truncated['status'] == 'suspected'   # 命中优先于截断
    clean_truncated = analyze_typography(
        [sample(blocks=many[:6], truncated=True)], 'desktop-1440')
    assert clean_truncated['status'] == 'unknown'
    assert clean_truncated['coverage']['reason'] == 'truncated-collection'
    assert analyze_typography([], 'desktop-1440')['status'] == 'unknown'


# --------------------------------------------------------------------------- #
# 冗杂赘述
# --------------------------------------------------------------------------- #
LONG = '这是一段用于验证重复检测的完整说明文字，长度足够参与比较。'


def test_exact_duplicate_copy_is_flagged():
    blocks = [text('#a', LONG, zone='main', top=0), text('#b', LONG, zone='main', top=400),
              text('#c', LONG, zone='aside', top=800)]
    result = analyze_copy([sample(copy_blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'suspected'
    signal = next(s for s in result['signals'] if s['kind'] == 'exact-duplicate-copy')
    assert signal['measured']['occurrences'] == 3
    assert signal['evidence'][0]['text'] == LONG


def test_nav_and_footer_duplicates_are_excluded():
    blocks = [text('#n1', LONG, zone='nav'), text('#n2', LONG, zone='nav'),
              text('#f1', '页脚法律声明文字长度足够参与比较，属于正常结构。', zone='footer'),
              text('#f2', '页脚法律声明文字长度足够参与比较，属于正常结构。', zone='footer')]
    result = analyze_copy([sample(copy_blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'not-triggered'


def test_near_duplicate_copy_is_conservative():
    first = '下单后我们会在一个工作日内确认库存并安排发货，节假日的处理时间可能顺延。'
    second = '下单后我们会在一个工作日内确认库存并安排发货，节假日期间的处理时间可能顺延。'
    result = analyze_copy([sample(copy_blocks=[text('#a', first), text('#b', second)])], 'desktop-1440')
    assert result['status'] == 'suspected'
    assert any(signal['kind'] == 'near-duplicate-copy' for signal in result['signals'])
    # 明显不同的两段说明不应命中。
    other = analyze_copy([sample(copy_blocks=[
        text('#a', first), text('#b', '退款将原路退回，到账时间取决于发卡行处理速度。')])],
        'desktop-1440')
    assert other['status'] == 'not-triggered'


def test_redundant_cta_in_same_zone_is_flagged():
    ctas = [cta('#c1', '立即下单', href='https://example.com/order', top=10),
            cta('#c2', '立即下单', href='https://example.com/order', top=80),
            cta('#c3', '立即下单', href='https://example.com/order', top=150)]
    result = analyze_copy([sample(copy_blocks=[text('#p', LONG)], ctas=ctas)], 'desktop-1440')
    assert result['status'] == 'suspected'
    signal = next(s for s in result['signals'] if s['kind'] == 'redundant-cta-group')
    assert signal['measured']['count'] == 3
    assert signal['measured']['target'] == 'https://example.com/order'


def test_unknown_cta_target_with_different_labels_is_not_guessed():
    ctas = [cta('#c1', '了解更多', top=10), cta('#c2', '联系客服', top=60),
            cta('#c3', '查看详情', top=110)]
    result = analyze_copy([sample(copy_blocks=[text('#p', LONG)], ctas=ctas)], 'desktop-1440')
    assert result['status'] == 'not-triggered'


def test_footer_cta_repetition_and_top_footer_pair_are_excluded():
    ctas = [cta('#c1', '立即下单', href='https://example.com/order', zone='main', top=10),
            cta('#c2', '立即下单', href='https://example.com/order', zone='footer', top=2000)]
    result = analyze_copy([sample(copy_blocks=[text('#p', LONG)], ctas=ctas)], 'desktop-1440')
    assert result['status'] == 'not-triggered'


def test_parameter_only_repeat_is_flagged():
    blocks = [text('#w1', '当前版本要求 3 个字段完整填写后才能提交申请。'),
              text('#w2', '当前版本要求 5 个字段完整填写后才能提交申请。'),
              text('#w3', '当前版本要求 8 个字段完整填写后才能提交申请。')]
    result = analyze_copy([sample(copy_blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'suspected'
    assert any(signal['kind'] == 'parameter-only-repeat' for signal in result['signals'])


def test_default_open_stack_is_flagged_but_closed_details_are_not():
    opened = [text(f'#d{i}', f'内部诊断说明第 {i} 条：采样位置与规则命中情况如下。',
                   detail='open-details', section='#diag') for i in range(5)]
    result = analyze_copy([sample(copy_blocks=opened)], 'desktop-1440')
    assert result['status'] == 'suspected'
    assert any(signal['kind'] == 'default-open-explanatory-stack' for signal in result['signals'])

    closed = [text(f'#d{i}', f'内部诊断说明第 {i} 条：采样位置与规则命中情况如下。',
                   detail='closed-details', section='#diag') for i in range(5)]
    quiet = analyze_copy([sample(copy_blocks=closed)], 'desktop-1440')
    assert quiet['status'] == 'not-triggered'


def test_necessary_feedback_is_excluded_from_redundancy():
    blocks = [text('#e1', '密码需为 6–12 位且包含大写字母、小写字母和数字。', role='alert'),
              text('#e2', '密码需为 6–12 位且包含大写字母、小写字母和数字。', live='polite'),
              text('#e3', '密码需为 6–12 位且包含大写字母、小写字母和数字。', error_style=True)]
    result = analyze_copy([sample(copy_blocks=blocks)], 'desktop-1440')
    assert result['status'] == 'unknown'          # 只剩必要反馈，不能判"未发现"
    assert result['coverage']['excludedNecessaryFeedback'] == 3
    assert result['signals'] == []


def test_parent_child_text_duplication_is_collapsed():
    parent = text('#card', '完整说明：' + LONG + '（含补充信息）')
    child = text('#card-note', LONG, top=0)
    result = analyze_copy([sample(copy_blocks=[parent, child])], 'desktop-1440')
    assert result['status'] == 'not-triggered'


def test_missing_or_truncated_copy_is_unknown():
    assert analyze_copy([], 'desktop-1440')['status'] == 'unknown'
    truncated = analyze_copy([sample(copy_blocks=[text('#a', LONG)], truncated=True)], 'desktop-1440')
    assert truncated['status'] == 'unknown'
    assert truncated['coverage']['reason'] in ('truncated-collection', 'insufficient-copy-blocks')


def test_thresholds_are_documented_and_concentrated():
    for name, value in COPY_THRESHOLDS.items():
        assert value is not None, name
    for name, value in TYPO_THRESHOLDS.items():
        assert value is not None, name
    assert COPY_THRESHOLDS['nearDuplicateJaccard'] >= 0.8   # 保守匹配
    assert TYPO_THRESHOLDS['repeatMinSections'] >= 3


# --------------------------------------------------------------------------- #
# finding 构造与既有链路兼容
# --------------------------------------------------------------------------- #
def test_design_finding_uses_existing_contract():
    snapshot = {'url': 'https://example.test/page', 'height': 900}
    finding = make_design_finding('redundant-copy', 'scan123', snapshot, 'desktop-1440',
                                  '#dup', '桌面 1440：重复文案', '同一段文字出现 3 次。', '合并重复说明。',
                                  {'signal': 'exact-duplicate-copy', 'measured': {'occurrences': 3}},
                                  screenshot='/api/scans/scan123/screenshots/desktop-1440-0.png')
    assert finding['ruleId'] == 'redundant-copy'
    assert finding['module'] == 'design'
    assert finding['severity'] == 'low'
    assert finding['reliability'] == 'suspected'
    assert finding['heuristic'] is True
    assert finding['selector'] == '#dup'
    assert finding['evidence']['screenshot'].endswith('desktop-1440-0.png')
    assert finding['evidence']['measured']['occurrences'] == 3
    assert finding['review']['mode'] == 'visual-llm'
    assert finding['review']['status'] == 'not-configured'
    assert finding['fingerprint'] and finding['rootCause'] == 'redundant-copy'


def test_typography_finding_and_rule_ids_are_registered():
    snapshot = {'url': 'https://example.test/page', 'height': 900}
    finding = make_design_finding('typography-patterns', 'scan123', snapshot, 'mobile-390',
                                  '#h3', '手机 390：层级区分不足', '相邻标题层级字号相同。',
                                  '提高层级差异。', {'signal': 'heading-hierarchy-flat',
                                                   'measured': {'fontSize': [22, 22]}})
    assert finding['type'] == 'typography-patterns'
    assert finding['category'] == 'typography'
    assert finding['ruleVersion'] == RULES and False or finding['ruleVersion'] == '1.0.0'


def test_geometry_evaluate_ignores_new_design_checks():
    from backend.rules import evaluate
    snapshot = {'url': 'https://example.test', 'width': 1440, 'innerWidth': 1440, 'height': 900,
                'documentWidth': 1440, 'documentHeight': 900, 'scrollY': 0, 'nodes': []}
    findings, statuses = evaluate(snapshot, 'desktop-1440', ['layout-overflow'], None, 'scan')
    assert findings == []
    assert 'typography-patterns' not in statuses and 'redundant-copy' not in statuses
