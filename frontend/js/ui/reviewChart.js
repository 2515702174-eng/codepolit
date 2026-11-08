/* Real review data only: selected checks for this job, same-business history. */
(function (global) {
  'use strict';
  var cp = global.CodePilot, escape = cp.ui.escapeHtml;
  var colors = ['#f2a3a6', '#76baff', '#69d9bd'];
  var levels = ['high', 'medium', 'low'], names = ['高', '中', '低'];
  var legacyNames = {'layout-overflow':'布局溢出','element-out-of-bounds':'元素越界','occlusion':'疑似遮挡','responsive-anomaly':'响应式异常'};
  function label(id) {
    var check = cp.config.CHECK_TYPES.find(function (item) { return item.id === id; });
    return check ? check.label : legacyNames[id] || id;
  }
  function summary(scan) {
    return scan && scan.chartSummary;
  }
  cp.reviewChart = {
    markup: function () {
      return '<div class="review-chart" aria-label="审查问题可视化"><div class="review-chart-toolbar">' +
        '<div class="review-chart-tabs" role="group" aria-label="统计范围"><button type="button" data-chart-view="current" aria-pressed="true">本次审查</button>' +
        '<button type="button" data-chart-view="history" aria-pressed="false">近 7 次审查</button></div>' +
        '<div class="review-chart-legend" hidden><span><i></i>高</span><span><i></i>中</span><span><i></i>低</span></div></div>' +
        '<div class="review-chart-plot"></div><div class="review-chart-tooltip" role="tooltip" hidden></div>' +
        '<span class="review-chart-refresh" role="status" aria-live="polite"></span></div>';
    },
    mount: function (element, scans, view, onView) {
      var scan = scans[0], data = summary(scan), plot = element.querySelector('.review-chart-plot');
      var tip = element.querySelector('.review-chart-tooltip'), active = view || 'current';
      var disposed = false;
      function message(text) { plot.innerHTML = '<p class="dash-review-state">' + escape(text) + '</p>'; }
      function draw() {
        if (disposed || !element.isConnected) return;
        tip.hidden = true;
        var history = active === 'history';
        element.querySelectorAll('[data-chart-view]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.dataset.chartView === active)); });
        element.querySelector('.review-chart-legend').hidden = !history;
        var title = element.closest('.dash-card').querySelector('.panel-title');
        title.textContent = history ? '最近审查 · 问题趋势' : '本次审查 · 问题分布';
        if (!scan) return message('还没有审查记录');
        if (scan.inputSource === 'screenshot-upload') return message('截图已保存，视觉审查尚未配置。');
        if (!data) return message('该记录尚无可视化统计。');
        var rows;
        if (history) {
          rows = scans.filter(function (s) {
            var item = summary(s);
            return s.status === 'completed' && item && item.business === data.business && item.severityComplete;
          }).slice(0, 7).reverse();
          if (!rows.length) return message('该业务还没有完整的历史审查结果。');
        } else {
          if (['failed','timeout','cancelled'].includes(scan.status)) return message(scan.failureReason || ({failed:'扫描失败。',timeout:'扫描超时。',cancelled:'审查已取消。'})[scan.status]);
          rows = data.checks;
          if (!rows.length) return message('该记录未保存所选审查细则。');
        }
        var width = Math.floor(plot.getBoundingClientRect().width);
        if (width < 50) return;
        var left = 29, right = width - 12, top = 27, bottom = 171;
        var charsPerLine = (right - left) / rows.length < 65 ? 2 : 4;
        var labelLines = history ? 1 : Math.max.apply(null, rows.map(function (r) {
          return Math.ceil(label(r.id).replace('图片与 SVG 尺寸', '图片SVG尺寸').length / charsPerLine);
        }));
        var height = bottom + 30 + labelLines * 14 + 24;
        var values = history ? rows.flatMap(function (r) { return levels.map(function (l) { return r.chartSummary.severity[l]; }); }) : rows.map(function (r) { return r.count || 0; });
        var maximum = Math.max.apply(null, [1].concat(values));
        var stepY = Math.max(1, Math.ceil(maximum / 4)), ceiling = Math.ceil((maximum + 1) / stepY) * stepY;
        var y = function (v) { return bottom - v / ceiling * (bottom - top); };
        var svg = '<svg class="review-chart-svg" style="height:' + height + 'px" viewBox="0 0 ' + width + ' ' + height + '" role="img" aria-label="' + escape((history ? '同一业务近七次高、中、低问题趋势' : '本次所选审查细则的问题数量') + '，单位：条') + '"><title>' + escape(title.textContent) + '</title>';
        function text(x, ty, value, anchor, cls) { return '<text x="' + x + '" y="' + ty + '" text-anchor="' + (anchor || 'middle') + '" class="' + (cls || '') + '">' + escape(value) + '</text>'; }
        svg += text(0, 12, '问题数量（条）', 'start', 'review-chart-axis');
        for (var v = 0; v <= ceiling; v += stepY) {
          svg += '<line class="review-chart-grid" x1="' + left + '" x2="' + right + '" y1="' + y(v) + '" y2="' + y(v) + '"/>' + text(20, y(v) + 4, v, 'end');
        }
        var tips = [];
        if (!history) {
          var step = (right - left) / rows.length, bar = Math.min(34, step * .52);
          rows.forEach(function (r, i) {
            var x = left + step * (i + .5), val = r.count, cy = y(val || 0);
            svg += '<rect class="review-chart-bar" data-check-id="' + escape(r.id) + '" data-count="' + (val === null ? '' : val) + '" x="' + (x - bar / 2) + '" y="' + cy + '" width="' + bar + '" height="' + (bottom - cy) + '" rx="3"/>';
            svg += text(x, cy - 8, val === null ? '—' : val);
            var chars = label(r.id).replace('图片与 SVG 尺寸', '图片SVG尺寸').match(step < 65 ? /.{1,2}/g : /.{1,4}/g) || [];
            chars.forEach(function (part, j) { svg += text(x, 191 + j * 14, part); });
            tips.push(label(r.id) + '：' + (val === null ? '尚无完整结果' : val + ' 条' + (r.complete ? '' : '（当前已发现，审查尚未完整完成）')));
            svg += '<rect class="review-chart-hit" data-tip="' + i + '" tabindex="0" role="img" aria-label="' + escape(tips[i]) + '" x="' + (x - step / 2) + '" y="' + top + '" width="' + step + '" height="' + (bottom - top) + '"/>';
          });
        } else {
          var xAt = function (i) { return rows.length === 1 ? (left + right) / 2 : left + i * (right - left) / (rows.length - 1); };
          levels.forEach(function (level, s) {
            var path = 'M ' + xAt(0) + ' ' + y(rows[0].chartSummary.severity[level]);
            for (var i = 1; i < rows.length; i++) {
              var mid = (xAt(i-1) + xAt(i)) / 2;
              path += ' C ' + mid + ' ' + y(rows[i-1].chartSummary.severity[level]) + ',' + mid + ' ' + y(rows[i].chartSummary.severity[level]) + ',' + xAt(i) + ' ' + y(rows[i].chartSummary.severity[level]);
            }
            svg += '<path d="' + path + ' L ' + xAt(rows.length-1) + ' ' + bottom + ' L ' + xAt(0) + ' ' + bottom + ' Z" fill="' + colors[s] + '" fill-opacity=".12"/><path class="review-chart-line" data-severity="' + level + '" d="' + path + '" stroke="' + colors[s] + '"/>';
            rows.forEach(function (r, i) { svg += '<circle cx="' + xAt(i) + '" cy="' + y(r.chartSummary.severity[level]) + '" r="3" fill="' + colors[s] + '"/>'; });
          });
          rows.forEach(function (r, i) {
            if (width > 400 || i % 2 === 0 || i === rows.length-1) svg += text(xAt(i), 194, r.id === scan.id ? '本次' : '第' + (i+1) + '次', i === 0 && rows.length > 1 ? 'start' : i === rows.length-1 && rows.length > 1 ? 'end' : 'middle');
            tips.push(cp.ui.fmtDateTime(r.createdAt) + ' · ' + levels.map(function (l, s) { return names[s] + ' ' + r.chartSummary.severity[l] + ' 条'; }).join(' · '));
            var hitWidth = Math.min(44, (right-left) / rows.length);
            svg += '<rect class="review-chart-hit" data-tip="' + i + '" tabindex="0" role="img" aria-label="' + escape(tips[i]) + '" x="' + Math.max(left, Math.min(right-hitWidth, xAt(i)-hitWidth/2)) + '" y="' + top + '" width="' + hitWidth + '" height="' + (bottom-top) + '"/>';
          });
        }
        svg += text(right, height - 8, history ? '审查批次' : '本次勾选的细则分类', 'end') + '</svg>';
        plot.innerHTML = svg;
        plot.querySelectorAll('[data-tip]').forEach(function (mark) {
          function show() { tip.textContent = tips[Number(mark.dataset.tip)]; tip.hidden = false; }
          mark.addEventListener('pointerenter', show); mark.addEventListener('focus', show); mark.addEventListener('click', show);
          mark.addEventListener('pointerleave', function () { tip.hidden = true; }); mark.addEventListener('blur', function () { tip.hidden = true; });
        });
      }
      element.querySelectorAll('[data-chart-view]').forEach(function (b) {
        b.addEventListener('click', function () { active = b.dataset.chartView; onView(active); draw(); });
      });
      var observer = new ResizeObserver(draw); observer.observe(plot); draw();
      return function () { disposed = true; observer.disconnect(); };
    }
  };
})(window);
