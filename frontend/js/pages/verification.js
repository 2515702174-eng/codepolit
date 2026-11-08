/* CodePilot Frontend Inspector — 验证结果 Verification */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  var STATUS_LABEL = { passed: '通过', failed: '失败', unverified: '未验证' };

  pages.verification = {
    title: '验证结果',
    render: function (root) {
      var scan = CodePilot.store.getCurrentScan();
      if (!scan) {
        root.innerHTML =
          '<div class="page">' +
          (config.DEMO_MODE ? ui.banner('warn', config.COPY.demoBanner, 'info') : '') +
          '<div class="panel"><div class="panel-body">' +
          ui.emptyState({
            icon: 'shield',
            title: '还没有验证结果',
            text: '先在修复工作台接受候选修复并运行验证，验证结果会在这里展示。',
            actions: [
              { label: '查看审查报告', href: '#/report', primary: true, icon: 'doc' },
              { label: '开始一次审查', href: '#/scan/new', icon: 'plus' }
            ]
          }) +
          '</div></div></div>';
        return;
      }

      var params = new URLSearchParams(location.hash.split('?')[1] || '');
      var focusId = params.get('f');
      var findings = CodePilot.store.getFindings(scan.id);

      root.innerHTML =
        '<div class="page">' +
        ui.banner('warn', config.COPY.verifyDemoBanner, 'info') +
        '<div class="page-header"><div>' +
        '<h1 class="page-title">验证结果</h1>' +
        '<p class="page-sub">' + ui.escapeHtml(scan.name) + ' · 修复候选与回归情况（演示数据）</p>' +
        '</div>' +
        '<div class="page-actions">' +
        '<a class="btn btn--ghost" href="#/report">返回报告</a>' +
        '<a class="btn btn--ghost" href="#/fix' +
        (focusId ? '?f=' + encodeURIComponent(focusId) : '') + '">修复工作台</a>' +
        '</div></div>' +
        '<div class="panel"><div class="panel-head"><h2 class="panel-title">状态说明</h2><span class="section-note">三态严格区分，不只靠颜色</span></div>' +
        '<div class="panel-body"><div class="legend">' +
        ui.verifBadge('passed') + '<span>指定模拟测试验证通过</span>' +
        ui.verifBadge('failed') + '<span>测试失败或引入回归问题</span>' +
        ui.verifBadge('unverified') + '<span>尚未运行验证，状态未知</span>' +
        '</div></div></div>' +
        '<div class="verify-layout" id="verify-layout"></div>' +
        '</div>';

      paintVerify(root, scan, findings, focusId);

      // 绑定一次（布局元素在本次 render 内稳定，重绘只替换其内部 HTML）
      var layout = ui.$('#verify-layout', root);
      layout.addEventListener('click', function (event) {
        var btn = event.target.closest('[data-verify-finding]');
        if (!btn) {
          return;
        }
        var findingId = btn.getAttribute('data-verify-finding');
        var finding = null;
        findings.forEach(function (f) {
          if (f.id === findingId) {
            finding = f;
          }
        });
        if (!finding) {
          return;
        }
        var st = CodePilot.store.findingState(findingId);
        if (st.verifyState === 'running') {
          return;
        }
        st.verifyState = 'running';
        paintVerify(root, scan, findings, focusId);
        CodePilot.fixService
          .verifyFix(finding, st.fix || { id: 'fix-' + findingId })
          .then(function (record) {
            CodePilot.fixService.setVerification(findingId, record);
            ui.toast('验证完成：' + STATUS_LABEL[record.status] + '（演示数据）。', record.status === 'passed' ? 'ok' : record.status === 'failed' ? 'err' : 'warn');
            paintVerify(root, scan, findings, focusId);
          })
          .catch(function (err) {
            CodePilot.store.findingState(findingId).verifyState = 'none';
            ui.toast((err && err.message) || '验证失败（演示）。', 'err');
            paintVerify(root, scan, findings, focusId);
          });
      });
    }
  };

  function paintVerify(root, scan, findings, focusId) {
    var layout = ui.$('#verify-layout', root);
    if (!layout) {
      return;
    }
    var mock = CodePilot.mockData;

    var records = findings
      .map(function (f) {
        var st = CodePilot.store.findingState(f.id);
        var rec = st.verification;
        if (!rec) {
          // 演示预置：为样例扫描提供少量预设验证结果（仅展示，不写入状态）
          var preset = mock.verificationByFinding[f.id];
          if (preset) {
            rec = preset;
          }
        }
        if (!rec && st.fixState === 'accepted') {
          rec = {
            id: 'ver-' + f.id,
            findingId: f.id,
            fixId: 'fix-' + f.id,
            status: 'unverified',
            beforeSummary: '修复前：' + f.title + '（问题存在）。',
            afterSummary: '尚未运行验证：目标问题状态未知。',
            regressions: [],
            testedViewports: [],
            testedAt: null,
            scope: '演示数据：尚未验证'
          };
        }
        return { finding: f, record: rec };
      })
      .filter(function (x) {
        return x.record;
      });

    // 聚焦项优先，其次按严重程度
    var order = CodePilot.reportService.SEVERITY_ORDER;
    records.sort(function (a, b) {
      if (focusId && a.finding.id === focusId) {
        return -1;
      }
      if (focusId && b.finding.id === focusId) {
        return 1;
      }
      return order.indexOf(a.finding.severity) - order.indexOf(b.finding.severity);
    });

    if (!records.length) {
      layout.innerHTML =
        '<div class="panel"><div class="panel-body">' +
        ui.emptyState({
          icon: 'shield',
          title: '尚无修复验证',
          text: '该扫描还没有候选修复的验证记录。先到修复工作台生成建议并运行验证。',
          actions: [{ label: '前往修复工作台', href: '#/report', primary: true, icon: 'wrench' }]
        }) +
        '</div></div>';
      return;
    }

    layout.innerHTML = records
      .map(function (item) {
        return cardHtml(item, mock);
      })
      .join('');
  }

  function cardHtml(item, mock) {
    var f = item.finding;
    var v = item.record;
    var statusNote = {
      passed: '指定模拟测试验证通过',
      failed: '模拟测试失败',
      unverified: '尚未运行验证'
    }[v.status] || v.status;

    var regressionsHtml =
      v.regressions && v.regressions.length
        ? '<ul class="regression-list">' +
          v.regressions
            .map(function (r) {
              return (
                '<li>' + ui.icon('alert') +
                '<span>回归：' + ui.escapeHtml(r.title) +
                (r.severity ? '（' + ui.escapeHtml(ui.severityLabel(r.severity)) + '）' : '') +
                (r.note ? ' — ' + ui.escapeHtml(r.note) : '') +
                '</span></li>'
              );
            })
            .join('') +
          '</ul>'
        : '<p class="detail-text">未观察到新增回归问题（演示数据）。</p>';

    var vps = (v.testedViewports || [])
      .map(function (id) {
        return ui.viewportChip(mock.viewportOf(id));
      })
      .join('');
    var metaItems = [];
    if (vps) {
      metaItems.push('测试视口：' + vps);
    }
    if (v.testedAt) {
      metaItems.push('验证时间：<span class="mono">' + ui.fmtDateTime(v.testedAt) + '</span>');
    }
    metaItems.push('范围：' + ui.escapeHtml(v.scope || '演示数据'));

    var running = CodePilot.store.findingState(f.id).verifyState === 'running';

    return (
      '<div class="panel verify-card" id="verify-card-' + ui.escapeHtml(f.id) + '">' +
      '<div class="verify-card-head">' +
      '<div>' +
      '<div class="detail-meta">' + ui.sevBadge(f.severity) + ui.typeChip(f.type) + ui.viewportChip(f.viewport) + '</div>' +
      '<h2 class="verify-title">' + ui.escapeHtml(f.title) + '</h2>' +
      '</div>' +
      ui.verifBadge(v.status) +
      '</div>' +
      (v.status === 'unverified'
        ? ui.banner('warn', '「未验证」：尚未运行验证，不能用成功样式表达。', 'clock')
        : '') +
      '<div class="compare-grid">' +
      '<div class="compare-cell"><h5>修复前</h5><p>' + ui.escapeHtml(v.beforeSummary) + '</p></div>' +
      '<div class="compare-cell"><h5>修复后</h5><p>' + ui.escapeHtml(v.afterSummary || '—') + '</p></div>' +
      '</div>' +
      regressionsHtml +
      '<div class="verify-meta">' +
      metaItems
        .map(function (x) {
          return '<span>' + x + '</span>';
        })
        .join('') +
      '</div>' +
      '<div class="btn-row">' +
      '<button class="btn btn--ghost btn--sm" type="button" data-verify-finding="' + ui.escapeHtml(f.id) + '"' +
      (running ? ' disabled' : '') + '>' +
      (running ? '<span class="spinner"></span>验证中…' : ui.icon('refresh') + (v.status === 'unverified' ? '运行验证' : '重新运行验证')) +
      '</button>' +
      '<a class="btn btn--ghost btn--sm" href="#/fix?f=' + encodeURIComponent(f.id) + '">修复工作台</a>' +
      '<span class="muted" style="font-size:11px;align-self:center">状态：' + ui.escapeHtml(statusNote) + '</span>' +
      '</div>' +
      '</div>'
    );
  }
})(window);
