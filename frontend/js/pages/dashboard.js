/* CodePilot overview: history on the left, review evidence on the right. */
(function (global) {
  'use strict';
  var cp = global.CodePilot, ui = cp.ui;
  cp.pages = cp.pages || {};
  function isImage(scan) { return scan.inputSource === 'screenshot-upload'; }
  function countOf(scan) { return typeof scan.findingsCount === 'number' && Number.isFinite(scan.findingsCount) ? scan.findingsCount : null; }
  function resultLabel(scan) {
    var count = countOf(scan);
    if (isImage(scan)) return '视觉审查尚未配置';
    if (count > 0) return count + ' 个问题';
    if (scan.status === 'completed' && count === 0) return '0 个问题';
    if (scan.status === 'partial') return '结果不完整';
    return '—';
  }
  function taskRow(scan) {
    var image = isImage(scan), pending = ['queued','running'].includes(scan.status);
    var url = image ? '截图上传' : scan.url;
    return '<li class="list-item' + (!image && countOf(scan) > 0 ? ' has-issues' : '') + '">' +
      '<div class="list-item-main"><span class="list-item-title">' + ui.escapeHtml(scan.name) + '</span>' +
      '<span class="list-item-sub" title="' + ui.escapeHtml(url) + '">' + ui.escapeHtml(url) + '</span>' +
      '<div class="dash-row-meta">' + (image ? '<span class="badge badge--muted">已上传</span>' : ui.scanStatusBadge(scan.status)) +
      '<time datetime="' + ui.escapeHtml(scan.createdAt) + '">' + ui.fmtDateTime(scan.createdAt) + '</time></div></div>' +
      '<div class="dash-row-action"><span class="dash-issue-count">' + resultLabel(scan) + '</span>' +
      '<button type="button" class="btn btn--ghost btn--sm dash-report-button" data-action="open-scan" data-scan-id="' + ui.escapeHtml(scan.id) + '">' +
      (pending ? '查看进度' : image ? '查看图片' : '查看报告') + '</button></div></li>';
  }
  function card(title, content, extra) {
    return '<section class="panel dash-card"><div class="panel-head"><h2 class="panel-title">' + title + '</h2>' + (extra || '') + '</div><div class="panel-body">' + content + '</div></section>';
  }
  function hudScale(label, value, maximum) {
    var ticks = '';
    for (var i = 0; i < 16; i++) ticks += '<i' + (value !== null && i < Math.round(value / Math.max(1, maximum) * 16) ? ' class="is-lit"' : '') + '></i>';
    return '<div class="dash-viewport"><div><span>' + label + '</span><strong class="dash-viewport-count">' + (value === null ? '—' : value) + '</strong></div><span class="dash-ticks" aria-hidden="true">' + ticks + '</span></div>';
  }
  cp.pages.dashboard = {
    title: '总览',
    render: function (root) {
      if (this.cleanup) this.cleanup();
      var page = this;
      var scans = cp.store.getScans(), latest = scans[0];
      if (this.chartScanId !== (latest && latest.id)) this.chartView = 'current';
      this.chartScanId = latest && latest.id;
      var body;
      if (!latest) {
        body = '<div class="panel dash-empty"><div class="panel-body">' + ui.emptyState({icon:'scan', title:'还没有审查记录', text:'', actions:[{label:'开始传统布局审查',href:'#/scan/new',primary:true,icon:'plus'},{label:'开始 AI 同质化审查',href:'#/scan/design',icon:'eye'}]}) + '</div></div>';
      } else {
        var findings = cp.store.getFindings(latest.id), stats = cp.reportService.statsFor(findings);
        if (latest.chartSummary) stats.byViewportGroup = latest.chartSummary.byViewportGroup;
        var image = isImage(latest), completed = latest.status === 'completed';
        var reviewed = scans.filter(function (s) { return !isImage(s) && s.status === 'completed' && countOf(s) !== null; });
        var zero = reviewed.filter(function (s) { return countOf(s) === 0; }).length;
        var observed = scans.reduce(function (total, s) { return total + (!isImage(s) && countOf(s) > 0 ? countOf(s) : 0); }, 0);
        var distribution = cp.reviewChart.markup();
        var hasEvidence = !image && (completed || latest.status === 'partial');
        var viewportIds = latest.viewports || [];
        function viewportValue(group) { return hasEvidence && viewportIds.some(function (id) { return id.indexOf(group) === 0; }) ? stats.byViewportGroup[group] || 0 : null; }
        var desktop = viewportValue('desktop'), mobile = viewportValue('mobile');
        var viewportHtml = hudScale('桌面',desktop,Math.max(desktop || 0,mobile || 0)) + hudScale('手机',mobile,Math.max(desktop || 0,mobile || 0));
        var summary = '<dl class="dash-metrics"><div><dt>总任务</dt><dd data-metric="tasks">' + scans.length + '</dd></div><div><dt>已记录问题</dt><dd data-metric="issues">' + observed + '</dd></div><div><dt title="已完成且无问题的 URL 审查 / 已完成的 URL 审查，不含截图、失败或不完整任务">无问题占比</dt><dd data-metric="zero-rate">' + (reviewed.length ? Math.round(zero / reviewed.length * 100) + '%' : '—') + '</dd></div></dl>';
        body = '<div class="dash-grid"><section class="panel dash-history"><div class="panel-head"><nav class="dash-tabs" aria-label="审查历史"><a href="#/dashboard" aria-current="page">最近审查</a><a href="#/history">全部历史</a></nav></div><ul class="list">' + scans.slice(0,5).map(taskRow).join('') + '</ul></section><aside class="dash-side">' +
          card('本次审查 · 问题分布',distribution,image ? '<span class="badge badge--muted">已上传</span>' : ui.scanStatusBadge(latest.status)) +
          card('视口概览',viewportHtml) + card('任务概况',summary,'<span class="section-note">当前历史</span>') + '</aside></div>';
      }
      root.innerHTML = '<div class="page dashboard-page"><header class="page-header"><h1 class="page-title">总览</h1><div class="page-actions"><a class="btn btn--primary" href="#/scan/new">' + ui.icon('plus') + '开始审查</a></div></header>' +
        (cp.config.DEMO_MODE ? ui.banner('warn',cp.config.COPY.demoBanner,'info') : '') + body + '</div>';
      var surface = root.querySelector('.dashboard-page');
      ui.delegate(surface,'click','open-scan',function (event,target) {
        var id = target.getAttribute('data-scan-id'), scan = cp.store.getScan(id);
        if (scan && ['queued','running'].includes(scan.status)) { cp.store.setPendingScan(scan); location.hash = '#/scan/progress'; }
        else { cp.store.setCurrentScan(id); location.hash = '#/report'; }
      });
      var chart = surface.querySelector('.review-chart');
      var unmount = chart ? cp.reviewChart.mount(chart, scans, this.chartView, function (view) { page.chartView = view; }) : function () {};
      var timer, stopped = false, busy = false;
      var ownerId = cp.user && cp.user.id, signature = JSON.stringify(scans);
      function active() { return !stopped && surface.isConnected && location.hash.split('?')[0] === '#/dashboard' && ownerId === (cp.user && cp.user.id); }
      function schedule() {
        if (!active() || cp.config.DEMO_MODE) return;
        timer = setTimeout(refresh, scans.some(function (s) { return ['queued','running'].includes(s.status); }) ? 2000 : 5000);
      }
      async function refresh() {
        if (!active() || busy) return;
        if (document.hidden) { schedule(); return; }
        busy = true;
        try {
          var data = await cp.api.request('/history');
          if (!active()) return;
          if (signature !== JSON.stringify(data.items)) {
            cp.store.state.scans = data.items;
            page.render(root);
            return;
          }
          var status = surface.querySelector('.review-chart-refresh');
          if (status) status.textContent = '';
        } catch (error) {
          if (active()) {
            if (error.status === 401) { cp.router.render(); return; }
            var notice = surface.querySelector('.review-chart-refresh');
            if (notice) notice.textContent = '更新失败，正在重试';
          }
        } finally { busy = false; }
        schedule();
      }
      function wake() { if (!document.hidden && !busy) { clearTimeout(timer); refresh(); } }
      function cleanup() {
        stopped = true; clearTimeout(timer); unmount();
        global.removeEventListener('hashchange', cleanup);
        global.removeEventListener('focus', wake);
        document.removeEventListener('visibilitychange', wake);
      }
      this.cleanup = cleanup;
      global.addEventListener('hashchange', cleanup);
      global.addEventListener('focus', wake);
      document.addEventListener('visibilitychange', wake);
      schedule();
    }
  };
})(window);
