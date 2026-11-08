/* CodePilot Frontend Inspector — Mock 数据（演示数据） */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var config = CodePilot.config;
  if (!config.DEMO_MODE) return;

  /* 视口查找表 */
  var VIEWPORT_MAP = {};
  config.VIEWPORTS.forEach(function (vp) {
    VIEWPORT_MAP[vp.id] = vp;
  });

  function viewportOf(id) {
    var vp = VIEWPORT_MAP[id] || VIEWPORT_MAP['desktop-1440'];
    return { id: vp.id, label: vp.label, size: vp.size };
  }

  /* ------------------------------------------------------------------ 历史扫描（含空/失败/部分完成样例） */
  var demoScans = [
    {
      id: 'scan-demo-product',
      name: '商品详情页 · 演示',
      url: 'https://demo-shop.example.com/product/42',
      status: 'completed',
      findingsCount: 8,
      fixVerifiedCount: 2,
      viewports: ['desktop-1440', 'desktop-1024', 'mobile-390', 'mobile-375'],
      checks: ['layout-overflow', 'element-out-of-bounds', 'occlusion', 'responsive-anomaly'],
      createdAt: '2026-10-20T14:32:00+08:00',
      demo: true
    },
    {
      id: 'scan-demo-docs',
      name: '文档中心 · 演示',
      url: 'https://demo-docs.example.com/guide',
      status: 'partial',
      findingsCount: 3,
      fixVerifiedCount: 0,
      viewports: ['desktop-1440', 'mobile-390'],
      checks: ['layout-overflow', 'element-out-of-bounds', 'occlusion'],
      partialReason: '手机视口「响应式异常」检查超时，该视口检查未完成；结果仅覆盖已完成范围。',
      createdAt: '2026-10-19T09:18:00+08:00',
      demo: true
    },
    {
      id: 'scan-demo-legacy',
      name: '旧版首页 · 演示',
      url: 'https://demo-legacy.example.com',
      status: 'failed',
      findingsCount: 0,
      fixVerifiedCount: 0,
      viewports: ['desktop-1440'],
      checks: ['layout-overflow'],
      failureReason: '目标不可访问：连接超时（演示）。请确认地址可访问后重试。',
      createdAt: '2026-10-18T16:05:00+08:00',
      demo: true
    },
    {
      id: 'scan-demo-landing',
      name: '落地页 · 演示',
      url: 'https://demo-landing.example.com',
      status: 'completed',
      findingsCount: 0,
      fixVerifiedCount: 0,
      viewports: ['desktop-1440', 'mobile-390'],
      checks: ['layout-overflow', 'element-out-of-bounds', 'occlusion', 'responsive-anomaly'],
      noIssueNote: '本次已运行的规则未发现布局问题；这不代表页面绝对没有缺陷。',
      createdAt: '2026-10-17T10:40:00+08:00',
      demo: true
    }
  ];

  /* ------------------------------------------------------------------ 问题（Finding）模板
     字段对齐策划案 6.2：id / title / type / severity / status / url / viewport /
     selector / description / evidence / suggestion / confidence / sourceMode / createdAt */
  function makeFinding(opts) {
    return {
      id: opts.id,
      scanId: opts.scanId,
      title: opts.title,
      type: opts.type,
      severity: opts.severity,
      status: opts.status || 'open',
      url: opts.url,
      viewport: opts.viewportId ? viewportOf(opts.viewportId) : null,
      selector: opts.selector,
      description: opts.description,
      evidence: {
        summary: opts.evidence.summary,
        trigger: opts.evidence.trigger,
        impact: opts.evidence.impact,
        confidence: opts.evidence.confidence
      },
      suggestion: opts.suggestion,
      sourceMode: 'demo',
      createdAt: opts.createdAt || '2026-10-20T14:32:00+08:00'
    };
  }

  var productFindings = [
    makeFinding({
      id: 'f-product-1',
      scanId: 'scan-demo-product',
      title: '移动端主图宽度溢出容器',
      type: 'layout-overflow',
      severity: 'high',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'mobile-390',
      selector: '.product-gallery img',
      description:
        '主图按 2x 分辨率加载（实际宽度 780px），容器宽度仅 390px，导致页面出现水平滚动条并裁切右侧内容。',
      evidence: {
        summary: 'img 计算宽度 780px > 父容器 390px；document.scrollWidth 比视口宽 390px。',
        trigger: '加载 2x 主图并进入商品详情时出现；仅移动视口可复现。',
        impact: '用户可左右拖动超出页面，右侧内容被裁切，影响浏览与下单流程。',
        confidence: 0.86
      },
      suggestion: '为图片设置 max-width: 100%; height: auto，并限制容器 overflow: hidden。'
    }),
    makeFinding({
      id: 'f-product-2',
      scanId: 'scan-demo-product',
      title: '结算按钮被底部悬浮工具栏遮挡',
      type: 'occlusion',
      severity: 'critical',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'mobile-390',
      selector: '.checkout-bar .checkout-btn',
      description:
        '底部悬浮工具栏覆盖结算按钮下方约 48px 区域，按钮点击热区被遮挡，移动端用户难以完成结算。',
      evidence: {
        summary: '工具栏 z-index 高于按钮且 bottom 偏移为 0，未预留安全区；按钮可见区域仅剩 62%。',
        trigger: '页面滚动到商品详情主体时工具栏吸附出现；安全区未适配。',
        impact: '移动端核心转化路径受阻，属于严重的可用性问题。',
        confidence: 0.93
      },
      suggestion: '为悬浮工具栏增加底部安全区间距或在滚动时自动隐藏，并为按钮保留点击热区。'
    }),
    makeFinding({
      id: 'f-product-3',
      scanId: 'scan-demo-product',
      title: '价格标签换行后垂直错位',
      type: 'element-out-of-bounds',
      severity: 'medium',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'desktop-1024',
      selector: '.price-tag',
      description: '1024px 宽度下价格标签换行，flex 布局未设置对齐方式，导致标签垂直方向偏移 8px。',
      evidence: {
        summary: '价格标签占据两行后与周边元素垂直基线不一致，偏移约 8px。',
        trigger: '视口宽度 992–1100px 之间出现。',
        impact: '信息密度较高的价格区域视觉不整齐，降低可信度。',
        confidence: 0.71
      },
      suggestion: '为容器设置 align-items: center，并给价格文本增加 white-space: nowrap 或预留最小宽度。'
    }),
    makeFinding({
      id: 'f-product-4',
      scanId: 'scan-demo-product',
      title: '购物车角标溢出视口边缘',
      type: 'layout-overflow',
      severity: 'low',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'mobile-375',
      selector: '.cart-badge',
      description: '375px 视口下购物车角标定位超出视口右侧约 12px，出现水平滚动。',
      evidence: {
        summary: '角标使用绝对定位 right: -12px，父容器未设置 overflow 限制。',
        trigger: '窄屏（≤375px）时出现。',
        impact: '轻微视觉瑕疵，可能触发整页横向滚动。',
        confidence: 0.68
      },
      suggestion: '将角标右偏移改为 0 或为父容器增加 overflow: hidden。'
    }),
    makeFinding({
      id: 'f-product-5',
      scanId: 'scan-demo-product',
      title: '1280 断点下主导航项相互挤压',
      type: 'responsive-anomaly',
      severity: 'medium',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'desktop-1280',
      selector: '.main-nav',
      description: '1280px 宽度下导航项换行且间距不均，部分菜单文字与图标重叠。',
      evidence: {
        summary: '导航容器 gap 固定 32px，1280 断点下项目总宽超出可用宽度导致换行。',
        trigger: '视口介于 1180–1360px 时出现。',
        impact: '导航可读性下降，用户可能点击错位目标。',
        confidence: 0.77
      },
      suggestion: '用 clamp/媒体查询缩小导航间距，或在该断点收起次要入口。'
    }),
    makeFinding({
      id: 'f-product-6',
      scanId: 'scan-demo-product',
      title: '规格弹层超出屏幕右边缘',
      type: 'element-out-of-bounds',
      severity: 'high',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'mobile-375',
      selector: '.spec-modal',
      description: '规格选择弹层固定宽度 360px，在 375px 视口下向右超出 24px，选项按钮被裁切。',
      evidence: {
        summary: '弹层宽度 360px + 左右内边距导致总宽 392px，超出视口。',
        trigger: '仅移动视口打开规格弹层时出现。',
        impact: '用户无法完整查看规格选项，属于功能阻塞问题。',
        confidence: 0.9
      },
      suggestion: '将弹层宽度改为 calc(100vw - 32px) 或 max-width: 100%。'
    }),
    makeFinding({
      id: 'f-product-7',
      scanId: 'scan-demo-product',
      title: '断点隐藏辅助文本未保留可访问名称',
      type: 'responsive-anomaly',
      severity: 'low',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'desktop-1440',
      selector: '.promo-hint',
      description: '基于断点隐藏促销说明时未保留可访问名称，屏幕阅读器用户失去上下文。',
      evidence: {
        summary: 'display: none 移除节点，未提供 aria-label 或 visually-hidden 替代文本。',
        trigger: '1440px 视口下规则触发隐藏。',
        impact: '辅助技术用户缺少必要说明，属于可访问性缺陷。',
        confidence: 0.6
      },
      suggestion: '使用 visually-hidden 保留语义，或为移除节点补充 aria-label。'
    }),
    makeFinding({
      id: 'f-product-8',
      scanId: 'scan-demo-product',
      title: '分享工具栏与内容区重叠',
      type: 'occlusion',
      severity: 'medium',
      url: 'https://demo-shop.example.com/product/42',
      viewportId: 'desktop-1024',
      selector: '.share-toolbar',
      description: '1024px 视口下固定分享工具栏与正文图片重叠约 40px，影响阅读。',
      evidence: {
        summary: '工具栏固定定位未与内容区留出间距。',
        trigger: '视口 ≤1024px 时出现。',
        impact: '正文被遮挡，阅读体验下降。',
        confidence: 0.72
      },
      suggestion: '为内容区增加右侧 padding 或让工具栏在窄屏下折叠。'
    })
  ];

  var docsFindings = [
    makeFinding({
      id: 'f-docs-1',
      scanId: 'scan-demo-docs',
      title: '代码块在移动端横向溢出',
      type: 'layout-overflow',
      severity: 'medium',
      url: 'https://demo-docs.example.com/guide',
      viewportId: 'mobile-390',
      selector: 'pre.code-block',
      description: '长命令片段未启用自动换行，代码块横向超出容器出现滚动。',
      evidence: {
        summary: 'pre 元素 white-space: pre 且未设置 overflow-x: auto。',
        trigger: '移动端宽视口加载长代码段时出现。',
        impact: '代码内容被截断，需手动横向滚动。',
        confidence: 0.74
      },
      suggestion: '为代码块增加 overflow-x: auto，或开启长行折行规则。'
    }),
    makeFinding({
      id: 'f-docs-2',
      scanId: 'scan-demo-docs',
      title: '侧边目录在窄屏下超出屏幕',
      type: 'element-out-of-bounds',
      severity: 'low',
      url: 'https://demo-docs.example.com/guide',
      viewportId: 'desktop-1440',
      selector: '.sidebar-toc',
      description: '目录宽度固定 280px，窗口缩到 1280 时挤压正文。',
      evidence: {
        summary: 'TOC 固定宽度未随容器收缩。',
        trigger: '桌面窄窗口出现。',
        impact: '正文可用宽度被压缩。',
        confidence: 0.62
      },
      suggestion: '为目录设置 min-width 与自适应宽度。'
    }),
    makeFinding({
      id: 'f-docs-3',
      scanId: 'scan-demo-docs',
      title: '移动端锚点按钮被广告条遮挡',
      type: 'occlusion',
      severity: 'medium',
      url: 'https://demo-docs.example.com/guide',
      viewportId: 'mobile-390',
      selector: '.back-top',
      description: '返回顶部按钮位于广告条下方，滚动到底部时不可点击。',
      evidence: {
        summary: '两个固定定位元素 z-index 冲突。',
        trigger: '滚动至页面底部时出现。',
        impact: '返回顶部功能不可用。',
        confidence: 0.8
      },
      suggestion: '调整 z-index 层级或底部偏移量。'
    })
  ];

  /* ------------------------------------------------------------------ 修复建议（FixSuggestion）
     字段：id / findingId / summary / explanation / diff / altSummary / risks / testedViewports */
  var fixById = {
    'f-product-1': {
      id: 'fix-f-product-1',
      findingId: 'f-product-1',
      summary: '限制主图宽度并允许等比缩放',
      explanation:
        '主图溢出的根因是 2x 图片的固有宽度大于容器，且缺少最大宽度约束。建议在 .product-gallery 内为 img 增加换行级约束：max-width: 100% 与 height: auto，保证任意分辨率图片在任意视口内等比缩放，并让容器 overflow: hidden 兜底。',
      diff: {
        file: 'styles.css',
        hunkHeader: '@@ -112,7 +112,12 @@ .product-gallery',
        lines: [
          { type: 'ctx', delNo: 112, addNo: 112, text: '.product-gallery {' },
          { type: 'ctx', delNo: 113, addNo: 113, text: '  position: relative;' },
          { type: 'ctx', delNo: 114, addNo: 114, text: '  overflow: hidden;' },
          { type: 'add', addNo: 115, text: '' },
          { type: 'add', addNo: 116, text: '  img {' },
          { type: 'add', addNo: 117, text: '    display: block;' },
          { type: 'add', addNo: 118, text: '    width: 100%;' },
          { type: 'add', addNo: 119, text: '    height: auto;' },
          { type: 'add', addNo: 120, text: '  }' },
          { type: 'ctx', delNo: 115, addNo: 121, text: '}' }
        ]
      },
      altSummary:
        '为 .product-gallery img 设置 width: 100% 与 height: auto，使 2x 主图在 390px 视口内等比缩放；容器已有 overflow: hidden 兜底。',
      risks: ['低分辨率图片会被放大显示，需确认源图尺寸足够。', '若存在大图预览交互，需单独处理预览层宽度。'],
      testedViewports: ['desktop-1440', 'mobile-390']
    },
    'f-product-2': {
      id: 'fix-f-product-2',
      findingId: 'f-product-2',
      summary: '为悬浮工具栏预留安全区间距并调整层级',
      explanation:
        '底部工具栏吸附位置与结算按钮重叠。建议：1) 为 .checkout-bar 增加底部安全区 padding（env(safe-area-inset-bottom)）；2) 工具栏 z-index 保持在按钮之上但按钮区域增加上下留白；3) 滚动方向感知时工具栏可自动收窄。',
      diff: {
        file: 'styles.css',
        hunkHeader: '@@ -208,6 +208,14 @@ .checkout-bar',
        lines: [
          { type: 'ctx', delNo: 208, addNo: 208, text: '.checkout-bar {' },
          { type: 'ctx', delNo: 209, addNo: 209, text: '  position: fixed;' },
          { type: 'ctx', delNo: 210, addNo: 210, text: '  bottom: 0;' },
          { type: 'del', delNo: 211, text: '  padding: 8px 12px;' },
          { type: 'add', addNo: 211, text: '  padding: 8px 12px calc(8px + env(safe-area-inset-bottom, 0px));' },
          { type: 'ctx', delNo: 212, addNo: 212, text: '}' },
          { type: 'ctx', delNo: 213, addNo: 213, text: '.checkout-btn {' },
          { type: 'add', addNo: 214, text: '  margin-bottom: 56px; /* 预留工具栏高度 */' },
          { type: 'ctx', delNo: 214, addNo: 215, text: '}' }
        ]
      },
      altSummary:
        '为 .checkout-bar 增加底部安全区间距，并给结算按钮预留 56px 底部外距，消除热区遮挡。',
      risks: ['增加底部留白可能影响 85% 以下视口高度的紧凑布局。', '需在真机安全区环境下验证效果。'],
      testedViewports: ['mobile-390']
    },
    'f-product-3': {
      id: 'fix-f-product-3',
      findingId: 'f-product-3',
      summary: '价格标签容器垂直居中并对齐基线',
      explanation:
        '价格标签换行后垂直错位源于 flex 容器默认拉伸与文本行高差异。建议为 .price-tag 的父容器设置 align-items: center，并给价格文本设置 white-space: nowrap 或 min-width，避免换行引起的基线偏移。',
      diff: {
        file: 'components.css',
        hunkHeader: '@@ -64,5 +64,8 @@ .price-row',
        lines: [
          { type: 'ctx', delNo: 64, addNo: 64, text: '.price-row {' },
          { type: 'ctx', delNo: 65, addNo: 65, text: '  display: flex;' },
          { type: 'add', addNo: 66, text: '  align-items: center;' },
          { type: 'add', addNo: 67, text: '  flex-wrap: wrap;' },
          { type: 'ctx', delNo: 66, addNo: 68, text: '}' }
        ]
      },
      altSummary: '为价格行容器设置 align-items: center 与 flex-wrap: wrap，固定多行文本的垂直对齐。',
      risks: ['多行情况下可能出现行间空隙，需要确认行高。'],
      testedViewports: ['desktop-1024']
    },
    'f-product-5': {
      id: 'fix-f-product-5',
      findingId: 'f-product-5',
      summary: '缩小窄断点下的导航间距',
      explanation:
        '主导航在 1180–1360px 之间换行挤压。建议用 clamp 缩小 gap，或在 1280 断点收起次要入口，保证导航单行展示。',
      diff: {
        file: 'styles.css',
        hunkHeader: '@@ -58,4 +58,12 @@ .main-nav',
        lines: [
          { type: 'ctx', delNo: 58, addNo: 58, text: '.main-nav {' },
          { type: 'ctx', delNo: 59, addNo: 59, text: '  display: flex;' },
          { type: 'del', delNo: 60, text: '  gap: 32px;' },
          { type: 'add', addNo: 60, text: '  gap: clamp(12px, 1.6vw, 32px);' },
          { type: 'add', addNo: 61, text: '' },
          { type: 'add', addNo: 62, text: '  @media (max-width: 1320px) {' },
          { type: 'add', addNo: 63, text: '    .main-nav .nav-secondary { display: none; }' },
          { type: 'add', addNo: 64, text: '  }' },
          { type: 'ctx', delNo: 61, addNo: 65, text: '}' }
        ]
      },
      altSummary: '导航间距改为 clamp(12px, 1.6vw, 32px)，并在 1320px 以下隐藏次要导航入口。',
      risks: ['收起次要入口可能影响部分用户习惯，需要埋点确认入口使用率。'],
      testedViewports: ['desktop-1280', 'desktop-1440']
    },
    'f-product-6': {
      id: 'fix-f-product-6',
      findingId: 'f-product-6',
      summary: '弹层宽度改为视口自适应',
      explanation:
        '规格弹层固定 360px + 内边距导致 375px 视口下溢出。建议弹层宽度使用 calc(100vw - 32px)，并限制最大宽度；同时为按钮组设置换行。',
      diff: {
        file: 'components.css',
        hunkHeader: '@@ -132,4 +132,9 @@ .spec-modal',
        lines: [
          { type: 'ctx', delNo: 132, addNo: 132, text: '.spec-modal {' },
          { type: 'del', delNo: 133, text: '  width: 360px;' },
          { type: 'add', addNo: 133, text: '  width: min(calc(100vw - 32px), 360px);' },
          { type: 'add', addNo: 134, text: '  max-width: 100%;' },
          { type: 'ctx', delNo: 134, addNo: 135, text: '}' }
        ]
      },
      altSummary: '弹层宽度改为 min(calc(100vw - 32px), 360px)，确保 375px 视口下完整可见。',
      risks: ['窄屏下弹层变窄后选项按钮可能换行，需要补充间距。'],
      testedViewports: ['mobile-375', 'mobile-390']
    },
    'f-product-8': {
      id: 'fix-f-product-8',
      findingId: 'f-product-8',
      summary: '窄屏下收起固定分享工具栏',
      explanation:
        '1024px 下固定分享工具栏与正文重叠。建议媒体查询在 ≤1024px 时将工具栏折叠为浮动按钮，或给内容区增加右侧 padding。',
      diff: {
        file: 'styles.css',
        hunkHeader: '@@ -176,6 +176,10 @@ .share-toolbar',
        lines: [
          { type: 'ctx', delNo: 176, addNo: 176, text: '.share-toolbar {' },
          { type: 'ctx', delNo: 177, addNo: 177, text: '  position: fixed;' },
          { type: 'add', addNo: 178, text: '  right: 24px;' },
          { type: 'add', addNo: 179, text: '  top: 50%;' },
          { type: 'add', addNo: 180, text: '  transform: translateY(-50%);' },
          { type: 'ctx', delNo: 178, addNo: 181, text: '}' },
          { type: 'add', addNo: 182, text: '@media (max-width: 1024px) {' },
          { type: 'add', addNo: 183, text: '  .share-toolbar { display: none; }' },
          { type: 'add', addNo: 184, text: '}' }
        ]
      },
      altSummary: '窄屏下隐藏固定分享工具栏，避免与正文重叠。',
      risks: ['隐藏后分享入口不可见，需要提供替代入口。'],
      testedViewports: ['desktop-1024']
    }
  };

  /* ------------------------------------------------------------------ 验证结果模板（VerificationResult）
     字段对齐策划案 6.2：status / targetFindingId / beforeSummary / afterSummary /
     regressions / testedViewports / timestamp */
  function makeVerification(opts) {
    return {
      id: opts.id,
      findingId: opts.findingId,
      fixId: opts.fixId,
      status: opts.status,
      beforeSummary: opts.beforeSummary,
      afterSummary: opts.afterSummary,
      regressions: opts.regressions || [],
      testedViewports: opts.testedViewports || [],
      testedAt: opts.testedAt,
      scope: '演示数据：基于模拟规则集与固定样例的验证'
    };
  }

  var verificationByFinding = {
    'f-product-1': makeVerification({
      id: 'ver-f-product-1',
      findingId: 'f-product-1',
      fixId: 'fix-f-product-1',
      status: 'passed',
      beforeSummary: '修复前：手机 390 视口存在 390px 水平溢出，主图右侧被裁切。',
      afterSummary: '修复后：手机 390 视口无水平滚动，主图完整显示且比例正常。',
      testedViewports: ['desktop-1440', 'mobile-390'],
      testedAt: '2026-10-20T14:41:00+08:00'
    }),
    'f-product-2': makeVerification({
      id: 'ver-f-product-2',
      findingId: 'f-product-2',
      fixId: 'fix-f-product-2',
      status: 'failed',
      beforeSummary: '修复前：结算按钮被悬浮工具栏遮挡，可见区域仅剩 62%。',
      afterSummary: '修复后：按钮已完整可见，但引入了新的回归问题（见下）。',
      regressions: [
        {
          title: '移动端底部安全区按钮组间距异常',
          severity: 'medium',
          note: '新增的底部留白导致按钮组整体上移，覆盖商品规格提示区域。'
        }
      ],
      testedViewports: ['mobile-390'],
      testedAt: '2026-10-20T14:44:00+08:00'
    }),
    'f-product-3': makeVerification({
      id: 'ver-f-product-3',
      findingId: 'f-product-3',
      fixId: 'fix-f-product-3',
      status: 'unverified',
      beforeSummary: '修复前：价格标签换行后垂直错位约 8px。',
      afterSummary: '尚未运行验证：目标问题状态未知。',
      testedViewports: [],
      testedAt: '2026-10-20T14:52:00+08:00'
    }),
    'f-product-5': makeVerification({
      id: 'ver-f-product-5',
      findingId: 'f-product-5',
      fixId: 'fix-f-product-5',
      status: 'passed',
      beforeSummary: '修复前：1280 断点下导航换行挤压。',
      afterSummary: '修复后：1280 断点导航单行展示，间距均匀。',
      testedViewports: ['desktop-1280', 'desktop-1440'],
      testedAt: '2026-10-20T14:47:00+08:00'
    }),
    'f-docs-1': makeVerification({
      id: 'ver-f-docs-1',
      findingId: 'f-docs-1',
      fixId: 'fix-f-docs-1',
      status: 'unverified',
      beforeSummary: '修复前：移动端代码块存在横向滚动。',
      afterSummary: '尚未运行验证：目标问题状态未知。',
      testedViewports: [],
      testedAt: '2026-10-19T09:25:00+08:00'
    })
  };

  /* 按检查类型生成通用修复建议（无专属模板时使用） */
  function genericFix(finding) {
    return {
      id: 'fix-' + finding.id,
      findingId: finding.id,
      summary: '调整布局约束以消除 ' + finding.type + ' 类问题（通用模板）',
      explanation:
        '该问题的通用处理思路：定位 ' +
        (finding.selector || '目标元素') +
        ' 的布局约束，检查宽度、溢出、定位与层级设置，按 ' +
        finding.suggestion +
        ' 方向进行调整。具体补丁需结合项目实际样式确认。',
      diff: {
        file: '（示例文件，仅演示）',
        hunkHeader: '@@ 通用模板 · 演示',
        lines: [
          { type: 'del', delNo: 1, text: '/* 目标元素当前样式 */' },
          { type: 'add', addNo: 1, text: '/* 演示：按建议方向调整布局约束 */' }
        ]
      },
      altSummary: '通用模板：按建议方向调整目标元素的布局约束，具体补丁需人工确认。',
      risks: ['通用模板不保证适用于具体项目，需结合实际样式与组件结构核对。'],
      testedViewports: finding.viewport ? [finding.viewport.id] : []
    };
  }

  /* 按 finding 类型生成通用验证结果（无预设时使用） */
  function genericVerification(finding) {
    return makeVerification({
      id: 'ver-' + finding.id,
      findingId: finding.id,
      fixId: 'fix-' + finding.id,
      status: 'passed',
      beforeSummary: '修复前：' + finding.title + '（问题状态存在）。',
      afterSummary: '修复后：目标问题在模拟验证中未再复现。',
      testedViewports: finding.viewport ? [finding.viewport.id] : [],
      testedAt: new Date().toISOString()
    });
  }

  CodePilot.mockData = {
    viewportOf: viewportOf,
    demoScans: demoScans,
    findingsByScan: {
      'scan-demo-product': productFindings,
      'scan-demo-docs': docsFindings,
      'scan-demo-legacy': [],
      'scan-demo-landing': []
    },
    fixById: fixById,
    verificationByFinding: verificationByFinding,
    genericFix: genericFix,
    genericVerification: genericVerification,
    /** 未选择任何检查项时的默认检查项 */
    DEFAULT_CHECKS: config.DEFAULT_CHECKS
  };
})(window);
