/* CodePilot Frontend Inspector — 应用状态 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});

  var state = {
    /** 历史扫描（含演示样例） */
    scans: [],
    /** 当前报告对应的扫描 */
    currentScanId: null,
    /** 进行中/待完成的扫描（进度页使用） */
    pendingScan: null,
    /** 已生成的扫描结果：scanId -> findings[] */
    findingsByScan: {},
    /** 问题级交互状态：findingId -> { viewed, fixState, fix, verification } */
    findingState: {}
  };

  function findingStateOf(id) {
    if (!state.findingState[id]) {
      state.findingState[id] = {
        viewed: false,
        fixState: 'none', // none | generating | failed | ready | accepted | rejected
        fix: null,
        verification: null,
        verifyState: 'none' // none | running
      };
    }
    return state.findingState[id];
  }

  var store = (CodePilot.store = {
    state: state,

    init: function () {
      var mock = CodePilot.mockData;
      state.scans = CodePilot.config.DEMO_MODE ? mock.demoScans.map(function (s) {
        return CodePilot.ui.clone(s);
      }) : [];
      state.currentScanId = null;
      state.pendingScan = null;
      state.findingsByScan = {};
      state.findingState = {};
      if (!CodePilot.config.DEMO_MODE) {
        try {
          state.currentScanId = sessionStorage.getItem('cp:current');
          state.pendingScan = JSON.parse(sessionStorage.getItem('cp:pending') || 'null');
        } catch (e) { state.pendingScan = null; }
      }
    },

    refresh: function () {
      if (CodePilot.config.DEMO_MODE) return Promise.resolve();
      return CodePilot.api.request('/history').then(function (data) { state.scans = data.items; });
    },

    loadReport: function (id) {
      if (CodePilot.config.DEMO_MODE || !id) return Promise.resolve();
      return CodePilot.api.request('/scans/' + encodeURIComponent(id) + '/report').then(function (data) {
        store.addScan(data.scan);
        store.setFindings(id, data.findings);
        return data;
      });
    },

    getScans: function () {
      return state.scans;
    },

    getScan: function (scanId) {
      for (var i = 0; i < state.scans.length; i++) {
        if (state.scans[i].id === scanId) {
          return state.scans[i];
        }
      }
      return null;
    },

    getCurrentScan: function () {
      return state.currentScanId ? this.getScan(state.currentScanId) : null;
    },

    setCurrentScan: function (scanId) {
      state.currentScanId = scanId;
      try { sessionStorage.setItem('cp:current', scanId); } catch (e) {}
    },

    addScan: function (scan) {
      state.scans = state.scans.filter(function (s) { return s.id !== scan.id; });
      state.scans.unshift(scan);
      return scan;
    },

    getPendingScan: function () {
      return state.pendingScan;
    },

    setPendingScan: function (scan) {
      state.pendingScan = scan;
      try { sessionStorage.setItem('cp:pending', JSON.stringify(scan)); } catch (e) {}
    },

    clearPendingScan: function () {
      state.pendingScan = null;
      try { sessionStorage.removeItem('cp:pending'); } catch (e) {}
    },

    /** 获取某次扫描的问题列表 */
    getFindings: function (scanId) {
      if (state.findingsByScan[scanId]) {
        return state.findingsByScan[scanId];
      }
      if (!CodePilot.config.DEMO_MODE) return [];
      var mock = CodePilot.mockData;
      var preset = mock.findingsByScan[scanId];
      if (preset) {
        state.findingsByScan[scanId] = preset.map(function (f) {
          return Object.assign({}, f);
        });
        return state.findingsByScan[scanId];
      }
      return [];
    },

    /** 保存新扫描产生的结果 */
    setFindings: function (scanId, findings) {
      state.findingsByScan[scanId] = findings;
    },

    findingState: findingStateOf,

    /** 清空全部演示会话数据（设置页“重置演示数据”） */
    reset: function () {
      this.init();
    }
  });
})(window);
