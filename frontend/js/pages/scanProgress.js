/* CodePilot Frontend Inspector — 扫描进度 Scan Progress */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  pages.scanProgress = {
    title: '扫描进度',
    render: function (root) {
      var scan = CodePilot.store.getPendingScan();
      if (!scan) {
        location.replace('#/scan/new');
        return;
      }

      var viewportLabels = scan.viewports
        .map(function (id) {
          var vp = config.viewportOf(id);
          return vp.label;
        })
        .join('、');
      var checkLabels = scan.checks.map(ui.checkTypeLabel).join('、');

      var stepperHtml = CodePilot.scanService.STAGES.map(function (st, i) {
        return (
          '<div class="step" data-step="' + i + '">' +
          '<span class="step-index">' + (i + 1) + '</span>' +
          '<span>' + ui.escapeHtml(st.label) + '</span>' +
          '</div>' +
          (i < CodePilot.scanService.STAGES.length - 1
            ? '<span class="step-connector" aria-hidden="true"></span>'
            : '')
        );
      }).join('');

      root.innerHTML =
        '<div class="page"><div class="progress-page">' +
        (config.DEMO_MODE
          ? ui.banner('warn', '演示流程：以下进度为本地模拟，不是真实检测进度。', 'info')
          : '') +
        '<div class="panel progress-card">' +
        '<div class="progress-head"><div>' +
        '<h1 class="page-title" id="progress-title">正在审查</h1>' +
        '<p class="progress-url mono" id="progress-url"></p>' +
        '</div>' +
        ui.demoTag() +
        '</div>' +
        '<div class="stepper" aria-label="扫描阶段">' + stepperHtml + '</div>' +
        '<div class="progress-status-line" aria-live="polite">' +
        '<span class="spinner" id="progress-spinner"></span>' +
        '<span id="progress-status" role="status">排队中…</span>' +
        '<span class="muted mono" style="margin-left:auto" id="progress-elapsed">0.0s</span>' +
        '</div>' +
        ui.progressBar(0, false, false) +
        '<div class="progress-meta">' +
        '<span>视口：<span class="mono">' + ui.escapeHtml(viewportLabels) + '</span></span>' +
        '<span>检查项：<span class="mono">' + ui.escapeHtml(checkLabels) + '</span></span>' +
        '</div>' +
        '<div class="progress-actions">' +
        '<button class="btn btn--ghost" id="cancel-progress-btn" type="button">取消审查</button>' +
        '</div>' +
        '</div></div></div>';

      ui.$('#progress-url', root).textContent = scan.url;

      if (config.DEMO_MODE) runStages(root, scan);
      else runReal(root, scan);
    }
  };

  function runReal(root, scan) {
    var started = performance.now(), stopped = false, failures = 0;
    var cancel = ui.$('#cancel-progress-btn', root);
    cancel.onclick = async function () {
      cancel.disabled = true;
      try {
        await CodePilot.scanService.cancelScan(scan.id);
        stopped = true;
        CodePilot.store.clearPendingScan();
        ui.toast('审查已取消。', 'warn');
        location.hash = '#/history';
      } catch (e) { cancel.disabled = false; ui.toast(e.message, 'err'); }
    };
    async function poll() {
      if (stopped || !root.contains(document.getElementById('progress-status'))) return;
      try {
        var current = await CodePilot.scanService.getScan(scan.id);
        if (stopped || !root.querySelector('#progress-status')) return;
        failures = 0;
        var terminal = ['completed','partial','failed','timeout','cancelled'].indexOf(current.status) !== -1;
        var stageIndex = CodePilot.scanService.STAGES.findIndex(function (s) { return s.key === current.stage; });
        ui.$$('.step', root).forEach(function (el,i) {
          el.classList.toggle('is-done', i < stageIndex || current.status === 'completed');
          el.classList.toggle('is-active', !terminal && i === stageIndex);
        });
        ui.$('.progress-bar',root).style.width = current.progress + '%';
        ui.$('.progress',root).setAttribute('aria-valuenow', current.progress);
        ui.$('#progress-elapsed',root).textContent = ui.fmtDuration(performance.now()-started);
        ui.$('#progress-status',root).textContent = current.status === 'queued' ? '等待浏览器资源…' : (terminal ? ui.scanStatusLabel(current.status) : '正在' + (CodePilot.scanService.STAGES[stageIndex] || {}).label + '…');
        CodePilot.store.addScan(current);
        if (terminal) {
          stopped = true;
          CodePilot.store.setCurrentScan(scan.id);
          CodePilot.store.clearPendingScan();
          var spinner = ui.$('#progress-spinner',root);
          if (spinner) spinner.remove();
          ui.$('#progress-title',root).textContent = current.status === 'completed' ? '审查完成' : '审查结束';
          ui.$('.progress-actions',root).innerHTML = '<a class="btn btn--primary" href="#/report">查看真实报告（' + current.findingsCount + ' 个问题）</a><a class="btn btn--ghost" href="#/scan/new">新建审查</a>';
          if (current.failureReason) ui.$('.progress-card',root).insertAdjacentHTML('beforeend',ui.banner('danger',ui.escapeHtml(current.failureReason),'alert'));
          return;
        }
        setTimeout(poll, 800);
      } catch (e) {
        if (!root.querySelector('#progress-status')) return;
        ui.$('#progress-status',root).textContent = '连接中断：' + e.message;
        failures++;
        if (failures < 4) setTimeout(poll, 1500);
        else {
          var retry = document.createElement('button');
          retry.className = 'btn btn--primary'; retry.textContent = '重新连接';
          retry.onclick = function () { failures=0; retry.remove(); poll(); };
          ui.$('.progress-actions',root).appendChild(retry);
        }
      }
    }
    poll();
  }

  function runStages(root, scan) {
    var stages = CodePilot.scanService.STAGES;
    var steps = ui.$$('.step', root);
    var statusEl = ui.$('#progress-status', root);
    var spinner = ui.$('#progress-spinner', root);
    var bar = ui.$('.progress-bar', root);
    var progressWrap = ui.$('.progress', root);
    var elapsedEl = ui.$('#progress-elapsed', root);
    var actions = ui.$('.progress-actions', root);
    var titleEl = ui.$('#progress-title', root);
    var card = ui.$('.progress-card', root);
    var startedAt = performance.now();
    var cancelled = false;
    var timers = [];
    var elapsedTimer;
    var stageDurations = [1500, 1900, 2300, 1000];

    // 演示异常：不可访问在「检查视口」阶段失败；超时在「分析布局」阶段失败
    var failStage = -1;
    if (scan.simulate === 'unreachable') {
      failStage = 1;
    } else if (scan.simulate === 'timeout') {
      failStage = 2;
    }

    var cleanup = function () {
      timers.forEach(function (t) {
        clearTimeout(t);
      });
      clearInterval(elapsedTimer);
    };

    elapsedTimer = setInterval(function () {
      elapsedEl.textContent = ui.fmtDuration(performance.now() - startedAt);
    }, 200);

    var setBar = function (pct, isDone, isFailed) {
      bar.style.width = pct + '%';
      bar.classList.toggle('is-done', !!isDone);
      bar.classList.toggle('is-failed', !!isFailed);
      progressWrap.setAttribute('aria-valuenow', Math.round(pct));
    };

    var markStage = function (i, cls) {
      var el = steps[i];
      if (!el) {
        return;
      }
      el.classList.remove('is-active', 'is-done', 'is-failed');
      if (cls) {
        el.classList.add(cls);
      }
    };

    var fail = function (i, status) {
      cleanup();
      if (cancelled) {
        return;
      }
      steps.forEach(function (el, idx) {
        el.classList.remove('is-active');
        if (idx < i) {
          el.classList.add('is-done');
        }
      });
      markStage(i, 'is-failed');
      setBar((i / stages.length) * 100, false, true);
      if (spinner && spinner.parentNode) {
        spinner.parentNode.removeChild(spinner);
      }
      statusEl.textContent = status === 'timeout' ? '扫描超时' : '扫描失败';
      titleEl.textContent = '审查未完成';
      scan.status = status;
      scan.failureReason =
        status === 'timeout'
          ? '扫描超时：分析布局阶段超过时间限制（演示）。可缩小检查范围后重试。'
          : '目标不可访问：连接超时（演示）。请确认地址可访问后重试。';
      CodePilot.store.addScan(scan);
      actions.innerHTML =
        '<a class="btn btn--primary" href="#/scan/new">返回新建审查</a>' +
        '<a class="btn btn--ghost" href="#/dashboard">返回总览</a>';
      card.insertAdjacentHTML('beforeend', ui.banner('danger', ui.escapeHtml(scan.failureReason), 'alert'));
      ui.toast(status === 'timeout' ? '扫描超时（演示）。' : '扫描失败（演示）。', 'err');
    };

    var finish = function () {
      cleanup();
      if (cancelled) {
        return;
      }
      steps.forEach(function (el) {
        el.classList.remove('is-active');
        el.classList.add('is-done');
      });
      setBar(100, true, false);
      if (spinner && spinner.parentNode) {
        spinner.parentNode.removeChild(spinner);
      }
      statusEl.textContent = '已完成';
      titleEl.textContent = '审查完成';

      var findings = CodePilot.scanService.buildFindings(scan);
      CodePilot.store.setFindings(scan.id, findings);
      scan.status = 'completed';
      scan.findingsCount = findings.length;
      CodePilot.store.addScan(scan);
      CodePilot.store.setCurrentScan(scan.id);

      actions.innerHTML =
        '<a class="btn btn--primary" href="#/report">查看报告（' +
        findings.length +
        ' 个问题）</a><a class="btn btn--ghost" href="#/dashboard">返回总览</a>';
      card.insertAdjacentHTML(
        'beforeend',
        ui.banner(
          'ok',
          findings.length
            ? '扫描完成（演示数据）：发现 ' + findings.length + ' 个问题，点击“查看报告”查看证据与修复建议。'
            : '扫描完成（演示数据）：本次规则未发现问题；报告页仍可查看扫描信息。',
          'check'
        )
      );
      CodePilot.store.clearPendingScan();
    };

    var stageStep = function (i) {
      if (cancelled) {
        return;
      }
      if (i >= stages.length) {
        finish();
        return;
      }
      if (i === failStage) {
        fail(i, scan.simulate === 'timeout' ? 'timeout' : 'failed');
        return;
      }

      steps.forEach(function (el, idx) {
        el.classList.remove('is-active');
        if (idx < i) {
          el.classList.add('is-done');
        }
      });
      markStage(i, 'is-active');
      statusEl.textContent = '正在' + stages[i].label + '…（' + (i + 1) + '/' + stages.length + '）';

      timers.push(
        setTimeout(function () {
          if (cancelled) {
            return;
          }
          markStage(i, 'is-done');
          setBar(((i + 1) / stages.length) * 100, false, false);
          stageStep(i + 1);
        }, stageDurations[i])
      );
    };

    var cancelBtn = ui.$('#cancel-progress-btn', root);
    cancelBtn.addEventListener('click', function () {
      cancelled = true;
      cleanup();
      CodePilot.store.clearPendingScan();
      ui.toast('已取消审查（演示）。', 'warn');
      location.hash = '#/scan/new';
    });

    stageStep(0);
  }
})(window);
