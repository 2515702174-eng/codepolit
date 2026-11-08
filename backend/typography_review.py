"""排版模板化（typography-patterns）复核线索分析。

纯数据模块：只吃 ``dom_snapshot.js`` 在 ``typographyEnabled`` 时采集的排版证据，
不操作浏览器、不写数据库、不读取截图。返回项目既有的 findings/statuses 约定：

    {'status': 'suspected' | 'not-triggered' | 'unknown', 'signals': [...], 'coverage': {...}}

首版只回答两个问题，且都只作低严重度 suspected 线索：

1. 标题层级的**视觉区分不足**（相邻层级字号/字重/行高几乎没有差别）；
2. 多个**独立章节**使用高度重复的排版组合（字号/字重/行高/字距/对齐）。

明确不支持的判断：统一字体、统一间距、居中标题、正常列表重复本身都不是问题；
本模块不评价审美、不判断页面是否由 AI 生成。
"""
from __future__ import annotations

# 阈值集中定义。每条都写明依据，便于用正反样本回归。
THRESHOLDS = {
    # 少于这个数量的排版块无法判断"跨章节重复"，按 unknown 处理而不是"没问题"。
    'minBlocks': 6,
    # 标题层级对比至少需要 2 个标题；<3 个标题时"层级区分不足"没有可比对象。
    'minHeadings': 3,
    # 相邻标题层级视为"视觉上没有区分"的容差：字号 1.5px、行高 2px（亚像素取整级别）。
    'headingSizeTolerancePx': 1.5,
    'headingLineHeightTolerancePx': 2.0,
    # 跨章节重复组合：至少 3 个独立章节、至少 6 个文本块，且占非列表文本的 50% 以上。
    'repeatMinSections': 3,
    'repeatMinBlocks': 6,
    'repeatMinShare': 0.5,
    # 列表项占比达到该值时，判定为"正常列表重复"，不报告。
    'listShareExclusion': 0.7,
    # 单次分析最多输出的线索数，避免一个页面刷出大量同类条目。
    'maxSignals': 2,
    # 每个线索保留的证据元素数量上限。
    'maxEvidenceSelectors': 6,
}


def _key(block):
    return (round(float(block.get('fontSize') or 0), 1),
            int(block.get('fontWeight') or 400),
            round(float(block.get('lineHeight') or 0), 1),
            round(float(block.get('letterSpacing') or 0), 1),
            str(block.get('textAlign') or 'start'))


def _merge_samples(samples):
    """同一视口多个采样位置的排版证据合并：同一元素只保留一条。"""
    merged = {}
    dropped = 0
    for sample in samples or []:
        for block in sample.get('blocks') or []:
            selector = block.get('selector')
            if not selector:
                continue
            if selector in merged:
                # 后采样的记录更完整（样式不随滚动变化，位置以最后一次为准）。
                previous = merged[selector]
                if (block.get('textLength') or 0) > (previous.get('textLength') or 0):
                    merged[selector] = block
                continue
            merged[selector] = block
        collection = sample.get('collection') or {}
        dropped += int(collection.get('typographyDropped') or 0)
    return list(merged.values()), dropped


def _heading_hierarchy(blocks):
    headings = [b for b in blocks if b.get('isHeading')]
    if len(headings) < THRESHOLDS['minHeadings']:
        return None
    by_level = {}
    for heading in headings:
        by_level.setdefault(str(heading.get('role') or ''), []).append(heading)
    levels = sorted(by_level, key=lambda name: int(name[1]) if name[1:].isdigit() else 9)
    collapsed = []
    for upper, lower in zip(levels, levels[1:]):
        if not (upper[1:].isdigit() and lower[1:].isdigit()):
            continue
        if int(lower[1:]) != int(upper[1:]) + 1:
            continue
        for a in by_level[upper]:
            for b in by_level[lower]:
                size_gap = abs(float(a.get('fontSize') or 0) - float(b.get('fontSize') or 0))
                line_gap = abs(float(a.get('lineHeight') or 0) - float(b.get('lineHeight') or 0))
                if (size_gap <= THRESHOLDS['headingSizeTolerancePx']
                        and int(a.get('fontWeight') or 400) == int(b.get('fontWeight') or 400)
                        and line_gap <= THRESHOLDS['headingLineHeightTolerancePx']):
                    collapsed.append({'upper': a, 'lower': b, 'sizeGap': round(size_gap, 1)})
    if not collapsed:
        return None
    pair = collapsed[0]
    return {
        'kind': 'heading-hierarchy-flat',
        'selectors': [pair['upper'].get('selector'), pair['lower'].get('selector')],
        'measured': {
            'levels': [pair['upper'].get('role'), pair['lower'].get('role')],
            'fontSize': [pair['upper'].get('fontSize'), pair['lower'].get('fontSize')],
            'fontWeight': [pair['upper'].get('fontWeight'), pair['lower'].get('fontWeight')],
            'lineHeight': [pair['upper'].get('lineHeight'), pair['lower'].get('lineHeight')],
            'collapsedPairs': len(collapsed),
            'tolerancePx': THRESHOLDS['headingSizeTolerancePx'],
        },
        'summary': (f"相邻标题层级 {pair['upper'].get('role')} / {pair['lower'].get('role')} 的字号、字重与行高几乎相同"
                    f"（字号差 {round(pair['sizeGap'], 1)}px），层级难以从视觉上区分。"),
    }


def _repeated_combo(blocks):
    body = [b for b in blocks if not b.get('isHeading')]
    if len(body) < THRESHOLDS['repeatMinBlocks']:
        return None
    if body and sum(1 for b in body if b.get('listItem')) / len(body) >= THRESHOLDS['listShareExclusion']:
        # 正常列表重复：不作为排版模板化线索。
        return None
    groups = {}
    for block in body:
        groups.setdefault(_key(block), []).append(block)
    best_key, best_blocks, best_sections = None, [], set()
    for key, group in groups.items():
        sections = {b.get('section') for b in group if b.get('section')}
        if len(sections) > len(best_sections) or (len(sections) == len(best_sections) and len(group) > len(best_blocks)):
            best_key, best_blocks, best_sections = key, group, sections
    if best_key is None:
        return None
    share = len(best_blocks) / len(body)
    if len(best_sections) < THRESHOLDS['repeatMinSections'] or len(best_blocks) < THRESHOLDS['repeatMinBlocks']:
        return None
    if share < THRESHOLDS['repeatMinShare']:
        return None
    fontSize, fontWeight, lineHeight, letterSpacing, textAlign = best_key
    return {
        'kind': 'shared-typography-combo',
        'selectors': [b.get('selector') for b in best_blocks[:THRESHOLDS['maxEvidenceSelectors']]],
        'measured': {
            'fontSize': fontSize, 'fontWeight': fontWeight, 'lineHeight': lineHeight,
            'letterSpacing': letterSpacing, 'textAlign': textAlign,
            'sections': len(best_sections), 'blocks': len(best_blocks), 'share': round(share, 2),
            'thresholds': {k: THRESHOLDS[k] for k in ('repeatMinSections', 'repeatMinBlocks', 'repeatMinShare')},
        },
        'summary': (f"{len(best_sections)} 个独立章节、{len(best_blocks)} 个文本块共用同一组排版参数"
                    f"（{fontSize}px / {fontWeight} / 行高 {lineHeight}px / 对齐 {textAlign}，占非列表文本 {round(share * 100)}%）。"),
    }


def analyze_typography(samples, viewport_id):
    """Analyze one viewport's aggregated typography evidence."""
    if not samples:
        return {'status': 'unknown', 'signals': [],
                'coverage': {'reason': 'no-typography-samples', 'viewport': viewport_id}}
    blocks, dropped = _merge_samples(samples)
    collections = [sample.get('collection') or {} for sample in samples]
    truncated = bool(dropped) or any(c.get('coverageStatus') == 'truncated' for c in collections) \
        or any(sample.get('truncated') for sample in samples)
    coverage = {
        'viewport': viewport_id, 'samples': len(samples), 'blocks': len(blocks),
        'droppedByLimit': dropped, 'truncated': truncated,
        'thresholds': {k: THRESHOLDS[k] for k in ('minBlocks', 'minHeadings', 'repeatMinSections', 'repeatMinBlocks')},
    }
    if len(blocks) < THRESHOLDS['minBlocks']:
        coverage['reason'] = 'insufficient-typography-blocks'
        return {'status': 'unknown', 'signals': [], 'coverage': coverage}

    signals = []
    for candidate in (_heading_hierarchy(blocks), _repeated_combo(blocks)):
        if candidate and len(signals) < THRESHOLDS['maxSignals']:
            signals.append(candidate)
    if signals:
        return {'status': 'suspected', 'signals': signals, 'coverage': coverage}
    if truncated:
        # 采集被截断时，不能把"没触发"当成"页面正常"。
        coverage['reason'] = 'truncated-collection'
        return {'status': 'unknown', 'signals': [], 'coverage': coverage}
    coverage['reason'] = 'no-pattern-above-threshold'
    return {'status': 'not-triggered', 'signals': [], 'coverage': coverage}
