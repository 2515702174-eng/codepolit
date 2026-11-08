/* CodePilot Frontend Inspector — 修复工作台 Fix Review */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement('textarea');
        ta.value = text;
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
        resolve();
      } catch (e) {
        reject(e);
      }
    });
  }

  pages.fixReview = {
    title: '修复工作台',
    render: function (root) {
      var scan = CodePilot.store.getCurrentScan();
      var findings = scan ? CodePilot.store.getFindings(scan.id) : [];
      var params = new URLSearchParams(location.hash.split('?')[1] || '');
      var findingId = params.get('f');
      var finding = null;
      findings.forEach(function (f) {
        if (f.id === findingId) {
          finding = f;
        }
      });

      var demoBanner = config.DEMO_MODE
        ? ui.banner('warn', config.COPY.fixDemoBanner, 'info')
        : '';

      if (!scan || !finding) {
        root.innerHTML =
          '<div class="page">' +
          demoBanner +
          '<div class="panel"><div class="panel-body">' +
          ui.emptyState({
            icon: 'wrench',
            title: '没有可修复的问题',
            text: '请先运行一次审查并选择问题，再查看修复建议。',
            actions: [
              { label: '查看审查报告', href: '#/report', primary: true, icon: 'doc' },
              { label: '开始一次审查', href: '#/scan/new', icon: 'plus' }
            ]
          }) +
          '</div></div></div>';
        return;
      }

      root.innerHTML =
        '<div class="page">' +
        demoBanner +
        '<div class="fix-layout">' +
        '<div class="fix-left">' +
        '<div class="panel">' +
        '<div class="detail-head">' +
        '<div class="detail-meta">' + ui.sevBadge(finding.severity) + ui.typeChip(finding.type) + ui.viewportChip(finding.viewport) + '</div>' +
        '<h1 class="detail-title">' + ui.escapeHtml(finding.title) + '</h1>' +
        '<div class="detail-meta">' +
        (finding.selector ? '<span class="pill mono">' + ui.escapeHtml(finding.selector) + '</span>' : '') +
        '<span class="muted" style="font-size:11px">' + ui.escapeHtml(finding.url) + '</span>' +
        '</div>' +
        '</div>' +
        '<div class="detail-section"><h4>证据摘要</h4><div class="detail-evidence">' + ui.escapeHtml(finding.evidence.summary) + '</div></div>' +
        '<div class="detail-section"><h4>建议方向</h4><p class="detail-text">' + ui.escapeHtml(finding.suggestion) + '</p></div>' +
        '<div class="detail-section"><h4>当前状态</h4><p class="detail-text" id="fix-status-text"></p></div>' +
        '</div>' +
        '<a class="btn btn--ghost" href="#/report">' + ui.icon('arrowLeft') + '返回报告</a>' +
        '</div>' +
        '<div class="fix-right" id="fix-right"></div>' +
        '</div>' +
        '</div>';

      bindFix(root, finding);
    }
  };

  function bindFix(root, finding) {
    var rightEl = ui.$('#fix-right', root);
    var statusEl = ui.$('#fix-status-text', root);
    var forceFail = false; // 演示：模拟生成失败
    var generating = false;

    var st = function () {
      return CodePilot.store.findingState(finding.id);
    };

    var statusText = function () {
      var s = st();
      if (s.verifyState === 'running') {
        return '正在运行验证…';
      }
      if (s.verification) {
        return '已有验证结果：“' + { passed: '通过', failed: '失败', unverified: '未验证' }[s.verification.status] + '”（演示数据）';
      }
      var map = {
        none: '尚未生成修复建议。',
        generating: '正在生成修复建议（演示）…',
        failed: '修复建议生成失败（演示），可重试。',
        ready: '建议已生成：接受或拒绝后运行验证。',
        accepted: '已接受建议（演示状态）：未修改任何真实代码，可运行验证。',
        rejected: '已拒绝建议：目标问题保持原状。'
      };
      return map[s.fixState] || map.none;
    };

    var verificationHtml = function () {
      var v = st().verification;
      if (!v) {
        return '';
      }
      return (
        '<div class="panel"><div class="panel-head"><h2 class="panel-title">最新验证结果</h2>' +
        ui.verifBadge(v.status) +
        '</div><div class="panel-body">' +
        '<div class="stack" style="gap:8px">' +
        '<p class="detail-text">修复前：' + ui.escapeHtml(v.beforeSummary) + '</p>' +
        '<p class="detail-text">修复后：' + ui.escapeHtml(v.afterSummary) + '</p>' +
        (v.regressions && v.regressions.length
          ? '<ul class="regression-list"><li>' + ui.icon('alert') + '引入 ' + v.regressions.length + ' 个回归问题（演示）</li></ul>'
          : '') +
        '<div><a class="btn btn--ghost btn--sm" href="#/verification?f=' + encodeURIComponent(finding.id) + '">查看完整验证结果</a></div>' +
        '</div></div></div>'
      );
    };

    var aiBlockHtml = function (fix) {
      var paras = String(fix.explanation || '')
        .split(/\n{2,}/)
        .filter(function (p) {
          return p.trim();
        })
        .map(function (p) {
          return '<p class="ai-explain">' + ui.escapeHtml(p.trim()) + '</p>';
        })
        .join('');
      return (
        '<div class="ai-block">' +
        '<div class="ai-block-head">' + ui.icon('sparkle') + 'AI 修复建议 · 演示生成</div>' +
        '<div class="ai-block-body">' + paras + '</div>' +
        '</div>'
      );
    };

    var risksHtml = function (fix) {
      if (!fix.risks || !fix.risks.length) {
        return '';
      }
      return (
        '<div class="panel"><div class="panel-head"><h2 class="panel-title">影响范围与风险</h2></div>' +
        '<div class="panel-body"><ul class="fix-risk-list">' +
        fix.risks
          .map(function (r) {
            return '<li>' + ui.icon('alert') + '<span>' + ui.escapeHtml(r) + '</span></li>';
          })
          .join('') +
        '</ul></div></div>'
      );
    };

    var actionsHtml = function (fix) {
      var s = st();
      var busy = s.verifyState === 'running';
      var disabledAttr = busy ? ' disabled' : '';
      var acceptCls = s.fixState === 'accepted' ? ' btn--primary' : ' btn--primary';
      return (
        '<div class="panel"><div class="fix-actions">' +
        '<button class="btn' + acceptCls + '" type="button" data-action="accept"' + (s.fixState === 'accepted' ? ' disabled' : '') + '>' +
        ui.icon('check') + '接受建议</button>' +
        '<button class="btn btn--danger" type="button" data-action="reject"' + disabledAttr + '>' +
        ui.icon('x') + '拒绝建议</button>' +
        '<button class="btn btn--ghost" type="button" data-action="copy">' + ui.icon('copy') + '复制补丁</button>' +
        '<button class="btn btn--ghost" type="button" data-action="verify"' + disabledAttr + '>' +
        (busy ? '<span class="spinner"></span>' : ui.icon('play')) +
        (busy ? '验证中…' : '运行验证') +
        '</button>' +
        '</div>' +
        '<p class="fix-state-note">动作仅更新界面状态（演示）；“通过”指指定模拟测试验证通过，不代表页面绝对无缺陷。</p></div>'
      );
    };

    var generatePanelHtml = function () {
      return (
        '<div class="panel"><div class="fix-generate-panel">' +
        '<span class="empty-icon">' + ui.icon('sparkle') + '</span>' +
        '<p class="empty-title">生成候选修复建议</p>' +
        '<p class="empty-text">基于该问题的证据与建议方向，演示版生成一条候选修复（含代码差异）。</p>' +
        '<label class="checkbox" style="margin-top:8px;max-width:340px;text-align:left">' +
        '<input type="checkbox" id="force-fail"' + (forceFail ? ' checked' : '') + '>' +
        '<span class="checkbox-body"><span class="checkbox-title">模拟生成失败（演示）</span>' +
        '<span class="checkbox-desc">用于查看“生成失败”状态，不影响正常流程。</span></span>' +
        '</label>' +
        '<button class="btn btn--ai" type="button" data-action="generate">' + ui.icon('sparkle') + '生成修复建议</button>' +
        '</div></div>'
      );
    };

    var failedPanelHtml = function () {
      return (
        '<div class="panel"><div class="panel-body">' +
        ui.banner('danger', (st().fixError || '修复建议生成失败（演示）。') + ' 可以重试或关闭模拟失败后重新生成。', 'alert') +
        '<div class="btn-row" style="margin-top:12px">' +
        '<button class="btn btn--ai" type="button" data-action="generate">' + ui.icon('refresh') + '重新生成</button>' +
        '</div></div></div>'
      );
    };

    var readyPanelHtml = function (fix) {
      return (
        aiBlockHtml(fix) +
        '<div class="panel"><div class="panel-head"><h2 class="panel-title">候选代码差异</h2>' +
        '<span class="section-note">仅演示，不会应用到源码</span></div>' +
        '<div class="panel-body">' + ui.diffHtml(fix) + '</div></div>' +
        risksHtml(fix) +
        actionsHtml(fix) +
        verificationHtml()
      );
    };

    var paint = function () {
      statusEl.textContent = statusText();
      var s = st();
      if (s.fixState === 'none') {
        rightEl.innerHTML = generatePanelHtml();
      } else if (s.fixState === 'generating') {
        rightEl.innerHTML =
          '<div class="panel"><div class="panel-body">' +
          ui.banner('info', '正在生成修复建议（演示）…', 'sparkle') +
          '<div class="ai-block" style="margin-top:12px"><div class="ai-block-body">' +
          '<div class="skeleton skeleton-line w-70"></div>' +
          '<div class="skeleton skeleton-line w-90"></div>' +
          '<div class="skeleton skeleton-line w-40"></div></div></div>' +
          '</div></div>';
      } else if (s.fixState === 'failed') {
        rightEl.innerHTML = failedPanelHtml();
      } else {
        rightEl.innerHTML = readyPanelHtml(s.fix);
      }
    };

    var generate = function () {
      if (generating) {
        return;
      }
      generating = true;
      var s = st();
      s.fixState = 'generating';
      paint();
      CodePilot.fixService
        .suggestFix(finding, { forceFail: forceFail })
        .then(function (fix) {
          CodePilot.fixService.setFix(finding.id, fix, 'ready');
          generating = false;
          ui.toast('已生成修复建议（演示内容）。', 'ok');
          paint();
        })
        .catch(function (err) {
          generating = false;
          var s2 = st();
          s2.fixState = 'failed';
          s2.fixError = err && err.message ? err.message : '生成失败（演示）。';
          ui.toast(s2.fixError, 'err');
          paint();
        });
    };

    var accept = function () {
      CodePilot.fixService.setFixState(finding.id, 'accepted');
      ui.toast('已接受建议（演示状态：未修改任何真实代码）。', 'ok');
      paint();
    };

    var reject = function () {
      CodePilot.fixService.setFixState(finding.id, 'rejected');
      ui.toast('已拒绝建议（问题保持原状）。', 'warn');
      paint();
    };

    var copyPatch = function () {
      var s = st();
      var text = CodePilot.fixService.patchText(s.fix);
      if (!text) {
        ui.toast('暂无可复制的补丁。', 'warn');
        return;
      }
      copyText(text)
        .then(function () {
          ui.toast('候选补丁已复制到剪贴板（演示内容）。', 'ok');
        })
        .catch(function () {
          ui.toast('复制失败，请手动选择补丁内容。', 'err');
        });
    };

    var runVerify = function () {
      var s = st();
      if (s.verifyState === 'running') {
        return;
      }
      s.verifyState = 'running';
      paint();
      var fix = s.fix || { id: 'fix-' + finding.id };
      CodePilot.fixService
        .verifyFix(finding, fix)
        .then(function (record) {
          CodePilot.fixService.setVerification(finding.id, record);
          ui.toast(
            '验证完成：' + { passed: '通过', failed: '失败', unverified: '未验证' }[record.status] + '（演示数据）。',
            record.status === 'passed' ? 'ok' : record.status === 'failed' ? 'err' : 'warn'
          );
          paint();
        })
        .catch(function (err) {
          CodePilot.store.findingState(finding.id).verifyState = 'none';
          ui.toast((err && err.message) || '验证失败（演示）。', 'err');
          paint();
        });
    };

    rightEl.addEventListener('change', function (event) {
      if (event.target && event.target.id === 'force-fail') {
        forceFail = event.target.checked;
      }
    });

    rightEl.addEventListener('click', function (event) {
      var btn = event.target.closest('[data-action]');
      if (!btn) {
        return;
      }
      var action = btn.getAttribute('data-action');
      if (action === 'generate') {
        generate();
      } else if (action === 'accept') {
        accept();
      } else if (action === 'reject') {
        reject();
      } else if (action === 'copy') {
        copyPatch();
      } else if (action === 'verify') {
        runVerify();
      }
    });

    paint();
  }
})(window);
