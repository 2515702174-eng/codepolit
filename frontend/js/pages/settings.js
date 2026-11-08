/* CodePilot Frontend Inspector — 设置 Settings */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  pages.settings = {
    title: '设置',
    render: function (root) {
      if (!config.DEMO_MODE) { renderRealSettings(root); return; }
      var defaultVp = config.DEFAULT_VIEWPORTS.slice();

      var vpCheckboxes = config.VIEWPORTS.map(function (vp) {
        var checked = defaultVp.indexOf(vp.id) !== -1;
        return (
          '<label class="checkbox" style="padding:8px 10px">' +
          '<input type="checkbox" name="default-vp" value="' + vp.id + '"' + (checked ? ' checked' : '') + '>' +
          '<span class="checkbox-body"><span class="checkbox-title">' + ui.escapeHtml(vp.label) +
          ' <span class="mono muted" style="font-size:11px">' + ui.escapeHtml(vp.size) + '</span></span></span>' +
          '</label>'
        );
      }).join('');

      root.innerHTML =
        '<div class="page">' +
        '<div class="page-header"><div>' +
        '<h1 class="page-title">设置</h1>' +
        '<p class="page-sub">默认视口、外观、数据与版本信息。演示阶段设置仅保存在当前会话。</p>' +
        '</div></div>' +
        '<div class="settings-grid">' +
        // 默认视口
        '<div class="panel settings-card">' +
        '<div class="panel-head"><h2 class="panel-title">默认视口</h2></div>' +
        '<div class="panel-body">' +
        '<div class="viewport-grid">' + vpCheckboxes + '</div>' +
        '<div class="btn-row"><button class="btn btn--primary btn--sm" type="button" id="save-viewports">保存默认视口</button></div>' +
        '<p class="settings-footnote">新建审查表单默认勾选这些视口；演示阶段仅保存在内存中。</p>' +
        '</div></div>' +
        // 外观
        '<div class="panel settings-card">' +
        '<div class="panel-head"><h2 class="panel-title">外观</h2></div>' +
        '<div class="panel-body">' +
        '<div class="settings-field-row">' +
        '<span class="field-label">主题</span>' +
        '<label class="checkbox"><input type="radio" name="theme" checked disabled>' +
        '<span class="checkbox-body"><span class="checkbox-title">深色（当前）</span></span></label>' +
        '<label class="checkbox is-disabled"><input type="radio" name="theme" disabled>' +
        '<span class="checkbox-body"><span class="checkbox-title">浅色 <span class="badge badge--muted">后续支持</span></span></span></label>' +
        '</div>' +
        '<div class="settings-field-row">' +
        '<span class="field-label">动效</span>' +
        '<p class="field-hint">界面遵循系统“减少动态效果”设置（prefers-reduced-motion），无需手动配置。</p>' +
        '</div>' +
        '</div></div>' +
        // 演示数据
        '<div class="panel settings-card">' +
        '<div class="panel-head"><h2 class="panel-title">演示数据</h2></div>' +
        '<div class="panel-body">' +
        '<p class="settings-footnote">当前为前端原型：扫描结果、修复建议与验证结论均为本地示例数据。重置会清空本次会话中新增的记录并恢复初始演示数据。</p>' +
        '<div class="btn-row"><button class="btn btn--danger" type="button" id="reset-demo">重置演示数据</button></div>' +
        '</div></div>' +
        // 版本 / 数据使用
        '<div class="panel settings-card">' +
        '<div class="panel-head"><h2 class="panel-title">版本与数据使用</h2></div>' +
        '<div class="panel-body">' +
        '<dl class="kv">' +
        '<dt>版本</dt><dd class="mono">' + ui.escapeHtml(config.VERSION) + '</dd>' +
        '<dt>构建</dt><dd class="mono">' + ui.escapeHtml(config.BUILD) + '</dd>' +
        '<dt>模式</dt><dd>' + (config.DEMO_MODE ? '演示模式（Mock 数据）' : '真实接口模式') + '</dd>' +
        '<dt>数据使用</dt><dd>演示阶段不上传任何源码或 URL 到外部服务；接入真实后端后应在此说明数据流向与保留策略。</dd>' +
        '</dl>' +
        '</div></div>' +
        // API 草案
        '<div class="panel settings-card">' +
        '<div class="panel-head"><h2 class="panel-title">API 对接草案</h2><span class="badge badge--muted">未连接</span></div>' +
        '<div class="panel-body">' +
        '<div class="api-endpoints">' +
        '<div><span class="method">POST</span> /api/scans</div>' +
        '<div><span class="method">GET </span> /api/scans/{scanId}</div>' +
        '<div><span class="method">GET </span> /api/scans/{scanId}/report</div>' +
        '<div><span class="method">POST</span> /api/findings/{findingId}/suggest-fix</div>' +
        '<div><span class="method">POST</span> /api/fixes/{fixId}/verify</div>' +
        '<div><span class="method">GET </span> /api/history</div>' +
        '</div>' +
        '<p class="settings-footnote">路径为前后端对接草案；字段、鉴权与任务状态协议需与后端冻结后才能接入（策划案 6.3 / 11 节）。</p>' +
        '</div>' +
        '</div>' +
        '</div>' +
        '</div>';

      bindSettings(root);
    }
  };

  function renderRealSettings(root) {
    root.innerHTML = '<div class="page"><div class="page-header"><div><h1 class="page-title">设置</h1><p class="page-sub">真实布局审查与本地数据说明。</p></div></div><div class="settings-grid">' +
      '<section class="panel"><div class="panel-head"><h2 class="panel-title">运行状态</h2></div><div class="panel-body"><p id="engine-health">正在检查后端…</p><p class="detail-text">版本 ' + ui.escapeHtml(config.VERSION) + ' · Playwright / Chromium</p><p class="detail-text">桌面与手机采用不同视口尺寸；手机视口不等于真机设备模拟。</p></div></section>' +
      '<section class="panel"><div class="panel-head"><h2 class="panel-title">数据与边界</h2></div><div class="panel-body"><p class="detail-text">URL 由本机后端打开。任务与几何证据写入本地 SQLite，截图保存在 data/任务ID/。本版本不调用 AI，不上传源码。</p><p class="detail-text">不登录、不点击、不提交表单；仅支持初始页面只读采样。iframe、Shadow DOM 与交互状态暂不覆盖。</p><p class="detail-text">历史记录刷新后保留；“已查看”标记仅在当前页面会话有效。请勿把本地工作台直接公开到互联网。</p></div></section>' +
      '<section class="panel"><div class="panel-head"><h2 class="panel-title">默认视口</h2></div><div class="panel-body"><p class="detail-text">默认检查桌面 1440 与手机 390，可在新建审查时调整。颜色与图标延续已有设计系统。</p><a class="btn btn--primary" href="#/scan/new">新建审查</a></div></section>' +
      '<section class="panel"><div class="panel-head"><h2 class="panel-title">接口文档</h2></div><div class="panel-body"><p class="detail-text">扫描、状态、取消、报告、截图与历史接口已接入。自动修复及修复验证属于后续阶段。</p><a class="btn btn--ghost" href="/openapi.json" target="_blank" rel="noopener">查看 OpenAPI JSON</a></div></section></div></div>';
    CodePilot.api.request('/health').then(function (health) {
      var el = root.querySelector('#engine-health');
      if (el) el.textContent = '后端在线 · 真实检测' + (health.allowLoopback ? ' · 已启用本地回环测试' : ' · 仅允许公网目标');
    }).catch(function (err) { var el=root.querySelector('#engine-health'); if (el) el.textContent=err.message; });
  }

  function bindSettings(root) {
    // 保存默认视口
    var saveBtn = ui.$('#save-viewports', root);
    saveBtn.addEventListener('click', function () {
      var picked = ui
        .$$('input[name="default-vp"]:checked', root)
        .map(function (el) {
          return el.value;
        });
      if (!picked.length) {
        ui.toast('请至少保留一个默认视口。', 'warn');
        return;
      }
      config.DEFAULT_VIEWPORTS = picked;
      ui.toast('默认视口已更新（演示：仅本次会话有效）。', 'ok');
    });

    // 重置演示数据
    var resetBtn = ui.$('#reset-demo', root);
    resetBtn.addEventListener('click', function () {
      CodePilot.store.reset();
      ui.toast('演示数据已重置。', 'ok');
      location.hash = '#/dashboard';
    });
  }
})(window);
