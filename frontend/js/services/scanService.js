/* CodePilot Frontend Inspector — 扫描服务 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var config = CodePilot.config;
  var ui = CodePilot.ui;

  /** 扫描阶段（策划案 4.3：准备页面 → 检查视口 → 分析布局 → 汇总报告） */
  var STAGES = [
    { key: 'prepare', label: '准备页面', detail: '加载目标页面与依赖资源' },
    { key: 'viewport', label: '检查视口', detail: '在所选视口下采集布局信息' },
    { key: 'layout', label: '分析布局', detail: '运行所选检测规则并收集证据' },
    { key: 'summary', label: '汇总报告', detail: '生成问题列表与证据摘要' }
  ];

  function hostNameFromUrl(url) {
    try {
      return new URL(url).host;
    } catch (e) {
    return url;
  }
}

  var scanService = (CodePilot.scanService = {
    STAGES: STAGES,

    /** 创建扫描。input: { url, viewports:[id], checks:[id], simulate: 'none'|'unreachable'|'timeout' } */
    createScan: function (input) {
      if (config.DEMO_MODE) {
        return new Promise(function (resolve) {
          var scan = {
            id: 'scan-' + Date.now(),
            name: hostNameFromUrl(input.url) + '（演示）',
            url: String(input.url).trim(),
            status: 'queued',
            findingsCount: 0,
            fixVerifiedCount: 0,
            viewports: input.viewports.slice(),
            checks: input.checks.slice(),
            createdAt: new Date().toISOString(),
            simulate: input.simulate || 'none',
            demo: true
          };
          setTimeout(function () {
            resolve(scan);
          }, 320);
        });
      }
      return CodePilot.api.request('/scans', {
        method: 'POST',
        body: JSON.stringify({ projectId: input.projectId || null, name: input.name || '', url: input.url, viewports: input.viewports, checks: input.checks })
      });
    },

    getScan: function (scanId) {
      return config.DEMO_MODE ? Promise.resolve(CodePilot.store.getScan(scanId)) : CodePilot.api.request('/scans/' + encodeURIComponent(scanId));
    },

    /**
     * 上传单个 HTML 文件并创建真实审查任务。
     * input: { file: File, name, viewports:[id], checks:[id] }
     */
    createHtmlScan: function (input) {
      if (config.DEMO_MODE) {
        return Promise.reject(new Error('演示模式不支持 HTML 上传，请连接真实后端。'));
      }
      if (!input || !input.file) {
        return Promise.reject(new Error('请先选择 HTML 文件。'));
      }
      var form = new FormData();
      form.append('name', input.name || '');
      form.append('viewports', JSON.stringify(input.viewports || []));
      form.append('checks', JSON.stringify(input.checks || []));
      form.append('file', input.file, input.file.name);
      return CodePilot.api.request('/html-scans', { method: 'POST', body: form });
    },

    cancelScan: function (scanId) {
      return CodePilot.api.request('/scans/' + encodeURIComponent(scanId) + '/cancel', { method: 'POST' });
    },

    getHistory: function () {
      return CodePilot.store.getScans();
    },

    /** 扫描成功后生成问题列表（Mock：从模板派生） */
    buildFindings: function (scan) {
      var mock = CodePilot.mockData;
      var preset = mock.findingsByScan[scan.id];
      if (preset) {
        return preset.map(function (f) {
          return ui.clone(f);
        });
      }

      // 演示：健康页面（落地页）不产生问题
      if (/landing|healthy/i.test(scan.url)) {
        return [];
      }

      var selectedGroups = {};
      scan.viewports.forEach(function (vpId) {
        var vp = mock.viewportOf(vpId);
        selectedGroups[vp.group] = true;
      });

      var templates = mock.findingsByScan['scan-demo-product'] || [];
      var findings = [];
      templates.forEach(function (f, index) {
        if (scan.checks.indexOf(f.type) === -1) {
          return;
        }
        var group = f.viewport ? f.viewport.id.split('-')[0] : 'desktop';
        var groupKey = group === 'mobile' ? 'mobile' : 'desktop';
        if (!selectedGroups[groupKey]) {
          return;
        }
        var copy = ui.clone(f);
        copy.scanId = scan.id;
        copy.url = scan.url;
        copy.createdAt = new Date().toISOString();
        copy.id = f.id; // 演示：沿用模板 ID 以匹配修复/验证样例
        findings.push(copy);
      });
      return findings;
    }
  });
})(window);
