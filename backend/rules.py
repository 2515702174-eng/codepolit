"""Geometry and design rule registry.

Separation of concerns:
- geometry rules describe measurable layout deviations (overflow, bounds,
  clipping, occlusion, responsive regressions);
- design rules describe only observable template-style clues (needs human
  review by page type; DOM/CSS sampling cannot judge aesthetics).

Every finding carries: ruleId, ruleVersion, module, category, reliability
(confirmed | suspected), severity (impact only), a measured-value payload,
exclusions, evidence links and a cross-scan fingerprint. "not-triggered" and
"unknown" are reported through the per-sample rule status matrix (see
evaluate()), never through findings, and never as "page is fine".

This module only measures. It does not claim visual semantics that the
sampling cannot support (no screenshots interpretation, no AI-origin claims).
"""
from hashlib import sha256

from .config import VIEWPORTS

RULE_VERSION = {
    'page-horizontal-overflow': '2.2.0',
    'element-out-of-bounds': '2.1.0',
    'content-clipped': '2.1.0',
    'occlusion': '2.1.0',
    'responsive-regression': '2.0.0',
    'template-signal': '2.1.0',
    'ai-style-signal': '1.1.0',
    'text-clipping': '1.1.0',
    'media-sizing': '1.1.0',
    'resource-failure': '1.2.0',
    'scroll-container-clipping': '1.2.0',
    'box-model-overflow': '1.1.0',
    'table-overflow': '1.1.0',
    'reduced-motion': '1.1.0',
    'typography-patterns': '1.0.0',
    'redundant-copy': '1.0.0',
}

# Rule metadata is part of the contract: the executable functions below are the
# single source of truth, and the tests in tests/ exercise the documented
# triggers, exclusions and tolerances directly.
RULES = {
    'page-horizontal-overflow': {
        'module': 'geometry', 'category': 'overflow', 'check': 'layout-overflow',
        'scope': '主文档整页宽于视口，用户可横向滚动页面',
        'requirements': '采样稳定后的 documentWidth / clientWidth / innerWidth',
        'triggers': '主文档 scrollWidth > 布局视口 clientWidth + 2px 且采样稳定；不以 innerWidth 扩张掩盖溢出',
        'exclusions': '完全离屏元素本身不作为页面溢出证据；滚动容器内部内容不算页面溢出',
        'tolerance': '2px：getBoundingClientRect 亚像素取整误差；超出 2px 才报告',
        'evidence': '文档宽、有效视口宽、溢出像素、可见受影响元素列表、截图与滚动位置',
        'levels': '采样稳定 → confirmed；等待超时/截断/资源失败 → suspected 并标记需复核',
        'severity': 'high：横向滚动影响整页阅读与操作',
        'rootCause': 'document-overflow',
    },
    'element-out-of-bounds': {
        'module': 'geometry', 'category': 'bounds', 'check': 'element-out-of-bounds',
        'scope': '可见元素自身超出视口左右边界，且页面未因此产生横向滚动',
        'requirements': '元素 rect、裁剪祖先链、可见面积比例',
        'triggers': '元素与视口相交、未被祖先裁切、left < -2 或 right > 有效视口宽 + 2',
        'exclusions': '完全离屏元素；被滚动/裁剪容器包含的内容；由页面横向滚动造成的越界改由页面溢出报告',
        'tolerance': '2px：元素像素量化误差；左右方向分别计算超出量',
        'evidence': '元素 rect、视口宽、左右超出像素、可见面积比例、截图',
        'levels': 'suspected：没有横向滚动影响时不能仅凭越界断言缺陷',
        'severity': 'medium：可能截断内容或操作入口',
        'rootCause': 'offscreen-element',
    },
    'content-clipped': {
        'module': 'geometry', 'category': 'clipping', 'check': 'layout-overflow',
        'scope': '可交互或承载关键内容的元素被 overflow:hidden/clip 横向裁切',
        'requirements': '元素 scrollWidth/clientWidth、overflow-x、重要性、滚动容器上下文',
        'triggers': '元素在视口内、overflowX 为 hidden 或 clip、scrollWidth > clientWidth + 2、且属于关键控件',
        'exclusions': '合法滚动容器内的内容；纯装饰裁切；省略号截断（需人工确认内容意图）',
        'tolerance': '2px：滚动宽与客户宽量化误差',
        'evidence': '裁切像素差、overflow-x、元素 role/名称、截图',
        'levels': 'suspected：缺少交互与内容意图证据时只能作为线索',
        'severity': 'medium：按钮/表单/关键操作被裁切时影响操作',
        'rootCause': 'content-clipped',
    },
    'occlusion': {
        'module': 'geometry', 'category': 'occlusion', 'check': 'occlusion',
        'scope': '关键可交互元素被其它元素整体覆盖',
        'requirements': '五个可见区域采样点的实际命中元素与坐标',
        'triggers': '元素在视口内且可交互，其可见区域五个采样点全部命中同一覆盖元素（或其后代）',
        'exclusions': '元素自身与后代；合法祖先关系；离屏部分不参与采样（不夹到视口边缘）',
        'tolerance': '采样点取元素可见区域 25/50/75% 位置；到像素取整',
        'evidence': '覆盖元素选择器与 rect、命中点坐标、覆盖面积、截图',
        'levels': 'suspected：静态采样无法识别正常弹层/展开菜单，需人工确认',
        'severity': 'medium：关键操作可能无法点击',
        'rootCause': 'overlay',
    },
    'responsive-regression': {
        'module': 'geometry', 'category': 'responsive', 'check': 'responsive-anomaly',
        'scope': '同一元素在窄视口新增横向越界，在宽视口可容纳',
        'requirements': '元素身份（id/role/名称/文本/标签）与两个视口的 rect',
        'triggers': '身份完全一致、窄视口越界且宽视口容纳；两侧截图与视口记录齐全',
        'exclusions': '身份不确定（无 id 或 role/名称/文本不一致）→ 无法比较，不报告；滚动容器内容',
        'tolerance': '2px：同几何量化误差',
        'evidence': '两视口 rect、身份匹配依据、环境（DPR/UA/touch）、截图',
        'levels': 'suspected：跨视口比较是启发式线索',
        'severity': 'medium：手机用户可能看不到或点不到关键内容',
        'rootCause': 'breakpoint-regression',
    },
    'template-signal': {
        'module': 'design', 'category': 'template', 'check': 'template-aesthetic',
        'scope': '页面出现多种可观测的模板化视觉信号（仅线索）',
        'requirements': 'DOM/CSS 分布：圆角卡片、重复同构分组、居中标题',
        'triggers': '至少 2 类信号同时达到阈值：卡片≥6、重复分组≥4、居中标题≥4；或标题前短标签≥4 且占可比较标题≥75%',
        'exclusions': '数据表格、电商列表、营销页大标题与渐变属于正常题材，不单凭单一信号或数量判错',
        'tolerance': '阈值来自本模块样例集；题材未知时仅作低可信线索',
        'evidence': '信号名称与数量、标题模式数量/阈值/示例/指导来源、对应截图、题材未知说明',
        'levels': 'suspected：无视觉语义模型时不能确认审美问题，必须人工复核',
        'severity': 'low：主要影响视觉识别度，不直接影响功能',
        'rootCause': 'design-signals',
    },
    'ai-style-signal': {
        'module': 'design', 'category': 'visual-pattern', 'check': 'ai-style-signals',
        'scope': '页面同时出现多种常见的生成式界面装饰信号（仅描述观感）',
        'requirements': 'DOM/CSS 分布：胶囊控件、渐变、重复阴影、全大写宽字距标签',
        'triggers': '至少 3 类装饰信号达到阈值：胶囊≥8、渐变≥3、阴影≥6、大写标签≥5；或局部强调标题≥3 且占至少4个可比较标题的≥60%',
        'exclusions': '品牌规范、营销页面或组件库可能合理使用这些样式；不依据单一信号报告',
        'tolerance': '题材未知时仅作为低可信人工复核线索',
        'evidence': '达到阈值的信号名称、数量和对应页面截图',
        'levels': 'suspected：不能判断页面是否由 AI 生成',
        'severity': 'low：只反映视觉同质化风险，不代表功能缺陷',
        'rootCause': 'ai-style-signals',
    },
    'typography-patterns': {
        'module': 'design', 'category': 'typography', 'check': 'typography-patterns',
        'scope': '标题层级视觉区分不足，或多个独立章节的排版组合高度重复（仅提示复核）',
        'requirements': '可见标题与文本块的角色、字号、字重、行高、字距、对齐、宽度与所属章节',
        'triggers': '相邻标题层级字号差≤1.5px 且字重/行高相同；或同一排版组合覆盖≥3 个独立章节、≥6 个文本块且占非列表文本≥50%',
        'exclusions': '统一字体、统一间距、居中标题、正常列表重复；采集不足或被截断时不判为正常',
        'tolerance': '字号 1.5px、行高 2px（亚像素取整级别）；阈值定义见 backend/typography_review.py',
        'evidence': '触发原因、参与元素的排版测量值、章节数/占比、元素选择器与截图位置',
        'levels': 'suspected：排版意图需要人工确认，不能据此判定页面无用或由 AI 生成',
        'severity': 'low：只反映层级辨识风险，不代表功能缺陷',
        'rootCause': 'typography-patterns',
    },
    'redundant-copy': {
        'module': 'design', 'category': 'copy', 'check': 'redundant-copy',
        'scope': '重复文本、同一区域冗余 CTA、仅参数不同的重复警告、默认展开且信息增量不足的说明堆叠（仅提示复核）',
        'requirements': '可见文本全文（按上限截断）、所属区域、展开状态、CTA 文案/无障碍名称/可确定目标与位置',
        'triggers': '完全重复（≥2 次且非纯导航/页脚）、保守近似重复（3-gram 相似度≥0.85）、同一区域≥3 个同文案或同目标 CTA 且跨度<400px、仅数字/编号不同的≥3 条说明、默认展开区≥4 段且存在同模板或近似重复',
        'exclusions': '必要错误反馈与状态提示、正常导航/页脚、商品列表、首屏与页尾各一次的 CTA、按需展开的技术详情；CTA 目标未知时明确未知，不猜测',
        'tolerance': '阈值集中定义在 backend/copy_review.py；近似重复仅作保守匹配',
        'evidence': '触发原因、实际文本（截断后）、关联元素选择器、区域/目标与截图位置',
        'levels': 'suspected：是否冗余取决于产品语境，必须人工确认',
        'severity': 'low：主要影响阅读效率，不直接等同功能缺陷',
        'rootCause': 'redundant-copy',
    },
    'text-clipping': {'module':'geometry','category':'text','check':'text-clipping','scope':'文本实际尺寸超过可见容器','requirements':'文本、滚动尺寸与计算样式','triggers':'文本节点横向或纵向溢出且未形成有效省略/可访问滚动','exclusions':'正常换行、有效省略和可滚动容器','tolerance':'2px','evidence':'scroll/client 尺寸、white-space、overflow','levels':'confirmed/suspected','severity':'按溢出量与影响','rootCause':'text-clipping'},
    'media-sizing': {'module':'geometry','category':'media','check':'media-sizing','scope':'图片或 SVG 超出容器/视口','requirements':'渲染边界、自然尺寸与父容器','triggers':'媒体边界超过非裁切父容器','exclusions':'有意裁切、出血与可滚动媒体','tolerance':'2px','evidence':'媒体/父容器边界与自然尺寸','levels':'confirmed/suspected','severity':'按溢出量','rootCause':'media-sizing'},
    'resource-failure': {'module':'geometry','category':'resource','check':'resource-failures','scope':'用户视口中可见图片加载失败','requirements':'失败请求必须绑定当前视口内具有展示面积的 IMG','triggers':'可见 IMG 的请求失败或最终未解码','exclusions':'统计像素、探针、脚本、样式、字体及未映射到可见 IMG 的请求','tolerance':'图片展示区域至少 8×8px','evidence':'可见图片 URL、元素位置、HTTP 状态/网络原因','levels':'confirmed','severity':'真实可见图片缺失默认高','rootCause':'resource-failure'},
    'scroll-container-clipping': {'module':'geometry','category':'scroll','check':'scroll-anomaly','scope':'关键叶子内容在对应方向溢出且不可滚动','requirements':'分别比较横向和纵向 scroll/client 尺寸及对应 overflow','triggers':'关键/交互/文本叶子节点在 hidden/clip 方向超出 2px','exclusions':'容器聚合文本、表格、轮播、auto/scroll、有效省略与 line-clamp','tolerance':'2px','evidence':'方向、对应尺寸与样式','levels':'suspected，预留视觉模型复核','severity':'按不可访问量','rootCause':'scroll-clipping'},
    'box-model-overflow': {'module':'geometry','category':'box-model','check':'box-model','scope':'表单控件或盒模型超出父容器','requirements':'元素/父容器边界、box-sizing、padding/border','triggers':'实际边界超过非滚动父容器','exclusions':'content-box 本身不构成问题','tolerance':'2px','evidence':'边界与盒模型值','levels':'confirmed/suspected','severity':'按溢出量','rootCause':'box-model'},
    'table-overflow': {'module':'geometry','category':'table','check':'table-overflow','scope':'表格超出容器且关键内容不可访问','requirements':'表格/父容器边界与滚动样式','triggers':'表格超过非滚动或裁切容器','exclusions':'明确的横向滚动容器','tolerance':'2px','evidence':'表格/容器宽度与 overflow','levels':'confirmed/suspected','severity':'按溢出量','rootCause':'table-overflow'},
    'reduced-motion': {'module':'geometry','category':'accessibility','check':'motion-focus','scope':'减少动画偏好下显著长动画仍持续','requirements':'实际运行动画目标、属性、时长和循环次数','triggers':'reduce 后 duration≥1000ms 或无限循环的显著运动仍存在','exclusions':'短反馈以及只有颜色/透明度变化的动画','tolerance':'1000ms','evidence':'目标、名称、属性、时长、循环次数','levels':'suspected，预留视觉模型复核','severity':'默认低','rootCause':'reduced-motion'},
}

_RELIABILITY_CONFIDENCE = {'confirmed': .9, 'suspected': .6}
_CHECK_ORDER = ('layout-overflow', 'element-out-of-bounds', 'occlusion', 'responsive-anomaly',
                'text-clipping', 'media-sizing', 'resource-failures', 'scroll-anomaly',
                'box-model', 'table-overflow', 'click-target', 'motion-focus',
                'template-aesthetic', 'ai-style-signals')


def _hash(*parts):
    return sha256('\0'.join(str(p) for p in parts).encode()).hexdigest()[:24]


def _fingerprint(url, rule_id, selector):
    return _hash(url, rule_id, RULE_VERSION[rule_id], selector)


def _name_of(node):
    if not node:
        return 'html'
    name = (node.get('ariaName') or '').strip() or (node.get('text') or '').strip().split('\n')[0][:24]
    if name:
        return name
    selector = node.get('selector', '')
    return selector.split(' > ')[-1] if selector else 'html'


def _effective_width(snapshot, fallback):
    # Both classic and overlay scrollbars are handled by measuring the content
    # viewport itself: clientWidth already excludes a classic scrollbar gutter.
    # innerWidth can grow to the document width on mobile and is diagnostic only.
    for value in (snapshot.get('clientWidth'), snapshot.get('width'), fallback):
        if isinstance(value, (int, float)) and value > 0:
            return value
    return 0


def _completeness(context):
    if not context:
        return 'complete'
    if not context.get('stable', True):
        return 'unstable'
    if context.get('truncated'):
        return 'truncated'
    if context.get('brokenImages') or context.get('failedResources'):
        return 'resources'
    return 'complete'


def severity_for(viewport_id, overflow_px=0, default='medium', critical_impact=False, category='geometry'):
    """Single severity gateway. Confidence is deliberately handled elsewhere."""
    if critical_impact:
        return 'high'
    if category in ('interaction', 'accessibility'):
        return 'low'
    threshold = 12 if viewport_id.startswith('mobile-') else 24
    if overflow_px >= threshold:
        return 'high'
    return default


def _finding(rule_id, scan_id, snapshot, viewport_id, node, title, summary, suggestion,
             severity, reliability, evidence_extra, root_cause):
    rule = RULES[rule_id]
    version = RULE_VERSION[rule_id]
    selector = node.get('selector', 'html') if node else 'html'
    width = _effective_width(snapshot, VIEWPORTS[viewport_id][0])
    label = VIEWPORTS[viewport_id][2]
    evidence = {
        'summary': summary,
        'trigger': f'{label}（{width}×{snapshot.get("height", VIEWPORTS[viewport_id][1])}）；滚动位置 {snapshot.get("scrollY", 0)}px。',
        'impact': summary,
        'confidence': _RELIABILITY_CONFIDENCE.get(reliability, .5),
        'reliability': reliability,
        'rect': node.get('rect') if node else None,
        'screenshot': screenshot_ref if (screenshot_ref := _current.get('screenshot')) else None,
        'scrollY': snapshot.get('scrollY', 0),
        'sampleScope': snapshot.get('sampleScope', {'kind':'root'}),
    }
    evidence.update(evidence_extra or {})
    measured = evidence.get('measured') or {}
    overflow_px = measured.get('overflow', measured.get('overshoot', measured.get('gap')))
    offset_px = measured.get('offset')
    vision_questions = {
        'content-clipped': '截图中被裁切的是重要内容，还是清楚表达的有意省略？',
        'text-clipping': '文本裁切是否真实可见并影响用户理解？',
        'scroll-container-clipping': '固定区域是否造成用户无法访问的重要内容？',
        'occlusion': '覆盖是否为合法控件结构，还是阻碍了阅读或操作？',
        'reduced-motion': '持续动画是否造成明显运动干扰？',
        'template-signal': '这些结构信号是否真的削弱页面层级与辨识度？',
        'ai-style-signal': '这些装饰组合是否构成与业务无关的同质化观感？',
        'typography-patterns': '这些排版重复或层级区分不足是否真的削弱了阅读层级？',
        'redundant-copy': '这些重复文案或说明堆叠是否真的降低了信息密度？',
    }
    review = ({'mode': 'visual-llm', 'status': 'not-configured',
               'question': vision_questions[rule_id]}
              if rule_id in vision_questions else
              {'mode': 'deterministic', 'status': 'not-required'})
    return {
        'id': 'f-' + _hash(_current.get('url'), rule_id, selector, viewport_id, snapshot.get('scrollY', 0)),
        'fingerprint': _fingerprint(_current.get('url'), rule_id, selector),
        'ruleId': rule_id,
        'rule_id': rule_id,
        'ruleVersion': version,
        'module': rule['module'],
        'category': rule['category'],
        'scanId': scan_id,
        'type': rule['check'] if rule_id != 'content-clipped' else 'layout-overflow',
        'title': title,
        'severity': severity,
        'confidence': evidence['confidence'],
        'reliability': reliability,
        'rootCause': root_cause,
        'selector': selector,
        'url': _current.get('url'),
        'viewport': {'id': viewport_id, 'width': width, 'height': snapshot.get('height', VIEWPORTS[viewport_id][1]), 'label': label},
        'evidence': evidence,
        'suggestion': suggestion,
        'impact': summary,
        'status': 'open',
        'measured_overflow_px': overflow_px,
        'measured_offset_px': offset_px,
        'screenshot': evidence.get('screenshot'),
        'source': 'playwright',
        'heuristic': reliability != 'confirmed',
        # Stable extension point: a future provider may replace only status/verdict,
        # while rule evidence and counting remain deterministic without an API key.
        'review': review,
    }


# Mutable per-evaluation context (set by evaluate()); keeps signatures compatible.
_current = {}


def _rule_page_overflow(snapshot, viewport_id, node_lookup, found_outliers):
    width = _effective_width(snapshot, VIEWPORTS[viewport_id][0])
    doc_width = int(snapshot.get('documentWidth', width))
    if doc_width <= width + 2:
        return None
    overshoot = doc_width - width
    height = snapshot.get('height', VIEWPORTS[viewport_id][1])
    affected = []
    for node in snapshot.get('nodes', []):
        if node.get('clipped'):
            continue
        if node.get('inViewport') is False:
            continue
        rect = node.get('rect') or {}
        if not (rect.get('bottom', 0) > 0 and rect.get('top', 0) < height
                and rect.get('right', 0) > 0 and rect.get('left', 0) < width):
            continue
        if rect.get('right', 0) > width + 2 or rect.get('left', 0) < -2:
            affected.append({
                'selector': node.get('selector'),
                'name': _name_of(node),
                'overshoot': max(0, int(rect.get('right', 0) - width))
                    if rect.get('right', 0) > width + 2 else int(rect.get('left', 0)),
            })
            found_outliers.add(node.get('selector'))
    affected = affected[:10]
    summary = f'页面宽 {doc_width}px，有效视口宽 {width}px，横向滚动 {overshoot}px。'
    if affected:
        summary += '可见受影响元素：' + '、'.join(a['name'] for a in affected[:5]) + ('等' if len(affected) > 5 else '') + '。'
    else:
        summary += '该滚动位置未发现可见越界元素，根因可能在当前视口之外（如更深层内容）。'
    label = VIEWPORTS[viewport_id][2]
    title = f'{label}：页面出现横向滚动，文档超出视口 {overshoot}px'
    return _finding('page-horizontal-overflow', _current['scanId'], snapshot, viewport_id, None, title,
                    summary,
                    '定位宽度超限的元素，检查固定宽度、min-width 与 flex/grid 子项的收缩规则；不要直接隐藏全局溢出。',
                    severity_for(viewport_id, overshoot, default='medium'), 'confirmed' if _current['complete'] else 'suspected',
                    {'measured': {'documentWidth': doc_width, 'viewportWidth': width, 'overshoot': overshoot,
                                  'clientWidth': snapshot.get('clientWidth'), 'innerWidth': snapshot.get('innerWidth'),
                                  'rootScrollWidth': snapshot.get('rootScrollWidth'),
                                  'bodyScrollWidth': snapshot.get('bodyScrollWidth'),
                                  'widthBasis': 'layout-client-width', 'tolerancePx': 2},
                     'affected': affected,
                     'exclusions': ['完全离屏元素本身不构成页面溢出证据；滚动容器内部内容不计入。']},
                    'document-overflow')


def _rule_element_bounds(snapshot, viewport_id, reported_outliers):
    width = _effective_width(snapshot, VIEWPORTS[viewport_id][0])
    height = snapshot.get('height', VIEWPORTS[viewport_id][1])
    page_overflow = int(snapshot.get('documentWidth', width)) > width + 2
    findings = []
    reported = set()
    for node in snapshot.get('nodes', []):
        if node.get('inViewport') is False:
            continue
        rect = node.get('rect') or {}
        if node.get('clipped'):
            continue
        if rect.get('bottom', 0) <= 0 or rect.get('top', 0) >= height or rect.get('right', 0) <= 0 or rect.get('left', 0) >= width:
            continue
        if not (rect.get('left', 0) < -2 or rect.get('right', 0) > width + 2):
            continue
        ancestors = node.get('ancestors') or []
        parent = next((finding for finding in findings if finding['selector'] in ancestors), None)
        if parent is not None:
            # Same root cause (ancestor width), merge as affected range instead of a duplicate.
            parent['evidence'].setdefault('affected', []).append({'selector': node.get('selector'), 'name': _name_of(node)})
            continue
        if page_overflow:
            # Page-level finding already explains the scroll; keep this element as affected scope.
            reported_outliers.add(node.get('selector'))
            continue
        side = '右' if rect.get('right', 0) > width + 2 else '左'
        overshoot = int(rect.get('right', 0) - width) if side == '右' else int(-rect.get('left', 0))
        name = _name_of(node)
        summary = f'{name} 在 {width}px 视口内{side}侧超出 {overshoot}px（left={rect.get("left", 0):.0f}px，right={rect.get("right", 0):.0f}px）。'
        findings.append(_finding('element-out-of-bounds', _current['scanId'], snapshot, viewport_id, node,
                                 f'{VIEWPORTS[viewport_id][2]}：{name}{side}侧超出视口 {overshoot}px',
                                 summary,
                                 '检查该元素的宽度、定位偏移与父容器约束；确认它是否本应被裁切或滚动。',
                                 severity_for(viewport_id, overshoot, default='medium'), 'suspected',
                                 {'measured': {'viewportWidth': width, 'left': rect.get('left'), 'right': rect.get('right'),
                                               'overshootSide': side, 'overshoot': overshoot},
                                  'exclusions': ['完全离屏元素；由页面横向滚动造成的越界已在内置页面溢出问题中合并。']},
                                 'offscreen-element'))
        reported.add(node.get('selector'))
    return findings


def _rule_content_clipped(snapshot, viewport_id):
    findings = []
    for node in snapshot.get('nodes', []):
        if node.get('clipped') or not node.get('inViewport') or not node.get('important'):
            continue
        if node.get('overflowX') not in ('hidden', 'clip'):
            continue
        if _intentional_ellipsis(node):
            continue
        if (node.get('scrollWidth') or 0) <= (node.get('clientWidth') or 0) + 2:
            continue
        gap = int(node.get('scrollWidth', 0)) - int(node.get('clientWidth', 0))
        name = _name_of(node)
        findings.append(_finding('content-clipped', _current['scanId'], snapshot, viewport_id, node,
                                 f'{VIEWPORTS[viewport_id][2]}：{name}内容被横向裁切 {gap}px',
                                 f'{name} 的 scrollWidth={node.get("scrollWidth")}px 大于 clientWidth={node.get("clientWidth")}px（overflow-x={node.get("overflowX")}）。',
                                 '确认是否为有意的滚动/裁切或省略号截断；按钮与表单控件被裁切时应调整宽度、换行或提供完整内容。',
                                 severity_for(viewport_id, gap, default='medium'), 'suspected',
                                 {'measured': {'scrollWidth': node.get('scrollWidth'), 'clientWidth': node.get('clientWidth'),
                                               'gap': gap, 'overflowX': node.get('overflowX')},
                                  'exclusions': ['合法滚动容器内容与省略号截断不构成缺陷；缺少交互意图证据。']},
                                 'content-clipped'))
    return findings


def _rule_occlusion(snapshot, viewport_id):
    findings = []
    for node in snapshot.get('nodes', []):
        if not node.get('coveredBy') or node.get('inViewport') is False:
            continue
        points = node.get('occlusionPoints') or []
        hits = [p['hit'] for p in points if p.get('hit')]
        rects = [p.get('rect') for p in points if p.get('rect')]
        cover_rect = rects[0] if rects else None
        name = _name_of(node)
        cover = node.get('coveredBy')
        findings.append(_finding('occlusion', _current['scanId'], snapshot, viewport_id, node,
                                 f'{VIEWPORTS[viewport_id][2]}：{name} 疑似被 {cover} 遮挡',
                                 f'{name} 的 {len(points)} 个可见采样点全部命中覆盖元素 {cover}；采样坐标 {"; ".join(str((p["x"], p["y"])) for p in points[:3])} 等。',
                                 '先确认这是否是页面有意安排的覆盖（弹窗、菜单、遮罩）；如为误遮挡，检查层级与间距。',
                                 'medium', 'suspected',
                                 {'observed': {'cover': cover, 'coverRect': cover_rect, 'hitPoints': points,
                                               'verification':node.get('occlusionVerification'),
                                               'visibleAreaRatio': node.get('visibleAreaRatio')},
                                  'exclusions': ['元素自身、后代与祖先不算遮挡；完全离屏部分未参与采样（未夹到视口边缘）。',
                                                 '静态采样无法识别被脚本关闭的正常弹层状态。']},
                                 'overlay'))
    return findings


# These are CodePilot heuristics inspired by the local frontend-design guidance,
# not thresholds supplied or validated by that document.
DESIGN_PATTERN_THRESHOLDS = {
    'eyebrowHeadings': {'minimum': 4, 'share': .75},
    'accentedHeadings': {'minimum': 3, 'share': .6},
}


def _heading_pattern(metrics, key):
    count = int(metrics.get(key, 0))
    total = int(metrics.get('headings', 0))
    threshold = DESIGN_PATTERN_THRESHOLDS[key]
    return (total >= 4 and threshold['minimum'] <= count <= total
            and count / total >= threshold['share'])


def _design_pattern_evidence(metrics):
    return {
        'measured': {key: int(metrics.get(key, 0))
                     for key in ('headings', 'eyebrowHeadings', 'accentedHeadings')},
        'patternThresholds': DESIGN_PATTERN_THRESHOLDS,
        'patternExamples': (metrics.get('patternExamples') or [])[:6],
        'ruleSources': [{
            'source': 'skills/fontend-designe skills.md',
            'section': 'Design principles / default typographic treatments',
            'kind': 'design-guidance',
            'derivation': 'Independently implemented counts; thresholds are CodePilot heuristics.',
        }],
    }


def _rule_template(snapshot, viewport_id):
    metrics = snapshot.get('aesthetic') or {}
    thresholds = (
        ('cards', 6, '相似圆角卡片容器'),
        ('repeatedGroups', 4, '重复同构内容分组'),
        ('centeredHeadings', 4, '居中标题'),
    )
    signals = []
    for key, threshold, label in thresholds:
        value = int(metrics.get(key, 0))
        if value >= threshold:
            signals.append(f'{label}（{value}）')
    if _heading_pattern(metrics, 'eyebrowHeadings'):
        signals.append(f'重复标题前短标签（{metrics["eyebrowHeadings"]}/{metrics["headings"]}）')
    if len(signals) < 2:
        return []
    summary = '；'.join(signals) + '。这些信号不证明页面由 AI 生成，也不能替代人工按题材判断。'
    return [_finding('template-signal', _current['scanId'], snapshot, viewport_id, {'selector': 'html'},
                     f'{VIEWPORTS[viewport_id][2]}：页面出现 {len(signals)} 类模板化视觉信号（线索）',
                     summary,
                     '结合产品题材与真实用户任务复核：打破无信息作用的等权卡片和重复分组，用尺寸、位置与留白建立任务层级。',
                     'low', 'suspected',
                     {**_design_pattern_evidence(metrics), 'signals': signals,
                      'exclusions': ['数据表格、电商列表、营销页大标题与渐变属于正常题材；单类信号不构成缺陷。',
                                     '当前实现只统计 DOM/CSS 分布，没有截图语义分析能力。']},
                     'design-signals')]


def _rule_ai_style(snapshot, viewport_id):
    metrics = snapshot.get('aesthetic') or {}
    thresholds = (
        ('pills', 8, '大量胶囊形控件'),
        ('gradients', 3, '多处渐变装饰'),
        ('shadows', 6, '重复柔化阴影'),
        ('uppercaseLabels', 5, '全大写宽字距标签'),
    )
    signals = [f'{label}（{int(metrics.get(key, 0))}）'
               for key, threshold, label in thresholds
               if int(metrics.get(key, 0)) >= threshold]
    if _heading_pattern(metrics, 'accentedHeadings'):
        signals.append(f'重复局部强调标题（{metrics["accentedHeadings"]}/{metrics["headings"]}）')
    if len(signals) < 3:
        return []
    summary = '；'.join(signals) + '。这是可观测的界面风格信号，不是 AI 生成来源鉴定。'
    return [_finding('ai-style-signal', _current['scanId'], snapshot, viewport_id, {'selector': 'html'},
                     f'{VIEWPORTS[viewport_id][2]}：出现 {len(signals)} 类高频生成式界面装饰信号（线索）',
                     summary,
                     '逐项确认装饰是否服务于信息层级；优先减少重复胶囊、渐变和阴影，并保留与品牌或任务直接相关的视觉特征。',
                     'low', 'suspected',
                     {**_design_pattern_evidence(metrics), 'signals': signals,
                      'exclusions': ['品牌规范、营销页面和组件库可能合理使用这些样式。',
                                     '当前规则不推断作者、工具或生成来源。']},
                     'ai-style-signals')]


def _overflow(node):
    return max(0, int(max((node.get('scrollWidth') or 0) - (node.get('clientWidth') or 0),
                          (node.get('scrollHeight') or 0) - (node.get('clientHeight') or 0))))


def _intentional_ellipsis(node):
    """Recognise CSS and authored ellipsis before treating hidden text as loss."""
    text=(node.get('text') or '').strip()
    authored=text.endswith(('…', '...', '．．．'))
    css_single=(node.get('textOverflow') == 'ellipsis'
                and node.get('whiteSpace') == 'nowrap'
                and node.get('overflowX') in ('hidden', 'clip'))
    clamp=str(node.get('lineClamp') or 'none').strip().lower()
    css_multiline=(clamp not in ('', 'none', 'unset', 'initial', '0')
                   and node.get('overflowY') in ('hidden', 'clip'))
    return authored or css_single or css_multiline


def _rule_text(snapshot, viewport_id):
    findings = []
    for node in snapshot.get('nodes', []):
        if not node.get('hasText') or not node.get('inViewport'):
            continue
        horizontal = (node.get('scrollWidth') or 0) - (node.get('clientWidth') or 0)
        vertical = (node.get('scrollHeight') or 0) - (node.get('clientHeight') or 0)
        if _intentional_ellipsis(node) or max(horizontal, vertical) <= 2:
            continue
        clipped = (horizontal > 2 and node.get('overflowX') in ('hidden', 'clip')) or (vertical > 2 and node.get('overflowY') in ('hidden', 'clip'))
        long_token = node.get('longestTokenLength', 0) >= 32 and horizontal > 2
        if not (clipped or long_token):
            continue
        gap = int(max(horizontal, vertical))
        name = _name_of(node)
        findings.append(_finding('text-clipping', _current['scanId'], snapshot, viewport_id, node,
            f'{VIEWPORTS[viewport_id][2]}：{name}文本超出可见区域 {gap}px',
            f'{name} 的内容尺寸为 {node.get("scrollWidth")}×{node.get("scrollHeight")}px，可见区域为 {node.get("clientWidth")}×{node.get("clientHeight")}px；white-space={node.get("whiteSpace")}，overflow={node.get("overflowX")}/{node.get("overflowY")}。',
            '允许正常换行；若内容必须完整显示，移除固定高度/宽度或增加单词断行。需要省略时同时设置单行、裁切和 text-overflow。',
            severity_for(viewport_id, gap, default='medium'), 'confirmed' if clipped else 'suspected',
            {'measured':{'overflowX':max(0,int(horizontal)),'overflowY':max(0,int(vertical)),
                         'scrollWidth':node.get('scrollWidth'),'clientWidth':node.get('clientWidth'),
                         'whiteSpace':node.get('whiteSpace'),'textOverflow':node.get('textOverflow')},
             'exclusions':['正常换行、有效省略号和可滚动内容不报告。']}, 'text-clipping'))
    return findings


def _rule_media(snapshot, viewport_id):
    findings=[]
    width=_effective_width(snapshot, VIEWPORTS[viewport_id][0])
    for node in snapshot.get('nodes', []):
        media=node.get('media'); rect=node.get('rect') or {}; parent=node.get('parentRect') or {}
        if not media or not node.get('inViewport') or node.get('clipped') or node.get('parentOverflowX') in ('auto','scroll','hidden','clip'):
            continue
        excess=max(0, rect.get('right',0)-min(width,parent.get('right',width)), parent.get('left',0)-rect.get('left',0))
        if excess <= 2: continue
        name=_name_of(node)
        findings.append(_finding('media-sizing',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：{name}超出容器 {int(excess)}px',
            f'{media.get("kind","媒体").upper()} 渲染宽 {rect.get("width",0):.0f}px，超出父容器或视口 {int(excess)}px。',
            '为媒体设置 max-width:100% 和自适应高度；如为有意出血，请放入明确裁切容器。',
            severity_for(viewport_id,int(excess),default='medium'),'suspected',
            {'measured':{'overflow':int(excess),'rect':rect,'parentRect':parent,'naturalWidth':media.get('naturalWidth'),'naturalHeight':media.get('naturalHeight'),'src':media.get('src')},
             'exclusions':['明确裁切、出血和横向滚动容器已排除。']},'media-sizing'))
    shift=snapshot.get('layoutShift') or {}
    if snapshot.get('images',0) and float(shift.get('score',0)) >= .1:
        score=float(shift.get('score',0))
        findings.append(_finding('media-sizing',_current['scanId'],snapshot,viewport_id,{'selector':'html'},
            f'{VIEWPORTS[viewport_id][2]}：图片加载期间累计布局偏移 {score:.3f}',
            f'页面包含图片，稳定等待期间观察到累计布局偏移 {score:.3f}；相关来源：'+('、'.join(shift.get('sources',[])[:5]) or '浏览器未提供来源')+'。',
            '为图片和 SVG 预留 width/height 或 aspect-ratio；再结合性能面板确认实际偏移来源。',
            'medium','suspected',{'measured':{'layoutShiftScore':score,'sources':shift.get('sources',[])[:10]}},'media-layout-shift'))
    return findings


def _rule_resources(snapshot, viewport_id):
    findings=[]; nodes=snapshot.get('nodes',[])
    failures=snapshot.get('resourceFailures') or []
    seen=set()
    for failure in failures:
        key=(failure.get('url'),failure.get('status'),failure.get('failure'))
        if key in seen: continue
        seen.add(key)
        url=failure.get('url',''); kind=failure.get('type','resource')
        if kind != 'image':
            continue
        # Proxy transport failures describe the scan environment, not the site.
        # Keep them in resourceFailures for coverage/warnings, including the
        # failed_urls set below so DOM fallback cannot recreate the same finding.
        if any(code in (failure.get('failure') or '') for code in
               ('ERR_TUNNEL_CONNECTION_FAILED', 'ERR_PROXY_CONNECTION_FAILED',
                'ERR_NO_SUPPORTED_PROXIES', 'ERR_PROXY_AUTH_REQUESTED')):
            continue
        node=next((n for n in nodes if (n.get('media') or {}).get('src')==url), None)
        # 第三方统计像素、预加载探针和未进入 DOM 的请求失败不能证明页面图片缺失。
        # 图片问题必须绑定到当前视口内具有实际展示面积的 IMG 元素。
        media=(node or {}).get('media') or {}
        if media.get('complete') and (media.get('naturalWidth') or 0)>0:
            continue  # A failed attempt is superseded by the final decoded image.
        rect=(node or {}).get('rect') or {}
        image_missing=(kind=='image' and bool(node and node.get('media'))
                       and node.get('inViewport')
                       and rect.get('width',0) >= 8 and rect.get('height',0) >= 8)
        if not image_missing:
            continue
        reason=f'HTTP {failure.get("status")}' if failure.get('status') else (failure.get('failure') or '网络请求失败')
        findings.append(_finding('resource-failure',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：{kind} 资源加载失败（{reason}）',
            f'{url} 加载失败：{reason}。' + (' 页面中的真实图片元素未完成显示。' if image_missing else ''),
            '检查资源 URL、部署路径、访问权限与响应状态；网络失败和 HTTP 错误应分别处理。',
            severity_for(viewport_id,0,default='medium',critical_impact=True),'confirmed',
            {'resource':{'url':url,'type':kind,'status':failure.get('status'),'reason':failure.get('failure')},
             'exclusions':['资源失败不等同于后端代码缺陷。']},'resource-failure'))
    failed_urls={item.get('url') for item in failures}
    for node in nodes:
        media=node.get('media') or {}
        rect=node.get('rect') or {}
        if (media.get('kind')!='img' or media.get('complete') and media.get('naturalWidth',0)>0
                or media.get('src') in failed_urls or not node.get('inViewport')
                or rect.get('width',0) < 8 or rect.get('height',0) < 8):
            continue
        url=media.get('src') or '(未提供图片地址)'
        findings.append(_finding('resource-failure',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：{_name_of(node)}图片未完成解码',
            f'图片元素已进入页面，但 complete={media.get("complete")}、naturalWidth={media.get("naturalWidth")}，最终未显示真实图片内容。',
            '检查图片地址、格式、响应 Content-Type、跨域限制和加载时序。',
            severity_for(viewport_id,0,default='medium',critical_impact=True),'confirmed',
            {'resource':{'url':url,'type':'image','status':None,'reason':'图片未完成加载或解码'}},'resource-failure'))
    return findings[:20]


def _rule_scroll(snapshot, viewport_id):
    findings=[]
    for node in snapshot.get('nodes',[]):
        if (node.get('isTable') or not node.get('inViewport')
                or not (node.get('important') or node.get('isInteractive') or node.get('hasText'))):
            continue
        horizontal=max(0,int((node.get('scrollWidth') or 0)-(node.get('clientWidth') or 0)))
        vertical=max(0,int((node.get('scrollHeight') or 0)-(node.get('clientHeight') or 0)))
        blocked=[]
        if node.get('overflowX') in ('hidden','clip') and horizontal>2:
            blocked.append(('横向',horizontal,node.get('overflowX')))
        if node.get('overflowY') in ('hidden','clip') and vertical>2:
            blocked.append(('纵向',vertical,node.get('overflowY')))
        if not blocked or _intentional_ellipsis(node): continue
        direction,gap,overflow= max(blocked,key=lambda item:item[1])
        findings.append(_finding('scroll-container-clipping',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：{_name_of(node)}有 {gap}px {direction}内容疑似不可访问',
            f'{direction} scroll/client 尺寸差 {gap}px，且对应 overflow={overflow}；该结果需要结合截图确认是否为有意省略或轮播。',
            '若内容需要访问，改用 auto/scroll 并验证键盘与触控滚动；若是有意裁切，请缩小内容或提供替代入口。',
            severity_for(viewport_id,gap,default='medium'),'suspected',
            {'measured':{'direction':direction,'overflow':gap,'horizontalOverflow':horizontal,'verticalOverflow':vertical,
                         'scrollWidth':node.get('scrollWidth'),'clientWidth':node.get('clientWidth'),
                         'scrollHeight':node.get('scrollHeight'),'clientHeight':node.get('clientHeight')}},'scroll-clipping'))
    return findings


def _rule_box(snapshot, viewport_id):
    findings=[]
    for node in snapshot.get('nodes',[]):
        if node.get('tag') not in ('input','textarea','select') or not node.get('inViewport') or node.get('parentOverflowX') in ('auto','scroll','hidden','clip'):
            continue
        rect=node.get('rect') or {}; parent=node.get('parentRect') or {}
        gap=max(0,rect.get('right',0)-parent.get('right',rect.get('right',0)),parent.get('left',rect.get('left',0))-rect.get('left',0))
        if gap<=2: continue
        findings.append(_finding('box-model-overflow',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：{_name_of(node)}表单控件超出父容器 {int(gap)}px',
            f'实际边界超过父容器 {int(gap)}px；box-sizing={node.get("boxSizing")}，横向 padding={node.get("paddingX")}px，border={node.get("borderX")}px。',
            '检查 width:100% 与 padding/border 的组合；按实际结果选择 border-box 或调整可用宽度。',
            severity_for(viewport_id,int(gap),default='medium'),'confirmed',
            {'measured':{'overflow':int(gap),'boxSizing':node.get('boxSizing'),'paddingX':node.get('paddingX'),'borderX':node.get('borderX'),'rect':rect,'parentRect':parent}},'box-model'))
    return findings


def _rule_table(snapshot, viewport_id):
    findings=[]
    for node in snapshot.get('nodes',[]):
        if not node.get('isTable') or not node.get('inViewport'): continue
        parent=node.get('parentRect') or {}; rect=node.get('rect') or {}
        gap=max(0,rect.get('right',0)-parent.get('right',rect.get('right',0)))
        if gap<=2 or node.get('parentOverflowX') in ('auto','scroll'): continue
        clipped=node.get('parentOverflowX') in ('hidden','clip')
        findings.append(_finding('table-overflow',_current['scanId'],snapshot,viewport_id,node,
            f'{VIEWPORTS[viewport_id][2]}：表格超出容器 {int(gap)}px' + ('且被裁切' if clipped else ''),
            f'表格渲染宽 {rect.get("width",0):.0f}px，超过父容器 {int(gap)}px；父容器 overflow-x={node.get("parentOverflowX")}。',
            '为窄屏提供明确的横向滚动容器，或调整列宽、换行与优先列显示；确保键盘和触控可访问。',
            severity_for(viewport_id,int(gap),default='medium',critical_impact=clipped and gap>=12),'confirmed' if clipped else 'suspected',
            {'measured':{'overflow':int(gap),'tableRect':rect,'containerRect':parent,'containerOverflowX':node.get('parentOverflowX')}},'table-overflow'))
    return findings


def _rule_accessibility(snapshot, viewport_id):
    observation=snapshot.get('accessibility') or {}; findings=[]
    # 焦点可见性不能仅凭 outline/box-shadow 的瞬时样式可靠判断，暂不出具问题。
    # 保留运行时的 prefers-reduced-motion 对比，它有明确的前后测量证据。
    before=observation.get('animationsBefore',0)
    details=observation.get('afterDetails') or []
    motion_properties={'transform','translate','rotate','scale','left','right','top','bottom','offsetPath','offsetDistance'}
    significant=[item for item in details
                 if any(prop in motion_properties for prop in item.get('properties',[]))]
    after=len(significant)
    if before and after:
        findings.append(_finding('reduced-motion',_current['scanId'],snapshot,viewport_id,{'selector':'html'},
            f'{VIEWPORTS[viewport_id][2]}：减少动画偏好下仍有 {after} 个长动画运行',
            f'正常偏好下观察到 {before} 个运行中长动画，切换 prefers-reduced-motion: reduce 后仍有 {after} 个。',
            '在 reduce 媒体查询中停止非必要运动，或改为短时淡入等低运动反馈。',
            severity_for(viewport_id,0,default='low',category='accessibility'),'suspected',
            {'measured':{'animationsBefore':before,'animationsReduced':after,
                         'minimumDurationMs':observation.get('minimumDurationMs',1000),
                         'animations':significant[:20]}},'reduced-motion'))
    return findings


def evaluate(snapshot, viewport_id, checks, screenshot, scan_id, context=None):
    """Evaluate enabled rules for one snapshot.

    Returns (findings, statuses) where statuses maps every enabled rule id to
    'confirmed' | 'suspected' | 'not-triggered' | 'unknown'. 'unknown' is used
    when sampling completeness is insufficient — it must never be reported as
    "page is fine".
    """
    global _current
    _current = {'url': snapshot.get('url', ''), 'scanId': scan_id, 'screenshot': screenshot,
                'complete': _completeness(context) == 'complete'}
    width = _effective_width(snapshot, VIEWPORTS[viewport_id][0])
    node_lookup = {}
    findings, statuses = [], {}
    # 新八项是产品层面的能力入口。旧四项保留为兼容 API，并在这里并入
    # 最接近的新入口，避免用户重复选择、检测能力却意外消失。
    effective_checks = set(checks)
    if 'scroll-anomaly' in effective_checks:
        effective_checks.update(('layout-overflow', 'element-out-of-bounds'))
    if 'click-target' in effective_checks:
        effective_checks.add('occlusion')
    enabled = []
    for rule_id, rule in RULES.items():
        if rule['check'] in effective_checks:
            enabled.append(rule_id)

    outliers = set()
    if 'page-horizontal-overflow' in enabled:
        page_hit = _rule_page_overflow(snapshot, viewport_id, node_lookup, outliers)
        if page_hit:
            findings.append(page_hit)
    if 'element-out-of-bounds' in enabled:
        findings.extend(_rule_element_bounds(snapshot, viewport_id, outliers))
    if 'content-clipped' in enabled:
        findings.extend(_rule_content_clipped(snapshot, viewport_id))
    if 'occlusion' in enabled:
        findings.extend(_rule_occlusion(snapshot, viewport_id))
    if 'text-clipping' in enabled:
        findings.extend(_rule_text(snapshot, viewport_id))
    if 'media-sizing' in enabled:
        findings.extend(_rule_media(snapshot, viewport_id))
    if 'resource-failure' in enabled:
        findings.extend(_rule_resources(snapshot, viewport_id))
    if 'scroll-container-clipping' in enabled:
        findings.extend(_rule_scroll(snapshot, viewport_id))
    if 'box-model-overflow' in enabled:
        findings.extend(_rule_box(snapshot, viewport_id))
    if 'table-overflow' in enabled:
        findings.extend(_rule_table(snapshot, viewport_id))
    if 'reduced-motion' in enabled:
        findings.extend(_rule_accessibility(snapshot, viewport_id))
    if 'template-signal' in enabled:
        findings.extend(_rule_template(snapshot, viewport_id))
    if 'ai-style-signal' in enabled:
        findings.extend(_rule_ai_style(snapshot, viewport_id))

    # Attach page-overflow affected elements discovered by the bounds pass.
    for finding in findings:
        if finding['ruleId'] == 'page-horizontal-overflow' and outliers:
            affected = [{'selector': selector, 'name': _name_from_selector(selector)}
                        for selector in sorted(outliers)]
            merged = finding['evidence'].setdefault('affected', [])
            seen = {a['selector'] for a in merged}
            for item in affected:
                if item['selector'] not in seen:
                    merged.append(item)

    completeness = _completeness(context)
    if context and context.get('stable') is False:
        for finding in findings:
            if finding['reliability'] == 'confirmed' and finding['ruleId'] != 'resource-failure':
                finding.update(reliability='suspected', heuristic=True, confidence=.6)
                finding['evidence'].update(reliability='suspected', confidence=.6,
                                          evidenceGap='layout-not-stable-at-sampling')
    # Explicit shared-cause evidence for the presentation manager. No evidence
    # means no cross-rule merge. Styles alone or similar rule names never suffice.
    nodes_by_selector = {node.get('selector'): node for node in snapshot.get('nodes', [])}
    for finding in findings:
        if finding['ruleId'] not in {'content-clipped', 'text-clipping', 'scroll-container-clipping'}:
            continue
        node = nodes_by_selector.get(finding['selector'])
        if not node:
            continue
        axes = [axis for axis, scroll_size, client_size in (
            ('X', 'scrollWidth', 'clientWidth'), ('Y', 'scrollHeight', 'clientHeight'))
            if node.get('overflow' + axis) in ('hidden', 'clip')
            and node.get(scroll_size, 0) - node.get(client_size, 0) > 2]
        if finding['ruleId'] == 'content-clipped':
            axes = [axis for axis in axes if axis == 'X']
        rect = node.get('contentRect') or node.get('rect') or {}
        if axes and rect and all(node.get(k) is not None for k in ('clientWidth', 'scrollWidth', 'clientHeight', 'scrollHeight')):
            finding['causeEvidence'] = {
                'constraintElement': finding['selector'], 'axes': axes,
                'overflowStyles': {axis:node.get('overflow' + axis) for axis in axes},
                'dimensions': {k:node[k] for k in ('clientWidth', 'scrollWidth', 'clientHeight', 'scrollHeight')},
                'region': {k:rect.get(k) for k in ('x', 'y', 'width', 'height', 'left', 'right')},
                'repairAction': 'restore-content-access-at-own-clipping-constraint',
            }
    for rule_id in enabled:
        hits = [f for f in findings if f['ruleId'] == rule_id]
        if hits:
            statuses[rule_id] = 'confirmed' if any(f['reliability'] == 'confirmed' for f in hits) else 'suspected'
        else:
            statuses[rule_id] = 'not-triggered' if completeness == 'complete' else 'unknown'
    return findings, statuses


def _name_from_selector(selector):
    return selector.split(' > ')[-1] if selector else 'html'


def make_design_finding(rule_id, scan_id, snapshot, viewport_id, selector, title, summary,
                        suggestion, evidence, screenshot=None, rect=None):
    """Build one low-severity design finding outside ``evaluate()``.

    The dedicated design analyzers (typography / copy) run once per viewport on
    aggregated samples, so they cannot reuse ``_current`` from a single snapshot.
    This helper reuses the same metadata, evidence shape, fingerprint and review
    placeholder as the in-snapshot design rules.
    """
    global _current
    _current = {'url': snapshot.get('url', ''), 'scanId': scan_id, 'screenshot': screenshot,
                'complete': True}
    node = {'selector': selector or 'html'}
    if rect:
        node['rect'] = rect
    try:
        return _finding(rule_id, scan_id, snapshot, viewport_id, node, title, summary,
                        suggestion, 'low', 'suspected', evidence, RULES[rule_id]['rootCause'])
    finally:
        _current = {}


def analyze(snapshot, viewport_id, checks, screenshot, scan_id, context=None):
    # Backward-compatible entry used by older callers and unit tests.
    findings, _ = evaluate(snapshot, viewport_id, checks, screenshot, scan_id, context)
    return findings


def responsive_findings(snapshots, checks, scan_id):
    # 响应式异常不再作为独立复选框；选择“页面边界与滚动”且存在多个
    # 视口时自动执行跨视口比较。旧客户端仍可传 responsive-anomaly。
    if not ({'responsive-anomaly', 'scroll-anomaly'} & set(checks)) or len(snapshots) < 2:
        return []
    ordered = sorted(snapshots, key=lambda item: item['snapshot'].get('width', 0))
    small, large = ordered[0], ordered[-1]
    a, b = small['snapshot'], large['snapshot']
    baseline = {node['selector']: node for node in b.get('nodes', [])}
    findings = []
    for node in a.get('nodes', []):
        old = baseline.get(node['selector'])
        if not old or not node.get('important') or not node.get('inViewport') or node.get('clipped'):
            continue
        # Identity: same id AND role AND (accessible name or text) must agree.
        if not node.get('stableId') or node.get('stableId') != old.get('stableId'):
            continue
        if node.get('tag') != old.get('tag') or node.get('role') != old.get('role'):
            continue
        if (node.get('ariaName') or '') != (old.get('ariaName') or '') or (node.get('text') or '') != (old.get('text') or ''):
            continue
        rect, prev = node.get('rect', {}), old.get('rect', {})
        width_small = _effective_width(a, 0)
        width_large = _effective_width(b, 0)
        if not width_small or not width_large:
            continue
        broken = rect.get('right', 0) > width_small + 2 or rect.get('left', 0) < -2
        was_fitting = prev.get('left', 0) >= -2 and prev.get('right', 0) <= width_large + 2
        if not (broken and was_fitting):
            continue
        overshoot = int(rect['right'] - width_small) if rect.get('right', 0) > width_small + 2 else int(-rect.get('left', 0))
        name = _name_of(node)
        findings.append({
            'id': 'f-' + _hash(a.get('url'), 'responsive-regression', node.get('selector'), small.get('viewport'), a.get('scrollY', 0)),
            'fingerprint': _fingerprint(a.get('url'), 'responsive-regression', node.get('selector')),
            'ruleId': 'responsive-regression', 'ruleVersion': RULE_VERSION['responsive-regression'],
            'module': 'geometry', 'category': 'responsive', 'scanId': scan_id,
            'type': 'responsive-anomaly',
            'title': f'{VIEWPORTS[small["viewport"]][2]}：{name} 在窄屏新增横向越界 {overshoot}px',
            'severity': 'medium', 'reliability': 'suspected', 'rootCause': 'breakpoint-regression',
            'url': a.get('url'), 'selector': node.get('selector'),
            'viewport': {'id': small['viewport'], 'width': width_small, 'height': a.get('height'), 'label': VIEWPORTS[small['viewport']][2]},
            'evidence': {'summary': f'同一元素（id={node.get("stableId")}，tag、role 与名称一致）在 {width_large}px 视口内可容纳，在 {width_small}px 下横向越界 {overshoot}px。',
                         'trigger': '跨视口几何比较；触发条件与排除条件见 responsive-regression 规则。',
                         'impact': '手机用户可能无法完整看到或操作该元素。',
                         'confidence': .6, 'reliability': 'suspected',
                         'rect': rect, 'screenshot': small.get('screenshot'), 'scrollY': a.get('scrollY', 0),
                         'identity': {'stableId': node.get('stableId'), 'tag': node.get('tag'), 'role': node.get('role'),
                                      'ariaName': node.get('ariaName'), 'text': node.get('text')},
                         'measured': {'narrowViewport': width_small, 'wideViewport': width_large, 'overshoot': overshoot},
                         'exclusions': ['无稳定 id 或身份字段不一致的元素标记为无法比较，不做报告。']},
            'suggestion': '检查该断点的宽度、最小宽度与定位规则；人工确认是否为预期行为。',
            'source': 'playwright', 'heuristic': True,
        })
    return findings
