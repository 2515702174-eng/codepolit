/* Same-origin API requests, timeout handling and readable server errors. */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var config = CodePilot.config;

  var api = (CodePilot.api = {
    /** 统一请求入口；保留现有错误和超时语义。 */
    request: function (path, options) {
      return new Promise(function (resolve, reject) {
        if (config.DEMO_MODE) {
          reject(new Error('演示模式：未连接真实后端，请检查 config.DEMO_MODE 或实现 apiClient.request。'));
          return;
        }
        var controller = new AbortController();
        var timeout = setTimeout(function () { controller.abort(); }, 15000);
        options = options || {};
        // FormData uploads must keep the browser-generated multipart boundary.
        var baseHeaders = { 'X-CodePilot': 'layout-inspector' };
        if (!(typeof FormData !== 'undefined' && options.body instanceof FormData)) {
          baseHeaders['Content-Type'] = 'application/json';
        }
        var headers = Object.assign(baseHeaders, options.headers || {});
        fetch(config.API_BASE + path, Object.assign({}, options, { headers: headers, signal: controller.signal }))
          .then(function (res) {
            return res.json().catch(function () { return {}; }).then(function (body) {
              if (!res.ok) {
                var detail = body.detail;
                if (Array.isArray(detail)) detail = detail.map(function (d) { return d.msg; }).join('；');
                var error = new Error(typeof detail === 'string' ? detail : '请求失败：HTTP ' + res.status);
                error.status=res.status;
                throw error;
              }
              return body;
            });
          })
          .then(function (value) { clearTimeout(timeout); resolve(value); })
          .catch(function (err) { clearTimeout(timeout); reject(err.name === 'AbortError' ? new Error('接口请求超时，请检查后端是否运行。') : err); });
      });
    },
    isDemo: function () {
      return config.DEMO_MODE;
    }
  });
})(window);
