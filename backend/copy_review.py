"""冗杂赘述（redundant-copy）复核线索分析。

纯数据模块：只吃 ``dom_snapshot.js`` 在 ``copyEnabled`` 时采集的可见文本、CTA
与展开状态证据，不点击、不提交、不执行页面业务操作，也不猜测按钮功能。

首版检测范围（全部为低严重度 suspected 线索）：

1. 完全重复与保守的近似重复文本；
2. 同一区域内的冗余 CTA（结合文字、目标与位置；目标未知时明确未知）；
3. 重复免责声明 / 仅参数不同的重复警告；
4. 默认展开且信息增量不足的说明堆叠。

明确排除：必要错误反馈、操作后果、影响结论可信度的限制说明，正常导航与页脚、
商品列表、首屏与页尾的重复 CTA、按需展开的技术详情。
"""
from __future__ import annotations

import re

THRESHOLDS = {
    # 参与重复比较的最小文本长度：过短的标签（如"更多""确定"）没有判别力。
    'minDuplicateLength': 12,
    # 近似重复：3-gram 字符 shingle 的 Jaccard 下限与长度比区间（保守，避免误伤改写文案）。
    'nearDuplicateJaccard': 0.85,
    'nearDuplicateLengthRatio': (0.8, 1.25),
    'minNearDuplicateLength': 24,
    # 同一区域冗余 CTA：至少 3 个、垂直跨度小于 400px（同一操作区内重复出现）。
    'ctaGroupMin': 3,
    'ctaGroupSpanPx': 400,
    # 仅参数不同的重复警告：至少 3 条、长度≥20；把数字/编号掩码后完全相同。
    'paramRepeatMin': 3,
    'paramRepeatMinLength': 20,
    # 默认展开的说明堆叠：至少 4 段、合计≥200 字，且内部近似重复≥1 对（信息增量不足）。
    'openStackMinBlocks': 4,
    'openStackMinChars': 200,
    # 需要"足够数据"才能说"未发现"：文本块少于该值时状态为 unknown。
    'minBlocks': 3,
    # 单次分析最多输出的线索数与证据条数。
    'maxSignals': 3,
    'maxEvidenceItems': 6,
    'maxEvidenceText': 160,
    # 首屏与页尾之间允许的正常重复 CTA（不计冗余）。
    'allowedTopFooterPair': 1,
}

_ERROR_ROLES = ('alert', 'status')
_ERROR_CLASS = re.compile(r'(?:^|[-_])(?:error|alert|warning|danger|invalid)(?:$|[-_])', re.IGNORECASE)
_NUMBER = re.compile(r'\d+|[A-Za-z0-9]{8,}')


def _normalize(text):
    return re.sub(r'\s+', ' ', (text or '')).strip()


def _shingles(text):
    compact = re.sub(r'\s+', '', text)
    if len(compact) < 3:
        return {compact} if compact else set()
    return {compact[i:i + 3] for i in range(len(compact) - 2)}


def _jaccard(left, right):
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def _is_necessary_feedback(block):
    """必要的错误反馈 / 状态提示不参与冗杂判定。"""
    if (block.get('role') or '') in _ERROR_ROLES:
        return True
    if block.get('live'):
        return True
    if block.get('errorStyle'):
        return True
    return False


def _merge_samples(samples):
    """同一视口跨滚动位置的采集合并；同一元素只保留最长的一条文本。"""
    merged = {}
    dropped = 0
    truncated = False
    for sample in samples or []:
        for block in sample.get('blocks') or []:
            selector = block.get('selector')
            text = _normalize(block.get('text'))
            if not selector or not text:
                continue
            current = merged.get(selector)
            if current is None or len(text) > len(current.get('text') or ''):
                merged[selector] = {**block, 'text': text}
            continue
        collection = sample.get('collection') or {}
        dropped += int(collection.get('copyDropped') or 0)
        truncated = truncated or collection.get('coverageStatus') == 'truncated' \
            or bool(sample.get('truncated'))
    blocks = list(merged.values())
    # 父子文本去重：短文本被更长的已保留文本完全包含且位置相邻时丢弃短的那条。
    blocks.sort(key=lambda item: len(item.get('text') or ''), reverse=True)
    kept = []
    for block in blocks:
        text = block.get('text') or ''
        duplicate_child = False
        for parent in kept:
            if text and text != parent.get('text') and text in (parent.get('text') or ''):
                top_a = (block.get('rect') or {}).get('top')
                top_b = (parent.get('rect') or {}).get('top')
                if top_a is None or top_b is None or abs(top_a - top_b) <= 40:
                    duplicate_child = True
                    break
        if not duplicate_child:
            kept.append(block)
    return kept, dropped, truncated


def _zones_of(blocks):
    return {block.get('zone') for block in blocks if block.get('zone')}


def _evidence_texts(blocks):
    return [{'selector': b.get('selector'), 'text': (b.get('text') or '')[:THRESHOLDS['maxEvidenceText']]}
            for b in blocks[:THRESHOLDS['maxEvidenceItems']]]


def _exact_duplicates(blocks):
    groups = {}
    for block in blocks:
        text = block.get('text') or ''
        if len(text) < THRESHOLDS['minDuplicateLength']:
            continue
        groups.setdefault(text, []).append(block)
    signals = []
    for text, group in groups.items():
        if len(group) < 2:
            continue
        zones = _zones_of(group)
        # 纯导航/页脚重复，或仅"首屏 + 页脚"各一次，属于正常结构。
        if zones and zones <= {'nav', 'footer'} and len(group) <= 2:
            continue
        if zones == {'main', 'footer'} and len(group) <= THRESHOLDS['allowedTopFooterPair'] + 1:
            continue
        signals.append({
            'kind': 'exact-duplicate-copy',
            'selectors': [b.get('selector') for b in group[:THRESHOLDS['maxEvidenceItems']]],
            'measured': {'occurrences': len(group), 'zones': sorted(zones), 'length': len(text),
                         'thresholds': {'minDuplicateLength': THRESHOLDS['minDuplicateLength']}},
            'summary': f"同一段文字（{len(text)} 字）在页面出现 {len(group)} 次，区域：{('、'.join(sorted(zones)) or '未知')}。",
            'evidence': _evidence_texts(group),
        })
        if len(signals) >= THRESHOLDS['maxSignals']:
            break
    return signals


def _near_duplicates(blocks):
    candidates = [b for b in blocks
                  if len(b.get('text') or '') >= THRESHOLDS['minNearDuplicateLength']]
    pairs, used = [], set()
    for index, first in enumerate(candidates):
        for second in candidates[index + 1:]:
            if first.get('text') == second.get('text'):
                continue
            length_a, length_b = len(first['text']), len(second['text'])
            ratio = length_a / length_b if length_b else 0
            if not (THRESHOLDS['nearDuplicateLengthRatio'][0] <= ratio <= THRESHOLDS['nearDuplicateLengthRatio'][1]):
                continue
            score = _jaccard(_shingles(first['text']), _shingles(second['text']))
            if score >= THRESHOLDS['nearDuplicateJaccard']:
                key = (first.get('selector'), second.get('selector'))
                if key in used:
                    continue
                used.add(key)
                pairs.append((first, second, score))
                break
    if not pairs:
        return []
    first, second, score = pairs[0]
    return [{
        'kind': 'near-duplicate-copy',
        'selectors': [first.get('selector'), second.get('selector')],
        'measured': {'similarity': round(score, 3), 'lengths': [len(first['text']), len(second['text'])],
                     'pairs': len(pairs),
                     'thresholds': {'jaccard': THRESHOLDS['nearDuplicateJaccard']}},
        'summary': (f"两段说明文字长度相近且高度相似（3-gram 相似度 {round(score, 3)}），"
                    f"疑似同一内容的改写重复；共发现 {len(pairs)} 对。"),
        'evidence': _evidence_texts([first, second]),
    }]


def _redundant_cta(ctas):
    groups = {}
    for cta in ctas or []:
        target = cta.get('target') or {}
        href = (target.get('href') or '').strip()
        text = _normalize(cta.get('text'))
        key = (cta.get('zone') or 'body', href or f"text:{text}")
        groups.setdefault(key, []).append(cta)
    signals = []
    for (zone, key), group in groups.items():
        if zone == 'footer':
            # 页脚重复 CTA 属于正常结构。
            continue
        if len(group) < THRESHOLDS['ctaGroupMin']:
            continue
        tops = [(item.get('rect') or {}).get('top') or 0 for item in group]
        span = max(tops) - min(tops)
        if span > THRESHOLDS['ctaGroupSpanPx']:
            continue
        targets = {(item.get('target') or {}).get('kind') for item in group}
        unknown_target = targets == {'unknown'}
        texts = {_normalize(item.get('text')) for item in group}
        if unknown_target and len(texts) > 1:
            # 目标未知且文字不同：无法确定是否重复，明确不猜测。
            continue
        signals.append({
            'kind': 'redundant-cta-group',
            'selectors': [item.get('selector') for item in group[:THRESHOLDS['maxEvidenceItems']]],
            'measured': {'zone': zone, 'count': len(group), 'verticalSpanPx': span,
                         'targetKinds': sorted(k for k in targets if k),
                         'target': 'unknown' if unknown_target else (group[0].get('target') or {}).get('href')
                                   or (group[0].get('target') or {}).get('formId'),
                         'textVariants': len(texts),
                         'thresholds': {k: THRESHOLDS[k] for k in ('ctaGroupMin', 'ctaGroupSpanPx')}},
            'summary': (f"同一区域（{zone}）内 {len(group)} 个行动入口指向同一目标/同一文案，"
                        f"垂直跨度 {span}px；目标" + ("未知，需人工确认。" if unknown_target else "相同，属于重复入口。")),
            'evidence': [{'selector': c.get('selector'), 'text': (c.get('text') or '')[:THRESHOLDS['maxEvidenceText']]}
                         for c in group[:THRESHOLDS['maxEvidenceItems']]],
        })
        if len(signals) >= 1:
            break
    return signals


def _parameter_repeats(blocks):
    groups = {}
    for block in blocks:
        text = block.get('text') or ''
        if len(text) < THRESHOLDS['paramRepeatMinLength']:
            continue
        template = _NUMBER.sub('#', text)
        groups.setdefault(template, set()).add(text)
    for template, variants in groups.items():
        if len(variants) >= THRESHOLDS['paramRepeatMin']:
            originals = [b for b in blocks if (b.get('text') or '') in variants]
            return [{
                'kind': 'parameter-only-repeat',
                'selectors': [b.get('selector') for b in originals[:THRESHOLDS['maxEvidenceItems']]],
                'measured': {'variants': len(variants), 'template': template[:THRESHOLDS['maxEvidenceText']],
                             'thresholds': {'paramRepeatMin': THRESHOLDS['paramRepeatMin']}},
                'summary': (f"{len(variants)} 条说明只有数字/编号不同、其余文字完全相同，"
                            "疑似同一提示的批量重复。"),
                'evidence': _evidence_texts(originals),
            }]
    return []


def _open_detail_stack(blocks):
    open_blocks = [b for b in blocks if (b.get('detailState') or '') in ('open-details', 'open-widget')]
    if len(open_blocks) < THRESHOLDS['openStackMinBlocks']:
        return []
    total_chars = sum(len(b.get('text') or '') for b in open_blocks)
    if total_chars < THRESHOLDS['openStackMinChars']:
        return []
    # 只有"信息增量不足"才算线索：内部存在近似重复，或大量文本共享同一模板。
    templates = {}
    for block in open_blocks:
        templates.setdefault(_NUMBER.sub('#', block.get('text') or ''), []).append(block)
    templated = max((len(group) for group in templates.values()), default=0)
    near_pairs = _near_duplicates(open_blocks)
    if templated < 2 and not near_pairs:
        return []
    return [{
        'kind': 'default-open-explanatory-stack',
        'selectors': [b.get('selector') for b in open_blocks[:THRESHOLDS['maxEvidenceItems']]],
        'measured': {'blocks': len(open_blocks), 'totalChars': total_chars,
                     'sharedTemplateGroup': templated, 'nearDuplicatePairs': len(near_pairs),
                     'thresholds': {k: THRESHOLDS[k] for k in ('openStackMinBlocks', 'openStackMinChars')}},
        'summary': (f"默认展开的说明区里有 {len(open_blocks)} 段、合计 {total_chars} 字的补充文本，"
                    "其中存在同模板或近似重复内容，信息增量可能不足。"),
        'evidence': _evidence_texts(open_blocks),
    }]


def analyze_copy(samples, viewport_id):
    """Analyze one viewport's aggregated text/CTA evidence."""
    if not samples:
        return {'status': 'unknown', 'signals': [],
                'coverage': {'reason': 'no-copy-samples', 'viewport': viewport_id}}
    blocks, dropped, truncated = _merge_samples(samples)
    ctas = []
    seen_cta = set()
    for sample in samples:
        for cta in sample.get('ctas') or []:
            selector = cta.get('selector')
            if selector and selector not in seen_cta:
                seen_cta.add(selector)
                ctas.append(cta)
    # 必要反馈不参与冗杂判定，但仍保留在 coverage 计数里，说明"是被排除而非遗漏"。
    necessary = [b for b in blocks if _is_necessary_feedback(b)]
    analyzable = [b for b in blocks if not _is_necessary_feedback(b)]
    coverage = {
        'viewport': viewport_id, 'samples': len(samples), 'textBlocks': len(blocks),
        'excludedNecessaryFeedback': len(necessary), 'ctas': len(ctas),
        'droppedByLimit': dropped, 'truncated': truncated,
        'thresholds': {k: THRESHOLDS[k] for k in ('minDuplicateLength', 'nearDuplicateJaccard',
                                                  'ctaGroupMin', 'paramRepeatMin', 'openStackMinBlocks')},
    }
    if len(analyzable) < THRESHOLDS['minBlocks'] and not ctas:
        coverage['reason'] = 'insufficient-copy-blocks'
        return {'status': 'unknown', 'signals': [], 'coverage': coverage}

    signals = []
    for collect in (_exact_duplicates(analyzable),
                    _redundant_cta(ctas),
                    _parameter_repeats(analyzable),
                    _open_detail_stack(analyzable),
                    _near_duplicates(analyzable)):
        for signal in collect:
            if len(signals) < THRESHOLDS['maxSignals']:
                signals.append(signal)
    if signals:
        return {'status': 'suspected', 'signals': signals, 'coverage': coverage}
    if truncated:
        coverage['reason'] = 'truncated-collection'
        return {'status': 'unknown', 'signals': [], 'coverage': coverage}
    coverage['reason'] = 'no-pattern-above-threshold'
    return {'status': 'not-triggered', 'signals': [], 'coverage': coverage}
