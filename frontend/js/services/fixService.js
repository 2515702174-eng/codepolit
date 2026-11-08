/* CodePilot Frontend Inspector — 修复与验证服务（Mock） */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var config = CodePilot.config;
  var mock = null;

  function mockData() {
    if (!mock) {
      mock = CodePilot.mockData;
    }
    return mock;
  }

  function wait(ms) {
    return new Promise(function (resolve) {
      setTimeout(resolve, ms);
    });
  }

  var fixService = (CodePilot.fixService = {
    /** 生成修复建议。opts.forceFail 用于演示“生成失败”状态 */
    suggestFix: function (finding, opts) {
      var options = opts || {};
      if (config.DEMO_MODE) {
        return wait(900).then(function () {
          if (options.forceFail) {
            throw new Error('演示异常：本次生成被模拟为失败，可关闭“模拟生成失败”后重试。');
          }
          var presets = mockData().fixById;
          var fix = presets[finding.id]
            ? CodePilot.ui.clone(presets[finding.id])
            : mockData().genericFix(finding);
          fix.generatedAt = new Date().toISOString();
          fix.demo = true;
          return fix;
        });
      }
      return CodePilot.api.request('/findings/' + encodeURIComponent(finding.id) + '/suggest-fix', {
        method: 'POST'
      });
    },

    /** 验证候选修复（Mock 延迟后返回演示结论） */
    verifyFix: function (finding, fix) {
      if (config.DEMO_MODE) {
        return wait(1500).then(function () {
          var presets = mockData().verificationByFinding;
          var record = presets[finding.id]
            ? CodePilot.ui.clone(presets[finding.id])
            : mockData().genericVerification(finding);
          record.fixId = fix && fix.id ? fix.id : 'fix-' + finding.id;
          record.testedAt = new Date().toISOString();
          record.demo = true;
          return record;
        });
      }
      return CodePilot.api.request('/fixes/' + encodeURIComponent(fix.id) + '/verify', {
        method: 'POST'
      });
    },

    /** 拼接可复制的补丁文本（演示） */
    patchText: function (fix) {
      if (!fix || !fix.diff) {
        return '';
      }
      var lines = [];
      lines.push('--- ' + (fix.diff.file || '').trim());
      if (fix.diff.hunkHeader) {
        lines.push(fix.diff.hunkHeader);
      }
      (fix.diff.lines || []).forEach(function (line) {
        var marker = line.type === 'add' ? '+' : line.type === 'del' ? '-' : ' ';
        lines.push(marker + line.text);
      });
      return lines.join('\n');
    },

    /** 更新问题的修复/验证状态 */
    setFix: function (findingId, fix, fixState) {
      var st = CodePilot.store.findingState(findingId);
      st.fix = fix;
      st.fixState = fixState || 'ready';
    },

    setFixState: function (findingId, fixState) {
      CodePilot.store.findingState(findingId).fixState = fixState;
    },

    setVerification: function (findingId, verification) {
      var st = CodePilot.store.findingState(findingId);
      st.verification = verification;
      st.verifyState = 'none';
    },

    setVerifyRunning: function (findingId) {
      CodePilot.store.findingState(findingId).verifyState = 'running';
    }
  });
})(window);
