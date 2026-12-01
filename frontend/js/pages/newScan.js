/* CodePilot Frontend Inspector — 新建审查 New Scan */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var pages = (CodePilot.pages = CodePilot.pages || {});

  pages.newScan = {
    title: '新建审查',
    render: async function (root) {
      var requestedHash=location.hash;
      var designMode = location.hash.split('?')[0] === '#/scan/design';
      var moduleTitle = designMode ? 'AI 同质化审查' : '传统布局审查';
      var moduleIntro = designMode
        ? '检查模板化结构、高频 AI 感装饰信号与页面无障碍表现，结果统一汇入审查报告，不判断页面生成来源。'
        : '通过 8 类检查核验文本、媒体、资源、页面边界、盒模型、表格、交互和无障碍表现；多视口结果会自动比较。';
      pages.newScan.title = moduleTitle;
      var demoBanner = config.DEMO_MODE
        ? ui.banner('warn', config.COPY.scanFailTip + ' 当前为演示模式：审查结果为本地示例数据。', 'info')
        : '';

      // 失败重试：保留上一次提交的参数
      var prefill = null;
      try {
        prefill = JSON.parse(sessionStorage.getItem('cp:last-scan') || 'null');
      } catch (e) {
        prefill = null;
      }
      var projectId=new URLSearchParams(location.hash.split('?')[1]||'').get('project');
      if(projectId){
        root.innerHTML='<p role="status">正在加载项目扫描配置…</p>';
        try{var project=await CodePilot.projectService.get(projectId);if(project.status!=='active')throw new Error('项目已归档，请先恢复项目。');prefill={url:project.url,viewports:project.viewports};var retryId=new URLSearchParams(location.hash.split('?')[1]||'').get('retry');if(retryId){var retry=await CodePilot.scanService.getScan(retryId);if(retry.projectId!==projectId)throw new Error('扫描不属于当前项目。');prefill={url:retry.url,viewports:retry.viewports,checks:retry.checks};}}
        catch(e){root.textContent=e.message;return;}
      }
      if(location.hash!==requestedHash)return;
      var prefillViewports = prefill && prefill.viewports ? prefill.viewports : null;
      var prefillChecks = prefill && prefill.checks ? prefill.checks : null;

      var viewportOptionsHtml = config.VIEWPORTS.map(function (vp) {
        var checked = (prefillViewports || config.DEFAULT_VIEWPORTS).indexOf(vp.id) !== -1;
        return '<label class="vp-option' + (checked ? ' is-selected' : '') + '">' +
          '<input type="checkbox" name="viewport" value="' + vp.id + '"' + (checked ? ' checked' : '') + '>' +
          '<span class="vp-option-title">' + ui.icon(vp.group === 'mobile' ? 'phone' : 'monitor') + ui.escapeHtml(vp.label) + '</span>' +
          '<span class="vp-option-size">' + ui.escapeHtml(vp.size) + '</span>' +
          '<span class="vp-selected" aria-hidden="true">' + ui.icon('check') + '</span></label>';
      }).join('');
      var moduleChecks = config.CHECK_TYPES.filter(function (ct) {
        return designMode ? ct.module === 'design' : ct.module !== 'design';
      });
      var moduleDefaults = moduleChecks.filter(function (ct) { return ct.available !== false; }).map(function (ct) { return ct.id; });
      var validPrefill = prefillChecks && prefillChecks.some(function (id) {
        return moduleDefaults.indexOf(id) !== -1;
      }) ? prefillChecks : null;
      var checkIcons = {'layout-overflow':'overflow','element-out-of-bounds':'bounds',occlusion:'layers','responsive-anomaly':'responsive',
        'text-clipping':'doc','media-sizing':'bounds','resource-failures':'alert','scroll-anomaly':'overflow',
        'box-model':'layers','table-overflow':'list','click-target':'scan','motion-focus':'eye',
        'template-aesthetic':'eye','ai-style-signals':'layers','axe-accessibility':'accessibility'};
      var checkOptionsHtml = moduleChecks.map(function (ct) {
        var available = ct.available !== false;
        var checked = available && (validPrefill || moduleDefaults).indexOf(ct.id) !== -1;
        return '<label class="checkbox check-choice' + (available ? '' : ' is-disabled') + '">' +
          '<input type="checkbox" name="check" value="' + ct.id + '"' + (checked ? ' checked' : '') + (available ? '' : ' disabled') + '>' +
          '<span class="check-drawing" aria-hidden="true">' + ui.icon(checkIcons[ct.id] || 'eye') + '</span>' +
          '<span class="checkbox-body"><span class="checkbox-title">' + ui.escapeHtml(ct.label) + (available ? '' : ' <span class="badge badge--muted">待实现</span>') + '</span>' +
          '<span class="checkbox-desc">' + ui.escapeHtml(ct.desc) + '</span></span></label>';
      }).join('');
      var simulation = config.DEMO_MODE ? '<div class="field"><label class="field-label" for="scan-simulate">演示异常</label>' +
        '<select class="select" id="scan-simulate"><option value="none">正常流程</option><option value="unreachable">模拟不可访问</option><option value="timeout">模拟超时</option></select></div>' : '';
      root.innerHTML = '<div class="page scan-workspace">' +
        '<header class="page-header scan-intro"><div><span class="eyebrow">' + (designMode ? 'DESIGN REVIEW' : 'LAYOUT REVIEW') + '</span><h1 class="page-title">' + moduleTitle + '</h1>' +
        '<p class="page-sub">' + moduleIntro + '</p></div>' +
        '<span class="inspection-mark" aria-hidden="true">' + ui.icon('logo') + '</span></header>' + demoBanner +
        '<form id="new-scan-form" class="scan-sheet" novalidate>' +
        '<section class="sheet-row"><span class="sheet-step" aria-hidden="true">01</span><div class="sheet-content">' +
        '<div class="field"><label class="field-label" for="scan-name">审查名称</label>' +
        '<input class="input" id="scan-name" maxlength="120" placeholder="选填，默认使用网站地址"></div>' +
        '<div class="field"><label class="field-label" for="scan-url">页面地址</label>' +
        '<div class="scan-url-row"><input class="input" id="scan-url" name="url" type="url" inputmode="url" autocomplete="url" placeholder="请填写你要检查的页面 URL" value="' +
        ui.escapeHtml(prefill && prefill.url ? prefill.url : '') + '" aria-describedby="url-hint url-error" required></div>' +
        '<span class="field-hint" id="url-hint">默认检查公网 HTTP/HTTPS 页面，仅限你有权访问的网址。</span>' +
        '<span class="field-error" id="url-error" role="alert" hidden></span></div>' +
        '<div class="scan-upload-row"><div class="scan-screenshot-group">' +
        '<a class="screenshot-entry" href="#/scan/upload"><img src="assets/icons/screenshot-upload-entry.png" alt="" width="24" height="24"><span>截图上传</span></a>' +
        '<span class="scan-thumbnail-slot" aria-hidden="true"></span></div>' +
        '<button class="screenshot-entry html-upload-entry" type="button" id="choose-html-btn">' + ui.icon('doc') + '<span>HTML 文件上传</span></button>' +
        '<button class="screenshot-entry html-clear-entry" type="button" id="clear-html-btn" hidden>清除</button>' +
        '<input type="file" id="scan-html-file" accept=".html,text/html" hidden></div>' +
        '<span class="field-hint" id="html-source-hint">仅支持单个 HTML。样式、脚本和图片请内联，或使用允许访问的 HTTP/HTTPS 地址；本地相对资源不会随文件上传。</span>' +
        '<span class="field-hint" id="source-indicator" aria-live="polite">当前来源：页面 URL。</span>' +
        '<span class="field-hint" id="html-file-status" role="status" hidden></span></div></section>' +
        '<section class="sheet-row"><span class="sheet-step" aria-hidden="true">02</span><div class="sheet-content">' +
        '<div class="sheet-section-head"><h2 class="field-label" id="viewport-label">对比哪些屏幕？</h2><span class="sheet-note">可多选</span></div>' +
        '<div class="viewport-grid" role="group" aria-labelledby="viewport-label">' + viewportOptionsHtml + '</div>' +
        '<span class="field-error" id="viewport-error" role="alert" hidden></span></div></section>' +
        '<section class="sheet-row"><span class="sheet-step" aria-hidden="true">03</span><div class="sheet-content">' +
        '<div class="sheet-section-head"><h2 class="field-label" id="check-label">这次检查什么？</h2><span class="sheet-note">可多选</span></div>' +
        (designMode ? '<p class="field-hint">可选 4 项同质化检查与 1 项无障碍检查；标注“待实现”的选项暂不可用。</p>' : '') +
        '<div class="check-grid" role="group" aria-labelledby="check-label">' + checkOptionsHtml + '</div>' +
        '<span class="field-error" id="check-error" role="alert" hidden></span></div></section>' +
        '<footer class="sheet-footer"><div><span class="selection-summary" id="selection-summary" aria-live="polite"></span>' +
        '</div><div class="sheet-actions">' +
        '<button class="btn btn--ghost" type="button" id="cancel-scan-btn">返回</button>' +
        '<button class="btn btn--primary" type="submit" id="start-scan-btn">' + ui.icon('scan') + '开始审查</button></div></footer>' +
        simulation + '</form>' +
        '<details class="scan-boundary"><summary>开始前需要知道什么？</summary>' +
        '<p>只读取页面，不登录、不点击、不提交任何数据。页面需要登录或交互后才出现的内容不在本次覆盖范围内。</p>' +
        '<p>' + (designMode ? '设计规则只报告可观测信号，不能鉴定页面是否由 AI 生成。无障碍检查覆盖 WCAG 2.1 A/AA 的自动化规则；每个视口检测首个采样状态，键盘操作与读屏体验仍需人工验证。' : '手机视口会使用移动端浏览器参数渲染；遮挡和跨视口比较仍需结合截图复核。') + '</p>' +
        '<p>结果保存在本机，不泄露个人资料，也不修改网站。公网模式仅允许 80/443 端口；检查本机页面需通过 -AllowLoopback 启动。</p></details></div>';

      bindForm(root);
      if(projectId){root.querySelector('#choose-html-btn').disabled=true;root.querySelector('#choose-html-btn').title='项目扫描使用网站 URL';}
    }
  };

  function setFieldError(el, input, message) {
    el.textContent = message;
    el.hidden = false;
    if (input) {
      input.setAttribute('aria-invalid', 'true');
    }
  }

  function clearFieldError(el, input) {
    el.hidden = true;
    el.textContent = '';
    if (input) {
      input.removeAttribute('aria-invalid');
    }
  }

  function bindForm(root) {
    var form = ui.$('#new-scan-form', root);
    var urlInput = ui.$('#scan-url', root);
    var urlError = ui.$('#url-error', root);
    var viewportError = ui.$('#viewport-error', root);
    var checkError = ui.$('#check-error', root);
    var submitBtn = ui.$('#start-scan-btn', root);
    var cancelBtn = ui.$('#cancel-scan-btn', root);
    var htmlFileInput = ui.$('#scan-html-file', root);
    var htmlFileStatus = ui.$('#html-file-status', root);
    var sourceIndicator = ui.$('#source-indicator', root);
    var htmlClearBtn = ui.$('#clear-html-btn', root);
    var selectedHtml = null;
    var submitting = false;

    function renderSource() {
      if (selectedHtml) {
        var kb = Math.max(1, Math.round(selectedHtml.size / 1024));
        htmlFileStatus.hidden = false;
        htmlFileStatus.textContent = '已选择：' + selectedHtml.name + '（' + kb + ' KB）';
        htmlClearBtn.hidden = false;
        sourceIndicator.textContent = '当前来源：本地 HTML 文件。将按所选视口与检查项做真实审查；文件上传到本机，审查结束按保留期清理。';
        sourceIndicator.classList.add('is-html-source');
      } else {
        htmlFileStatus.hidden = true;
        htmlFileStatus.textContent = '';
        htmlClearBtn.hidden = true;
        sourceIndicator.textContent = '当前来源：页面 URL。';
        sourceIndicator.classList.remove('is-html-source');
      }
    }

    function clearHtml() {
      selectedHtml = null;
      htmlFileInput.value = '';
      renderSource();
    }

    function pickFile(file) {
      if (!file) return;
      if (!/\.html?$/i.test(file.name)) {
        clearHtml();
        htmlFileStatus.hidden = false;
        htmlFileStatus.textContent = '请选择单个 .html 或 .htm 文件。';
        return;
      }
      if (file.size > 5 * 1024 * 1024) {
        clearHtml();
        htmlFileStatus.hidden = false;
        htmlFileStatus.textContent = 'HTML 文件不能超过 5 MiB。';
        return;
      }
      selectedHtml = file;
      // URL 与 HTML 互斥：选择文件后清空 URL，避免误提交两个来源。
      urlInput.value = '';
      clearFieldError(urlError, urlInput);
      clearFieldError(viewportError, null);
      renderSource();
    }

    ui.$('#choose-html-btn', root).addEventListener('click', function () {
      htmlFileInput.click();
    });
    htmlClearBtn.addEventListener('click', clearHtml);
    htmlFileInput.addEventListener('change', function () {
      pickFile(htmlFileInput.files && htmlFileInput.files[0]);
    });
    urlInput.addEventListener('input', function () {
      if (selectedHtml && urlInput.value.trim()) {
        // 反向互斥：开始输入 URL 即放弃已选文件。
        clearHtml();
      }
    });
    renderSource();

    if (!config.DEMO_MODE) {
      var simulation = ui.$('#scan-simulate', root);
      if (simulation) simulation.closest('.field').hidden = true;
    }

    // 视口选中样式同步
    ui.$$('.vp-option', root).forEach(function (label) {
      var input = label.querySelector('input');
      var sync = function () {
        label.classList.toggle('is-selected', input.checked);
      };
      input.addEventListener('change', sync);
    });

    var syncSummary = function () {
      var vpCount = ui.$$('input[name="viewport"]:checked', root).length;
      var checkCount = ui.$$('input[name="check"]:checked', root).length;
      ui.$('#selection-summary', root).textContent = vpCount + ' 个视口 · ' + checkCount + ' 项检查';
    };
    form.addEventListener('change', syncSummary);
    syncSummary();
    if (!config.DEMO_MODE) {
      CodePilot.api.request('/health').then(function (health) {
        var hint = root.querySelector('#url-hint');
        if (hint && health.allowLoopback) hint.textContent = '本机页面检查已开启。也可检查你有权访问的公网网址。';
      }).catch(function () { /* Route-level connection errors are handled by the router. */ });
    }

    // URL 实时校验
    var validateUrl = function () {
      var value = urlInput.value.trim();
      if (!value) {
        setFieldError(urlError, urlInput, '请输入目标 URL。');
        return false;
      }
      if (!ui.isHttpUrl(value)) {
        setFieldError(urlError, urlInput, 'URL 格式不正确，请输入以 http:// 或 https:// 开头的完整网址。');
        return false;
      }
      clearFieldError(urlError, urlInput);
      return true;
    };

    urlInput.addEventListener('blur', validateUrl);
    urlInput.addEventListener('input', function () {
      if (!urlError.hidden) {
        validateUrl();
      }
    });

    var collect = function () {
      var viewports = ui
        .$$('input[name="viewport"]:checked', root)
        .map(function (el) {
          return el.value;
        });
      var checks = ui
        .$$('input[name="check"]:checked', root)
        .map(function (el) {
          return el.value;
        });
      return { viewports: viewports, checks: checks };
    };

    form.addEventListener('submit', function (event) {
      event.preventDefault();
      if (submitting) return;

      var urlOk = selectedHtml ? true : validateUrl();
      var picked = collect();
      var formOk = true;

      if (!picked.viewports.length) {
        setFieldError(viewportError, null, '请至少选择一个视口。');
        formOk = false;
      } else {
        clearFieldError(viewportError, null);
      }

      if (!picked.checks.length) {
        setFieldError(checkError, null, '请至少选择一个检查项。');
        formOk = false;
      } else {
        clearFieldError(checkError, null);
      }

      if (!urlOk || !formOk) {
        ui.toast('请先修正表单中的问题。', 'warn');
        return;
      }

      var simulate = config.DEMO_MODE ? ui.$('#scan-simulate', root).value : 'none';

      submitting = true;
      submitBtn.disabled = true;
      submitBtn.setAttribute('aria-busy', 'true');
      submitBtn.innerHTML = '<span class="spinner"></span>' + (selectedHtml ? '正在上传并创建任务…' : '正在创建任务…');

      var restore = function () {
        submitting = false;
        submitBtn.disabled = false;
        submitBtn.removeAttribute('aria-busy');
        submitBtn.innerHTML = ui.icon('scan') + '开始审查';
      };

      var request = selectedHtml
        ? CodePilot.scanService.createHtmlScan({
            file: selectedHtml,
            name: ui.$('#scan-name', root).value.trim(),
            viewports: picked.viewports,
            checks: picked.checks
          })
        : CodePilot.scanService.createScan({ projectId:new URLSearchParams(location.hash.split('?')[1]||'').get('project'), name: ui.$('#scan-name', root).value.trim(), url: urlInput.value.trim(), viewports: picked.viewports, checks: picked.checks, simulate: simulate });

      request
        .then(function (scan) {
          try {
            sessionStorage.setItem(
              'cp:last-scan',
              JSON.stringify({ url: scan.url, source: scan.inputSource || 'url', viewports: picked.viewports, checks: picked.checks })
            );
          } catch (e) {
            /* 忽略存储失败 */
          }
          CodePilot.store.setPendingScan(scan);
          location.hash = '#/scan/progress';
        })
        .catch(function (err) {
          restore();
          ui.toast(err && err.message ? err.message : '创建扫描任务失败，请重试。', 'err');
        });
    });

    cancelBtn.addEventListener('click', function () {
      location.hash = '#/dashboard';
    });
  }
})(window);
