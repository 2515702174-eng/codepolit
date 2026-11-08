/* CodePilot Frontend Inspector — 历史记录 History */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  pages.history = {
    title: '历史记录',
    render: function (root) {
      var imagesOnly = new URLSearchParams(location.hash.split('?')[1] || '').get('source') === 'screenshot-upload';
      if (imagesOnly) { CodePilot.screenshotModule.render(root, false); return; }

      root.innerHTML =
        '<div class="page">' +
        (config.DEMO_MODE ? ui.banner('warn', '历史记录为演示数据；真实情况下来自扫描持久化。', 'info') : '') +
        '<div class="page-header"><div>' +
        '<h1 class="page-title">历史记录</h1>' +
        '<p class="page-sub">接着看上次的问题，或回到进行中的审查。</p>' +
        '</div>' +
        '<div class="page-actions"><a class="btn btn--ghost" href="#/scan/upload">截图上传</a><a class="btn btn--primary" href="#/scan/new">' + ui.icon('plus') + '新建审查</a></div>' +
        '</div>' +
        '<div class="panel">' +
        '<div class="panel-head"><div class="history-toolbar">' +
        '<input class="input history-search" id="history-search" type="search" placeholder="搜索 URL 或名称…" aria-label="搜索历史记录" autocomplete="off">' +
        '</div><span class="section-note" id="history-count"></span></div>' +
        '<div class="panel-body panel-body--flush" id="history-body"></div>' +
        '</div>' +
        '</div>';

      paintHistory(root);
    }
  };

  function paintHistory(root) {
    var scans = CodePilot.store.getScans();
    var bodyEl = ui.$('#history-body', root);
    var countEl = ui.$('#history-count', root);
    var searchEl = ui.$('#history-search', root);

    var renderRows = function (keyword) {
      var kw = String(keyword || '').trim().toLowerCase();
      var list = scans.filter(function (s) {
        if (!kw) {
          return true;
        }
        return (
          String(s.name).toLowerCase().indexOf(kw) !== -1 ||
          String(s.url).toLowerCase().indexOf(kw) !== -1
        );
      });

      countEl.textContent = list.length + ' 条记录';

      if (!list.length) {
        bodyEl.innerHTML = ui.emptyState({
          icon: 'clock',
          title: scans.length ? '没有匹配的记录' : '暂无审查记录',
          text: scans.length ? '试试其他关键词。' : '运行第一次审查后，这里会保存任务记录。',
          actions: scans.length
            ? []
            : [{ label: '开始第一次审查', href: '#/scan/new', primary: true, icon: 'plus' }]
        });
        return;
      }

      bodyEl.innerHTML =
        '<div class="table-wrap"><table class="table responsive-table">' +
        '<thead><tr><th>审查名称</th><th>URL</th><th>时间</th><th>状态</th><th>问题数</th>' + (config.DEMO_MODE ? '<th>修复验证</th>' : '') + '<th></th></tr></thead>' +
        '<tbody>' +
        list
          .map(function (s) {
            return (
              '<tr>' +
              '<td data-label="审查名称" class="cell-main">' + ui.escapeHtml(s.name) + '</td>' +
              '<td data-label="URL" class="cell-url">' + ui.escapeHtml(s.inputSource === 'screenshot-upload' ? '截图上传' : s.url) + '</td>' +
              '<td data-label="时间" class="mono" style="font-size:12px">' + ui.fmtDateTime(s.createdAt) + '</td>' +
              '<td data-label="状态">' + (s.inputSource === 'screenshot-upload' ? '已上传 · 尚未配置' : ui.scanStatusBadge(s.status)) + '</td>' +
              '<td data-label="问题数"><span class="mono">' + (s.inputSource === 'screenshot-upload' || ['queued','running'].indexOf(s.status) !== -1 ? '—' : (s.findingsCount || 0)) + '</span></td>' +
              (config.DEMO_MODE ? '<td data-label="修复验证">' +
              (s.fixVerifiedCount
                ? '<span class="badge badge--ok">' + s.fixVerifiedCount + ' 个</span>'
                : '<span class="muted" style="font-size:12px">—</span>') +
              '</td>' : '') +
              '<td data-label="操作"><button class="btn btn--ghost btn--sm" type="button" data-scan-id="' + ui.escapeHtml(s.id) + '">' +
              (['queued','running'].indexOf(s.status) !== -1 ? '查看进度' : (s.inputSource === 'screenshot-upload' ? '查看图片' : '查看报告')) + '</button>' +
              (!config.DEMO_MODE ? '<button class="btn btn--ghost btn--sm" type="button" data-delete-id="' + ui.escapeHtml(s.id) + '">删除</button>' : '') + '</td>' +
              '</tr>'
            );
          })
          .join('') +
        '</tbody></table></div>';
    };

    searchEl.addEventListener('input', function () {
      renderRows(searchEl.value);
    });

    bodyEl.addEventListener('click', function (event) {
      var remove = event.target.closest('[data-delete-id]');
      if (remove) {
        var deleteId = remove.getAttribute('data-delete-id');
        if (!window.confirm('删除这条审查及其报告、截图？进行中的任务将先取消。')) return;
        remove.disabled = true;
        CodePilot.api.request('/scans/' + encodeURIComponent(deleteId), {method:'DELETE'})
          .then(function () { return CodePilot.store.refresh(); })
          .then(function () { scans = CodePilot.store.getScans(); renderRows(searchEl.value); })
          .catch(function (err) { remove.disabled = false; ui.toast(err.message, 'err'); });
        return;
      }
      var btn = event.target.closest('[data-scan-id]');
      if (!btn) {
        return;
      }
      var id = btn.getAttribute('data-scan-id');
      var scan = CodePilot.store.getScan(id);
      if (scan && ['queued','running'].indexOf(scan.status) !== -1) {
        CodePilot.store.setPendingScan(scan);
        location.hash = '#/scan/progress';
      } else {
        CodePilot.store.setCurrentScan(id);
        location.hash = '#/report';
      }
    });

    renderRows('');
  }
})(window);
