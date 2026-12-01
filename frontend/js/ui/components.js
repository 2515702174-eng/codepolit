/* CodePilot Frontend Inspector — 共享 UI 组件 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = (CodePilot.ui = CodePilot.ui || {});

  /* ------------------------------------------------------------------ 图标
     统一线性图标（stroke=currentColor），不混用 emoji 与不同风格图标。
     size 通过 CSS .icon 控制。 */
  var ICONS = {
    logo:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M4.5 12V4.8l7 4.2-7 3z"/><path d="M13 8h-1"/></svg>',
    menu:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" class="icon" aria-hidden="true"><path d="M2.5 4h11M2.5 8h11M2.5 12h11"/></svg>',
    plus:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" class="icon" aria-hidden="true"><path d="M8 3v10M3 8h10"/></svg>',
    arrowLeft:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M9.5 3.5 5 8l4.5 4.5"/><path d="M5.5 8H13"/></svg>',
    external:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M9 3h4v4"/><path d="M13 3 7.5 8.5"/><path d="M12 10v2.5a.5.5 0 0 1-.5.5h-8a.5.5 0 0 1-.5-.5v-8a.5.5 0 0 1 .5-.5H6"/></svg>',
    check:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M3 8.5 6.5 12 13 4.5"/></svg>',
    x:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" class="icon" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8"/></svg>',
    eye:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M1.5 8s2.3-4.5 6.5-4.5S14.5 8 14.5 8s-2.3 4.5-6.5 4.5S1.5 8 1.5 8z"/><circle cx="8" cy="8" r="1.8"/></svg>',
    wrench:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M10.5 2.5a3.6 3.6 0 0 1 3.8 4.3L11 10l-1.3-1.3 3.2-3.2a1.7 1.7 0 1 0-2.4-2.4l-.6.6a3.6 3.6 0 0 1-.4-1.2z"/><path d="M8.2 9.4 2.5 15l-1.5-1.5 5.6-5.6"/></svg>',
    code:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="m5.5 4.5-3 3.5 3 3.5M10.5 4.5l3 3.5-3 3.5"/></svg>',
    chart:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" class="icon" aria-hidden="true"><path d="M2.5 13.5v-9M7 13.5V8M11.5 13.5V5.5M14 13.5h-12"/></svg>',
    clock:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/><path d="M8 5v3.2l2 1.2"/></svg>',
    settings:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><circle cx="8" cy="8" r="2"/><path d="M8 1.8v1.4M8 12.8v1.4M1.8 8h1.4M12.8 8h1.4M3.6 3.6l1 1M11.4 11.4l1 1M12.4 3.6l-1 1M4.6 11.4l-1 1"/></svg>',
    alert:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M8 2.5 14.5 13h-13L8 2.5z"/><path d="M8 6.5v3.2M8 11.5v.1"/></svg>',
    info:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" class="icon" aria-hidden="true"><circle cx="8" cy="8" r="5.5"/><path d="M8 7.2v3M8 5.4v.1"/></svg>',
    sparkle:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M8 2.5 9.2 6l3.5 1.2-3.5 1.2L8 12l-1.2-3.6-3.5-1.2L6.8 6z"/></svg>',
    copy:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><rect x="6" y="6" width="7.5" height="7.5" rx="1.2"/><path d="M4 10.5H3.2A1.2 1.2 0 0 1 2 9.3V2.7A1.2 1.2 0 0 1 3.2 1.5h6.6A1.2 1.2 0 0 1 11 2.7V4"/></svg>',
    play:
      '<svg viewBox="0 0 16 16" fill="currentColor" class="icon" aria-hidden="true"><path d="M5.5 3.5 12 8l-6.5 4.5v-9z"/></svg>',
    refresh:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M13.2 8a5.2 5.2 0 1 1-1.6-3.7"/><path d="M13.5 2.8v2.7h-2.7"/></svg>',
    scan:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><rect x="2.5" y="2.5" width="11" height="11" rx="1.5"/><path d="M5 8h6M8 5.5v5"/></svg>',
    list:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" class="icon" aria-hidden="true"><path d="M5.5 4h8M5.5 8h8M5.5 12h8"/><path d="M2.5 4h.1M2.5 8h.1M2.5 12h.1"/></svg>',
    doc:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M9 1.8H4.2a1.2 1.2 0 0 0-1.2 1.2v10a1.2 1.2 0 0 0 1.2 1.2h7.6a1.2 1.2 0 0 0 1.2-1.2V5.5L9 1.8z"/><path d="M9 1.8V5.5h3.8M5.5 8.5h5M5.5 11h3.5"/></svg>',
    shield:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M8 1.8 13.5 4v4.2c0 3-2.3 5-5.5 6-3.2-1-5.5-3-5.5-6V4L8 1.8z"/></svg>',
    externalLink:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M9 3h4v4"/><path d="M13 3 7.5 8.5"/></svg>',
    upload:
      '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true"><path d="M8 10V2.8M5 5.5 8 2.5l3 3"/><path d="M2.8 10.5v2a1 1 0 0 0 1 1h8.4a1 1 0 0 0 1-1v-2"/></svg>'
  };

  // Main navigation and inspection tools share one 24px pen-line vocabulary.
  // Slightly open corners suggest measurement marks; there are no random strokes.
  function penIcon(paths) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" class="icon" aria-hidden="true">' + paths + '</svg>';
  }
  ICONS.logo = penIcon('<path d="M4 8.5 4.3 4l5.1.2M15 4.3l4.9-.2-.1 4.5M20 15l-.3 5-4.7-.2M9 20.1l-5-.2.2-4.9"/><path d="m8.2 15.8 1-3.6 5.9-6 2.8 2.7-6.1 6-3.6.9Z"/>');
  ICONS.chart = penIcon('<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4z"/><path class="icon-accent" d="M14 19.5v-4M17 19.5v-7M20 19.5v-2"/>');
  ICONS.scan = penIcon('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/><path class="icon-accent" d="M8 12h8M12 8v8"/>');
  ICONS.doc = penIcon('<path d="M14 3H5v18h14V8l-5-5ZM14 3v5h5"/><path class="icon-accent" d="M8 12h8M8 16h5"/>');
  ICONS.clock = penIcon('<path d="M4.5 8a8 8 0 1 1-.2 7M4 3v5h5"/><path class="icon-accent" d="M12 7v5l3 2"/>');
  ICONS.settings = penIcon('<path d="M4 6h5M13 6h7M4 12h10M18 12h2M4 18h3M11 18h9"/><path class="icon-accent" d="M9 3v6M14 9v6M7 15v6"/>');
  ICONS.monitor = penIcon('<path d="M3 4h18v12H3zM12 16v4M8 20h8"/><path class="icon-accent" d="M6 7h5"/>');
  ICONS.phone = penIcon('<rect x="7" y="2.5" width="10" height="19" rx="1.8"/><path class="icon-accent" d="M10 5h4M10.5 18.5h3"/>');
  ICONS.overflow = penIcon('<path d="M7 4H4v16h3M17 4h3v16h-3"/><path class="icon-accent" d="m9 8-4 4 4 4M5 12h14m-4-4 4 4-4 4"/>');
  ICONS.bounds = penIcon('<path d="M15 3H3v18h18V9M3 8h12v13"/><path class="icon-accent" d="m13 11 8-8m-6 0h6v6"/>');
  ICONS.layers = penIcon('<path d="M3 9h12v12H3z"/><path class="icon-accent" d="M9 3h12v12H9z"/>');
  ICONS.responsive = penIcon('<path d="M14 15H3V4h17v4M8 15v4M5 19h7"/><rect class="icon-accent" x="16" y="10" width="6" height="11" rx="1"/>');

  // CodePilot Calibration Icons. Every visible glyph is normalized to the same
  // 24px grid and optical stroke. Open corners mean boundary/viewport; short
  // accent strokes mean the measured object or the current action.
  function calibrationIcon(paths) {
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" vector-effect="non-scaling-stroke" class="icon" aria-hidden="true">' + paths + '</svg>';
  }
  Object.assign(ICONS, {
    logo: calibrationIcon('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/><path class="icon-accent" d="m8 16 1.2-4.2 6.1-6.1 3 3-6.1 6.1L8 16Z"/>'),
    menu: calibrationIcon('<path d="M4 7h16M4 12h11M4 17h16"/>'),
    plus: calibrationIcon('<path d="M12 5v14M5 12h14"/>'),
    arrowLeft: calibrationIcon('<path d="m10 5-7 7 7 7M3 12h18"/>'),
    external: calibrationIcon('<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>'),
    externalLink: calibrationIcon('<path d="M14 4h6v6M20 4l-9 9"/>'),
    check: calibrationIcon('<path d="m5 12.5 4.2 4.2L19 7"/>'),
    x: calibrationIcon('<path d="m6 6 12 12M18 6 6 18"/>'),
    eye: calibrationIcon('<path d="M3 12s3.2-5.5 9-5.5 9 5.5 9 5.5-3.2 5.5-9 5.5S3 12 3 12Z"/><circle class="icon-accent" cx="12" cy="12" r="2.5"/>'),
    accessibility: calibrationIcon('<circle cx="12" cy="4.5" r="1.75"/><path d="M4 9h16M12 7v7M12 14l-5 7M12 14l5 7"/><path class="icon-accent" d="M4 4v2M20 4v2"/>'),
    wrench: calibrationIcon('<path d="M14.5 5.2a4.5 4.5 0 0 0-5.7 5.7L3.5 16.2a2 2 0 1 0 2.8 2.8l5.3-5.3a4.5 4.5 0 0 0 5.7-5.7l-2.8 2.8-2.3-.6-.6-2.3 2.9-2.7Z"/>'),
    code: calibrationIcon('<path d="m9 7-5 5 5 5M15 7l5 5-5 5"/>'),
    chart: calibrationIcon('<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4z"/><path class="icon-accent" d="M15 20v-4M18 20v-7M21 20v-2"/>'),
    clock: calibrationIcon('<path d="M5 8a8 8 0 1 1-.2 8M4 4v5h5"/><path class="icon-accent" d="M12 7v5l3 2"/>'),
    settings: calibrationIcon('<path d="M4 6h5M13 6h7M4 12h10M18 12h2M4 18h3M11 18h9"/><path class="icon-accent" d="M9 3v6M14 9v6M7 15v6"/>'),
    alert: calibrationIcon('<path d="m12 3 9 17H3L12 3Z"/><path class="icon-accent" d="M12 9v5M12 17h.01"/>'),
    info: calibrationIcon('<circle cx="12" cy="12" r="9"/><path class="icon-accent" d="M12 11v5M12 8h.01"/>'),
    sparkle: calibrationIcon('<path d="m12 3 1.6 5.4L19 10l-5.4 1.6L12 17l-1.6-5.4L5 10l5.4-1.6L12 3Z"/><path class="icon-accent" d="m18 16 .7 2.3L21 19l-2.3.7L18 22l-.7-2.3L15 19l2.3-.7L18 16Z"/>'),
    copy: calibrationIcon('<rect x="8" y="8" width="12" height="12" rx="1.5"/><path d="M16 5V4H5a1 1 0 0 0-1 1v11h1"/>'),
    play: calibrationIcon('<path class="icon-accent" d="m9 6 9 6-9 6V6Z"/>'),
    refresh: calibrationIcon('<path d="M20 12a8 8 0 1 1-2.4-5.7"/><path class="icon-accent" d="M20 4v6h-6"/>'),
    scan: calibrationIcon('<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5"/><path class="icon-accent" d="M7 12h10M12 7v10"/>'),
    list: calibrationIcon('<path d="M8 6h12M8 12h12M8 18h12"/><path class="icon-accent" d="M4 6h.01M4 12h.01M4 18h.01"/>'),
    doc: calibrationIcon('<path d="M14 3H5v18h14V8l-5-5ZM14 3v5h5"/><path class="icon-accent" d="M8 12h8M8 16h5"/>'),
    shield: calibrationIcon('<path d="m12 3 8 3v6c0 4.4-3.2 7.2-8 9-4.8-1.8-8-4.6-8-9V6l8-3Z"/><path class="icon-accent" d="m8.5 12 2.2 2.2 4.8-5"/>'),
    upload: calibrationIcon('<path d="M12 15V4M8 8l4-4 4 4"/><path d="M4 14v5a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-5"/>'),
    screenshotUpload: calibrationIcon('<path d="M13 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-6"/><path d="m7 16 3-4 4 5h3"/><circle cx="8" cy="8" r="1"/><path class="icon-accent" d="M18 11V3m-3 3 3-3 3 3"/>'),
    monitor: calibrationIcon('<path d="M3 4h18v12H3zM12 16v4M8 20h8"/><path class="icon-accent" d="M6 7h5"/>'),
    phone: calibrationIcon('<rect x="7" y="2.5" width="10" height="19" rx="1.8"/><path class="icon-accent" d="M10 5h4M10.5 18.5h3"/>'),
    overflow: calibrationIcon('<path d="M7 4H4v16h3M17 4h3v16h-3"/><path class="icon-accent" d="m9 8-4 4 4 4M5 12h14m-4-4 4 4-4 4"/>'),
    bounds: calibrationIcon('<path d="M15 3H3v18h18V9M3 8h12v13"/><path class="icon-accent" d="m13 11 8-8m-6 0h6v6"/>'),
    layers: calibrationIcon('<path d="M3 9h12v12H3z"/><path class="icon-accent" d="M9 3h12v12H9z"/>'),
    responsive: calibrationIcon('<path d="M14 15H3V4h17v4M8 15v4M5 19h7"/><rect class="icon-accent" x="16" y="10" width="6" height="11" rx="1"/>')
  });

  // Review domains share the Calibration grid; paths are semantic, never random.
  Object.assign(ICONS, {
    contract: calibrationIcon('<path d="M8 3H4v18h16V3h-4M9 3h6v4H9zM8 12l-2 2 2 2M16 12l2 2-2 2M13 11l-2 6"/>'),
    identity: calibrationIcon('<circle cx="8" cy="9" r="4"/><path d="m11 12 9 9m-5-5 3-3m-1 5 3-3M3 4v-1h4"/>'),
    ownership: calibrationIcon('<circle cx="8" cy="7" r="3"/><path d="M3 19v-3a5 5 0 0 1 10 0v3M17 4h4v5M21 15v5h-5M16 11l2 2 4-5"/>'),
    fields: calibrationIcon('<path d="M4 4h16v16H4zM4 9h16M10 9v11M7 13h.1M7 17h.1M13 13h4M13 17h4"/>'),
    database: calibrationIcon('<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>'),
    inputBoundary: calibrationIcon('<path d="M14 4h6v16h-6M4 4h4M4 20h4M3 12h12m-4-4 4 4-4 4"/>'),
    callback: calibrationIcon('<path d="M4 9a8 8 0 0 1 14-4l2 3M20 3v5h-5M20 15A8 8 0 0 1 6 19l-2-3M4 21v-5h5"/>'),
    agent: calibrationIcon('<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M9 10h.1M15 10h.1M9 14h6"/>'),
    workflow: calibrationIcon('<path d="M3 4h6v6H3zM15 14h6v6h-6zM9 7h9v7m-3-3 3 3 3-3M6 10v7h5"/>'),
    stateMachine: calibrationIcon('<circle cx="5" cy="12" r="3"/><circle cx="18" cy="5" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8 10 7-4m-2-1 2 1-1 2M8 14l7 4m-1-2 1 2-2 1"/>'),
    consistency: calibrationIcon('<path d="M3 3h12v12H3zM9 9h12v12H9zM6 6h6M12 18h6"/>'),
    recovery: calibrationIcon('<path d="M4 9a8 8 0 1 1 1 9M3 4v5h5M12 7v5l3 2"/>'),
    job: calibrationIcon('<path d="M4 3h16v5H4zM4 11h10v5H4zM4 19h8"/><circle cx="18" cy="18" r="4"/><path d="M18 16v2l1 1"/>'),
    budget: calibrationIcon('<path d="M4 18a9 9 0 1 1 16 0M12 5v2M5 12h2M17 12h2M12 14l4-5M7 21h10"/><circle cx="12" cy="14" r="1.5"/>'),
    environment: calibrationIcon('<path d="M3 4h18v16H3zM3 8h18M6 6h.1M9 6h.1M6 12l3 3-3 3M12 17h5"/>'),
    supplyChain: calibrationIcon('<path d="m12 3 8 4-8 4-8-4 8-4ZM4 7v10l8 4 8-4V7M12 11v10M8 5l8 4"/>'),
    deployment: calibrationIcon('<path d="M4 5h12v14H4zM7 9h6M7 12h6M7 15h3M19 4v6m-3-3 3 3 3-3M19 20v-6m-3 3 3-3 3 3"/>'),
    observability: calibrationIcon('<path d="M2 12s4-6 10-6 10 6 10 6-4 6-10 6-10-6-10-6Z"/><path d="M6 12h3l2-3 2 6 2-3h3"/>'),
    regression: calibrationIcon('<path d="M4 3h12v5M4 3v18h12v-5M7 8h5M7 12h3M7 16h3M14 12h7m-3-3 3 3-3 3"/>'),
    folder: calibrationIcon('<path d="M3 6h7l2 3h9v12H3V6ZM3 6V3h7l2 3h7v3"/>')
  });

  /** 返回图标 HTML：ui.icon('name', 'class') */
  ui.icon = function (name, extraClass) {
    var svg = ICONS[name] || ICONS.info;
    if (extraClass) {
      return svg.replace('class="icon"', 'class="icon ' + extraClass + '"');
    }
    return svg;
  };

  /* ------------------------------------------------------------------ 文案映射 */
  var SEVERITY_LABEL = {
    critical: '严重',
    high: '高',
    medium: '中',
    low: '低'
  };

  var CHECK_TYPE_LABEL = {};
  (function () {
    CodePilot.config.CHECK_TYPES.forEach(function (t) {
      CHECK_TYPE_LABEL[t.id] = t.label;
    });
  })();

  var SCAN_STATUS = {
    queued: { label: '排队中', cls: 'badge--muted' },
    running: { label: '运行中', cls: 'badge--accent' },
    completed: { label: '已完成', cls: 'badge--ok' },
    failed: { label: '失败', cls: 'badge--danger' },
    timeout: { label: '超时', cls: 'badge--danger' },
    partial: { label: '部分完成', cls: 'badge--warn' },
    cancelled: { label: '已取消', cls: 'badge--muted' }
  };

  var VERIF_LABEL = {
    passed: { label: '通过', cls: 'verif--passed', icon: 'check' },
    failed: { label: '失败', cls: 'verif--failed', icon: 'x' },
    unverified: { label: '未验证', cls: 'verif--unverified', icon: 'clock' }
  };

  ui.severityLabel = function (severity) {
    return SEVERITY_LABEL[severity] || severity;
  };

  ui.checkTypeLabel = function (type) {
    return CHECK_TYPE_LABEL[type] || type;
  };

  ui.scanStatusLabel = function (status) {
    return (SCAN_STATUS[status] || { label: status }).label;
  };

  /* ------------------------------------------------------------------ 徽章渲染 */
  ui.sevBadge = function (severity) {
    return (
      '<span class="sev sev--' +
      ui.escapeHtml(severity) +
      '">' +
      ui.escapeHtml(ui.severityLabel(severity)) +
      '</span>'
    );
  };

  ui.scanStatusBadge = function (status) {
    var info = SCAN_STATUS[status] || { label: status, cls: 'badge--muted' };
    return '<span class="badge ' + info.cls + '">' + ui.escapeHtml(info.label) + '</span>';
  };

  ui.verifBadge = function (status) {
    var info = VERIF_LABEL[status] || VERIF_LABEL.unverified;
    return (
      '<span class="verif-status ' +
      info.cls +
      '">' +
      ui.escapeHtml(info.label) +
      '</span>'
    );
  };

  ui.typeChip = function (type) {
    return '<span class="pill">' + ui.escapeHtml(ui.checkTypeLabel(type)) + '</span>';
  };

  ui.viewportChip = function (viewport) {
    if (!viewport) {
      return '';
    }
    return (
      '<span class="pill pill--mono">' +
      ui.escapeHtml(viewport.label || viewport.id || viewport) +
      (viewport.size ? ' · ' + ui.escapeHtml(viewport.size) : '') +
      '</span>'
    );
  };

  ui.demoTag = function (short) {
    if (!CodePilot.config.DEMO_MODE) return '';
    var text = short ? CodePilot.config.COPY.demoTagShort : CodePilot.config.COPY.demoTag;
    return '<span class="demo-tag">' + ui.icon('info') + ui.escapeHtml(text) + '</span>';
  };

  /* ------------------------------------------------------------------ 代码差异 */
  ui.diffHtml = function (fix) {
    if (!fix || !fix.diff) {
      return '';
    }
    var diff = fix.diff;
    var addCount = 0;
    var delCount = 0;
    var linesHtml = '';

    (diff.lines || []).forEach(function (line) {
      var cls = 'diff-line--' + line.type;
      var marker = line.type === 'add' ? '+' : line.type === 'del' ? '−' : ' ';
      var no = line.type === 'add' ? line.addNo : line.delNo;
      if (line.type === 'del') {
        delCount += 1;
      }
      if (line.type === 'add') {
        addCount += 1;
      }
      linesHtml +=
        '<div class="diff-line ' +
        cls +
        '"><span class="diff-ln" aria-hidden="true">' +
        ui.escapeHtml(no == null ? '' : no) +
        '</span><span class="diff-code"><span aria-hidden="true">' +
        marker +
        ' </span>' +
        ui.escapeHtml(line.text || '') +
        '</span></div>';
    });

    var summary =
      '代码差异：' +
      (diff.file || '文件') +
      '，新增 ' +
      addCount +
      ' 行、删除 ' +
      delCount +
      ' 行。替代说明：' +
      (fix.altSummary || '无附加说明');

    return (
      '<figure class="diff" role="group" aria-label="候选修复代码差异">' +
      '<div class="diff-head"><span class="diff-file mono">' +
      ui.escapeHtml(diff.file || '') +
      '</span><span>' +
      ui.escapeHtml(fix.summary || '') +
      ' · 仅演示</span></div>' +
      (diff.hunkHeader
        ? '<div class="diff-hunk mono">' + ui.escapeHtml(diff.hunkHeader) + '</div>'
        : '') +
      linesHtml +
      '<figcaption class="diff-summary">' +
      ui.escapeHtml(summary) +
      '</figcaption>' +
      '</figure>'
    );
  };

  /* ------------------------------------------------------------------ 空状态 / 提示条 */
  ui.emptyState = function (opts) {
    var actions = '';
    if (opts.actions && opts.actions.length) {
      actions =
        '<div class="empty-actions">' +
        opts.actions
          .map(function (a) {
            return (
              '<a class="btn ' +
              (a.primary ? 'btn--primary' : 'btn--ghost') +
              '" href="' +
              a.href +
              '">' +
              (a.icon ? ui.icon(a.icon) : '') +
              ui.escapeHtml(a.label) +
              '</a>'
            );
          })
          .join('') +
        '</div>';
    }
    return (
      '<div class="empty">' +
      '<span class="empty-icon">' +
      ui.icon(opts.icon || 'doc') +
      '</span>' +
      '<p class="empty-title">' +
      ui.escapeHtml(opts.title || '暂无内容') +
      '</p>' +
      (opts.text ? '<p class="empty-text">' + ui.escapeHtml(opts.text) + '</p>' : '') +
      actions +
      '</div>'
    );
  };

  ui.banner = function (kind, text, iconName) {
    var icons = { info: 'info', warn: 'alert', danger: 'x', ok: 'check' };
    return (
      '<div class="banner banner--' +
      (kind || 'info') +
      '" role="' +
      (kind === 'danger' ? 'alert' : 'status') +
      '">' +
      ui.icon(iconName || icons[kind] || 'info') +
      '<span>' +
      text +
      '</span></div>'
    );
  };

  /* ------------------------------------------------------------------ Toast */
  ui.toast = function (message, kind) {
    var region = document.getElementById('toast-region');
    if (!region) {
      return;
    }
    var iconName = kind === 'err' ? 'x' : kind === 'ok' ? 'check' : kind === 'warn' ? 'alert' : 'info';
    var node = document.createElement('div');
    node.className = 'toast toast--' + (kind || 'info');
    node.setAttribute('role', 'status');
    node.innerHTML =
      '<span class="toast-icon">' +
      ui.icon(iconName) +
      '</span><span>' +
      ui.escapeHtml(message) +
      '</span>';
    region.appendChild(node);
    setTimeout(function () {
      if (node.parentNode) {
        node.parentNode.removeChild(node);
      }
    }, 3600);
  };

  /* ------------------------------------------------------------------ 进度条标记 */
  ui.progressBar = function (percent, isDone, isFailed) {
    var cls = isDone ? ' is-done' : isFailed ? ' is-failed' : '';
    return (
      '<div class="progress" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' +
      Math.round(percent) +
      '" aria-label="扫描进度"><div class="progress-bar' +
      cls +
      '" style="width:' +
      Math.round(percent) +
      '%"></div></div>'
    );
  };
})(window);
