/* CodePilot Frontend Inspector — 审查报告 Report */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;
  var reportService = null;

  function rs() {
    if (!reportService) {
      reportService = CodePilot.reportService;
    }
    return reportService;
  }

  var pages = (CodePilot.pages = CodePilot.pages || {});

  pages.report = {
    title: '审查报告',
    render: function (root) {
      var scan = CodePilot.store.getCurrentScan();
      if (scan && scan.inputSource === 'screenshot-upload') {
        root.innerHTML = '<div class="page"><h1 class="page-title">截图上传</h1><p>截图已保存，视觉审查尚未配置。</p><div class="panel panel-body"><h2 class="panel-title"></h2><p class="image-meta"></p><img style="max-width:100%;height:auto" alt="已保存的截图"></div><a class="btn btn--ghost" href="#/history?source=screenshot-upload">已上传图片 / 删除记录</a></div>';
        root.querySelector('h2').textContent = scan.originalFilename;
        root.querySelector('.image-meta').textContent = '已上传 · ' + scan.image.width + ' × ' + scan.image.height + ' · ' + scan.image.sizeBytes + ' 字节 · PNG';
        root.querySelector('img').src = scan.image.url;
        return;
      }

      if (!scan) {
        root.innerHTML =
          '<div class="page">' +
          (config.DEMO_MODE ? ui.banner('warn', config.COPY.demoBanner, 'info') : '') +
          '<div class="panel"><div class="panel-body">' +
          ui.emptyState({
            icon: 'doc',
            title: '还没有可查看的审查报告',
            text: '先运行一次审查，报告页会展示问题清单、证据与修复入口。',
            actions: [
              { label: '开始一次审查', href: '#/scan/new', primary: true, icon: 'plus' },
              { label: '查看历史记录', href: '#/history' }
            ]
          }) +
          '</div></div></div>';
        return;
      }

      // 旧报告可能仍持久化已停用的焦点/热区尺寸启发式结果；界面不再展示。
      var findings = CodePilot.store.getFindings(scan.id).filter(function (finding) {
        return finding.ruleId !== 'focus-visibility' && finding.ruleId !== 'click-target-size';
      });
      var stats = rs().statsFor(findings);

      var vpLabels = scan.viewports
        .map(function (id) {
          return config.viewportOf(id).label;
        })
        .join('、');
      var checkLabels = scan.checks.map(ui.checkTypeLabel).join('、');

      var headBanners = '';
      if (scan.status === 'failed') {
        headBanners += ui.banner(
          'danger',
          ui.escapeHtml(scan.failureReason || '扫描失败。') + ' 可返回新建审查后重试。',
          'alert'
        );
      }
      if (scan.status === 'partial') {
        headBanners += ui.banner('warn', ui.escapeHtml(scan.partialReason || '部分检查项未完成，结果仅覆盖已完成范围。'), 'alert');
      }
      if (scan.status === 'completed' && stats.total === 0) {
        headBanners += ui.banner(
          'info',
          scan.noIssueNote || '本次已运行的规则未发现问题；这不代表页面绝对没有缺陷。',
          'info'
        );
      }

      var strip =
        '<div class="stat-strip">' +
        '<span class="stat">问题总数 <strong>' + stats.total + '</strong></span>' +
        '<span class="stat">严重 <strong>' + (stats.bySeverity.critical || 0) + '</strong></span>' +
        '<span class="stat">高 <strong>' + (stats.bySeverity.high || 0) + '</strong></span>' +
        '<span class="stat">中 <strong>' + (stats.bySeverity.medium || 0) + '</strong></span>' +
        '<span class="stat">低 <strong>' + (stats.bySeverity.low || 0) + '</strong></span>' +
        '<span class="stat">桌面问题 <strong>' + (stats.byViewportGroup.desktop || 0) + '</strong></span>' +
        '<span class="stat">手机问题 <strong>' + (stats.byViewportGroup.mobile || 0) + '</strong></span>' +
        (config.DEMO_MODE ? '<span class="stat">已验证通过 <strong>' + (stats.verified.passed || 0) + '</strong></span>' : '') +
        '</div>';

      var filtersHtml =
        '<div class="report-filters">' +
        '<select class="select" id="filter-severity" aria-label="按严重程度筛选">' +
        '<option value="">全部严重程度</option>' +
        '<option value="critical">严重</option><option value="high">高</option>' +
        '<option value="medium">中</option><option value="low">低</option>' +
        '</select>' +
        '<select class="select" id="filter-type" aria-label="按问题类型筛选">' +
        '<option value="">全部类型</option>' +
        config.CHECK_TYPES.map(function (ct) {
          return '<option value="' + ct.id + '">' + ui.escapeHtml(ct.label) + '</option>';
        }).join('') +
        '</select>' +
        '<select class="select" id="filter-viewport" aria-label="按视口筛选">' +
        '<option value="">全部视口</option>' +
        '<option value="desktop">桌面视口</option><option value="mobile">手机视口</option>' +
        '</select>' +
        '<select class="select" id="filter-viewed" aria-label="按查看状态筛选">' +
        '<option value="">全部状态</option><option value="seen">已查看</option><option value="unseen">未查看</option>' +
        '</select>' +
        '<span class="filter-count" id="filter-count"></span>' +
        '</div>';

      var detailPlaceholder =
        '<div class="panel"><div class="panel-body">' +
        ui.emptyState({
          icon: 'eye',
          title: '选择一个问题查看详情',
          text: '问题详情包含证据摘要、触发条件、可能影响与建议方向。'
        }) +
        '</div></div>';

      root.innerHTML =
        '<div class="page">' +
        '<div class="page-header"><div>' +
        '<div class="row" style="gap:8px"><h1 class="page-title">' + ui.escapeHtml(scan.name) + '</h1>' +
        ui.demoTag() +
        '</div>' +
        '<p class="page-sub mono" style="font-size:12px">' + ui.escapeHtml(scan.url) + '</p>' +
        '<div class="report-head-info">' +
        ui.scanStatusBadge(scan.status) +
        '<span>时间：<span class="mono">' + ui.fmtDateTime(scan.createdAt) + '</span></span>' +
        '<span>视口：<span class="mono">' + ui.escapeHtml(vpLabels) + '</span></span>' +
        '<span>检查项：' + ui.escapeHtml(checkLabels) + '</span>' +
        '</div>' +
        '</div>' +
        '<div class="page-actions">' +
        '<a class="btn btn--ghost" href="#/history">返回历史</a>' +
        '<a class="btn btn--primary" href="#/scan/new">' + ui.icon('plus') + '新建审查</a>' +
        '</div></div>' +
        headBanners +
        (!config.DEMO_MODE ? realEvidence(scan) : '') +
        strip +
        '<div class="report-grid">' +
        '<div class="panel">' +
        filtersHtml +
        '<div class="panel-body panel-body--flush"><ul class="finding-list" id="finding-list"></ul></div>' +
        '</div>' +
        '<aside class="report-detail" id="report-detail">' + detailPlaceholder + '</aside>' +
        '</div>' +
        '</div>';

      bindReport(root, scan, findings);
    }
  };

  function accessibilityCoverage(scan) {
    var pending = (scan.accessibility || []).map(function (result) {
      return (result.incomplete || []).map(function (rule) {
        return '<li>' + ui.escapeHtml(config.viewportOf(result.viewport).label) + ' · ' +
          ui.escapeHtml(rule.help || rule.id) +
          (rule.nodes || []).map(function (node) {
            return '<p class="mono axe-review-target">' + ui.escapeHtml(JSON.stringify(node.target)) + '</p>';
          }).join('') + '</li>';
      }).join('');
    }).join('');
    return pending ? '<details><summary>查看待人工复核项</summary><ul>' + pending + '</ul></details>' : '';
  }

  function realEvidence(scan) {
    var warnings = (scan.warnings || []).map(function (w) { return '<li>' + ui.escapeHtml(w) + '</li>'; }).join('');
    var shots = (scan.screenshots || []).filter(function (s) { return s.scrollY === 0 && (!s.sampleScope || s.sampleScope.kind === 'root'); }).map(function (s) {
      return '<figure class="evidence-shot"><a href="' + ui.escapeHtml(s.url) + '" target="_blank" rel="noopener"><img loading="lazy" src="' + ui.escapeHtml(s.url) + '" alt="' + ui.escapeHtml(s.viewport) + ' 视口初始页面截图"></a><figcaption>' + ui.escapeHtml(s.viewport) + ' · 顶部采样</figcaption></figure>';
    }).join('');
    return '<section class="panel"><div class="panel-head"><h2 class="panel-title">采样证据与覆盖说明</h2><a class="btn btn--ghost btn--sm" href="/api/scans/' + encodeURIComponent(scan.id) + '/report" target="_blank" rel="noopener">打开 JSON 报告</a></div><div class="panel-body">' +
      '<p class="detail-text">已完成 ' + (scan.coverage || []).filter(function (c) { return c.sampled !== false; }).length + ' 次页面采样；没有发现问题不代表页面完全正确。</p>' +
      (warnings ? '<ul class="coverage-notes">' + warnings + '</ul>' : '') +
      accessibilityCoverage(scan) +
      (shots ? '<details class="screenshot-disclosure"><summary>查看真实页面截图（' + (scan.screenshots || []).filter(function (s) { return s.scrollY === 0 && (!s.sampleScope || s.sampleScope.kind === 'root'); }).length + ' 个视口）</summary><div class="evidence-gallery">' + shots + '</div></details>' : '') +
      '</div></section>';
  }

  function bindReport(root, scan, findings) {
    var filterState = { severity: '', type: '', viewport: '', viewed: '' };
    var selectedId = null;

    var listEl = ui.$('#finding-list', root);
    var detailEl = ui.$('#report-detail', root);
    var countEl = ui.$('#filter-count', root);

    var visible = function () {
      var list = findings.filter(function (f) {
        if (filterState.severity && f.severity !== filterState.severity) {
          return false;
        }
        if (filterState.type && f.type !== filterState.type) {
          return false;
        }
        if (filterState.viewport) {
          var group = f.viewport && String(f.viewport.id).indexOf('mobile') === 0 ? 'mobile' : 'desktop';
          if (group !== filterState.viewport) {
            return false;
          }
        }
        if (filterState.viewed) {
          var st = CodePilot.store.findingState(f.id);
          if (filterState.viewed === 'seen' && !st.viewed) {
            return false;
          }
          if (filterState.viewed === 'unseen' && st.viewed) {
            return false;
          }
        }
        return true;
      });
      list.sort(function (a, b) {
        var wa = rs().severityWeight(a.severity);
        var wb = rs().severityWeight(b.severity);
        return wa - wb;
      });
      return list;
    };

    var statusTextOf = function (finding) {
      var st = CodePilot.store.findingState(finding.id);
      if (st.verification) {
        return '验证' + { passed: '通过', failed: '失败', unverified: '未验证' }[st.verification.status];
      }
      if (st.fixState === 'accepted') {
        return '已接受修复';
      }
      if (st.fixState === 'rejected') {
        return '已拒绝修复';
      }
      if (st.fixState === 'ready') {
        return '已生成修复建议';
      }
      return st.viewed ? '已查看' : '待处理';
    };

    var rowHtml = function (f) {
      var st = CodePilot.store.findingState(f.id);
      return (
        '<li><button type="button" class="finding-row" data-finding-id="' +
        ui.escapeHtml(f.id) +
        '" aria-selected="' +
        (selectedId === f.id) +
        '">' +
        '<div class="finding-row-main">' +
        '<span class="finding-title">' + ui.escapeHtml(f.title) + '</span>' +
        '<span class="finding-subline">' +
        ui.typeChip(f.type) +
        ui.viewportChip(f.viewport) +
        (f.selector ? '<span class="mono">' + ui.escapeHtml(f.selector) + '</span>' : '') +
        '</span>' +
        '</div>' +
        '<div class="finding-side">' +
        ui.sevBadge(f.severity) +
        '<span class="muted" style="font-size:11px">' + ui.escapeHtml(statusTextOf(f)) + '</span>' +
        '</div>' +
        '</button></li>'
      );
    };

    var paintList = function () {
      var list = visible();
      countEl.textContent = '显示 ' + list.length + ' / ' + findings.length + ' 个问题';
      if (!list.length) {
        listEl.innerHTML =
          '<li>' +
          ui.emptyState({
            icon: 'eye',
            title: '没有匹配的问题',
            text: findings.length
              ? '试试调整筛选条件。'
              : scan.status === 'failed'
              ? '本次扫描失败，未生成问题列表。可返回新建审查后重试。'
              : '本次已运行规则未发现问题。'
          }) +
          '</li>';
        return;
      }
      listEl.innerHTML = list.map(rowHtml).join('');
    };

    var detailHtml = function (f) {
      var st = CodePilot.store.findingState(f.id);
      var conf = Math.round((f.evidence && f.evidence.confidence ? f.evidence.confidence : 0.5) * 100);
      return (
        '<div class="panel">' +
        '<div class="detail-head">' +
        '<div class="detail-meta">' + ui.sevBadge(f.severity) + ui.typeChip(f.type) + ui.viewportChip(f.viewport) + '</div>' +
        '<h2 class="detail-title">' + ui.escapeHtml(f.title) + '</h2>' +
        '<div class="detail-meta">' +
        (f.selector ? '<details class="selector-disclosure"><summary>元素定位：' + ui.escapeHtml(f.selector.split(' > ').pop()) + '</summary><code class="mono">' + ui.escapeHtml(f.selector) + '</code><button type="button" class="btn btn--ghost btn--sm" data-action="copy-selector">复制完整选择器</button></details>' : '') +
        '<span class="muted" style="font-size:11px">状态：' + ui.escapeHtml(statusTextOf(f)) + '</span>' +
        '</div>' +
        '</div>' +
        '<div class="detail-section"><h4>证据摘要</h4><div class="detail-evidence">' + ui.escapeHtml(f.evidence.summary) + '</div></div>' +
        (f.source === 'axe-core' ? '<div class="detail-section"><h4>无障碍规则证据</h4><p class="mono">' + ui.escapeHtml(f.evidence.axeRuleId) + '</p><pre class="mono axe-review-target">' + ui.escapeHtml(f.evidence.html || '') + '</pre><p class="detail-text">基于 axe-core 规则检查 DOM、语义与样式；屏幕外元素可能不在当前截图中。请结合元素定位和实际交互复核。</p></div>' : '') +
        (f.relatedRuleHits && f.relatedRuleHits.length ? '<div class="detail-section"><details><summary>展开关联规则与采样证据（' + f.relatedRuleHits.length + ' 条）</summary>' +
          '<p class="detail-text">每条证据保留自己的等级；疑似证据不会因归并升级。</p>' +
          f.relatedRuleHits.map(function (hit) {
            var evidence = hit.evidence || {};
            var level = {confirmed:'已确认', suspected:'疑似', rejected:'已排除'}[hit.reliability] || '未知';
            return '<details><summary>' + ui.escapeHtml(hit.ruleId) + ' · ' + level + ' · ' + ui.escapeHtml(hit.sampleId || '') + '</summary>' +
              '<p class="detail-text">' + ui.escapeHtml(evidence.summary || '') + '</p>' +
              '<pre class="mono">' + ui.escapeHtml(JSON.stringify(evidence.measured || {}, null, 2)) + '</pre>' +
              (evidence.screenshot ? '<a href="' + ui.escapeHtml(evidence.screenshot) + '" target="_blank" rel="noopener">查看该条证据截图</a>' : '') + '</details>';
          }).join('') + '</details></div>' : '') +
        '<div class="detail-section"><h4>触发条件</h4><p class="detail-text">' + ui.escapeHtml(f.evidence.trigger) + '</p></div>' +
        (f.relatedEvidence ? '<div class="detail-section"><h4>跨屏幕比较</h4><p class="detail-text">' + ui.escapeHtml(f.relatedEvidence.summary) + '</p></div>' : '') +
        (f.evidence.impact !== f.evidence.summary ? '<div class="detail-section"><h4>可能影响</h4><p class="detail-text">' + ui.escapeHtml(f.evidence.impact) + '</p></div>' : '') +
        (config.DEMO_MODE ? '<div class="detail-section"><h4>规则评分（非正确率或概率）</h4>' +
        '<div class="confidence"><span>低</span><div class="confidence-track"><span style="width:' + conf + '%"></span></div><span>高</span><span class="mono" style="font-size:11px">' + conf + '%</span></div>' +
        '</div>' : '<div class="detail-section"><h4>如何判断这条结果</h4><p class="detail-text">' +
          (f.source === 'axe-core' ? '这是无障碍规则的自动检测结果。修复后请重新扫描，并人工验证键盘和读屏体验；此结果不用于判断页面是否由 AI 生成。' : f.heuristic ? '这是根据遮挡采样或跨视口比较得到的线索。请先看截图，确认是不是页面有意安排的效果。' : '根据元素位置和宽度测量得到。请对照截图确认，排除有意滚动或裁切的内容。') + '</p></div>') +
        '<div class="detail-section"><h4>建议方向</h4><p class="detail-text">' + ui.escapeHtml(f.suggestion) + '</p></div>' +
        '<div class="detail-actions">' +
        (config.DEMO_MODE ? '<a class="btn btn--primary" href="#/fix?f=' + encodeURIComponent(f.id) + '">' + ui.icon('wrench') + '查看修复建议</a>' :
          (f.evidence.screenshot ? '<a class="btn btn--primary" href="' + ui.escapeHtml(f.evidence.screenshot) + '" target="_blank" rel="noopener">' + ui.icon('external') + '打开采样截图</a>' : '')) +
        (!st.viewed
          ? '<button class="btn btn--ghost" type="button" data-action="mark-viewed">' + ui.icon('eye') + '标记已查看</button>'
          : '') +
        '<span class="muted" style="align-self:center">来源：' + (config.DEMO_MODE ? '演示数据' : 'Playwright 几何采样' + (f.heuristic ? ' · 启发式线索' : '')) + '</span>' +
        '</div>' +
        '</div>'
      );
    };

    var paintDetail = function () {
      if (!selectedId) {
        detailEl.innerHTML =
          '<div class="panel"><div class="panel-body">' +
          ui.emptyState({ icon: 'eye', title: '选择一个问题查看详情', text: '问题详情包含证据摘要、触发条件、可能影响与建议方向。' }) +
          '</div></div>';
        return;
      }
      var f = null;
      for (var i = 0; i < findings.length; i++) {
        if (findings[i].id === selectedId) {
          f = findings[i];
          break;
        }
      }
      if (!f) {
        selectedId = null;
        paintDetail();
        return;
      }
      detailEl.innerHTML = detailHtml(f);
    };

    var selectFinding = function (id) {
      selectedId = id;
      var st = CodePilot.store.findingState(id);
      st.viewed = true;
      paintList();
      paintDetail();
    };

    listEl.addEventListener('click', function (event) {
      var row = event.target.closest('[data-finding-id]');
      if (!row) {
        return;
      }
      selectFinding(row.getAttribute('data-finding-id'));
    });

    detailEl.addEventListener('click', function (event) {
      if (event.target.closest('[data-action="copy-selector"]')) {
        var current = findings.find(function (f) { return f.id === selectedId; });
        if (current) navigator.clipboard.writeText(current.selector).then(function () {
          ui.toast('选择器已复制', 'ok');
        }).catch(function () { ui.toast('复制失败，请展开后手动选择复制', 'warn'); });
        return;
      }
      var markBtn = event.target.closest('[data-action="mark-viewed"]');
      if (markBtn && selectedId) {
        CodePilot.store.findingState(selectedId).viewed = true;
        ui.toast('已标记为已查看（仅界面状态）。', 'ok');
        paintList();
        paintDetail();
      }
    });

    var filterIds = ['filter-severity', 'filter-type', 'filter-viewport', 'filter-viewed'];
    filterIds.forEach(function (id) {
      var el = ui.$('#' + id, root);
      el.addEventListener('change', function () {
        filterState.severity = ui.$('#filter-severity', root).value;
        filterState.type = ui.$('#filter-type', root).value;
        filterState.viewport = ui.$('#filter-viewport', root).value;
        filterState.viewed = ui.$('#filter-viewed', root).value;
        var list = visible();
        if (selectedId && !list.some(function (f) { return f.id === selectedId; })) {
          selectedId = list.length ? list[0].id : null;
        }
        paintList();
        paintDetail();
      });
    });

    // 初始
    var initial = visible();
    paintList();
    if (initial.length) {
      selectFinding(initial[0].id);
    } else {
      paintDetail();
    }
  }
})(window);
