/* CodePilot Frontend Inspector — 报告服务 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var config = CodePilot.config;

  var SEVERITY_ORDER = ['critical', 'high', 'medium', 'low'];

  var reportService = (CodePilot.reportService = {
    /** 获取报告 { scan, findings } */
    getReport: function (scanId) {
      var scan = CodePilot.store.getScan(scanId);
      if (!scan && config.DEMO_MODE) {
        return Promise.resolve(null);
      }
      if (config.DEMO_MODE) {
        return Promise.resolve({
          scan: scan,
          findings: CodePilot.store.getFindings(scanId)
        });
      }
      return CodePilot.api.request('/scans/' + encodeURIComponent(scanId) + '/report');
    },

    getFindings: function (scanId) {
      return CodePilot.store.getFindings(scanId);
    },

    /** 统计：总数 / 严重程度 / 类型 / 视口组 / 验证状态 */
    statsFor: function (findings) {
      var stats = {
        total: findings.length,
        bySeverity: { critical: 0, high: 0, medium: 0, low: 0 },
        byType: {},
        byViewportGroup: { desktop: 0, mobile: 0 },
        verified: { passed: 0, failed: 0, unverified: 0 }
      };
      findings.forEach(function (f) {
        stats.bySeverity[f.severity] = (stats.bySeverity[f.severity] || 0) + 1;
        stats.byType[f.type] = (stats.byType[f.type] || 0) + 1;
        if (f.viewport) {
          var group = String(f.viewport.id).indexOf('mobile') === 0 ? 'mobile' : 'desktop';
          stats.byViewportGroup[group] += 1;
        }
        var st = CodePilot.store.findingState(f.id);
        if (st.verification) {
          stats.verified[st.verification.status] = (stats.verified[st.verification.status] || 0) + 1;
        }
      });
      return stats;
    },

    /** 严重程度排序权重 */
    severityWeight: function (severity) {
      var idx = SEVERITY_ORDER.indexOf(severity);
      return idx === -1 ? 99 : idx;
    },

    SEVERITY_ORDER: SEVERITY_ORDER,

    latestScan: function () {
      var scans = CodePilot.store.getScans();
      return scans.length ? scans[0] : null;
    }
  });
})(window);
