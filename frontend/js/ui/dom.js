/* CodePilot Frontend Inspector — DOM 工具 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});

  var ui = (CodePilot.ui = CodePilot.ui || {});

  /** 单查询 */
  ui.$ = function (sel, root) {
    return (root || document).querySelector(sel);
  };

  /** 多查询（返回数组） */
  ui.$$ = function (sel, root) {
    return Array.prototype.slice.call((root || document).querySelectorAll(sel));
  };

  /** HTML 转义 */
  ui.escapeHtml = function (value) {
    return String(value == null ? '' : value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  };

  /** 事件委托：root 上监听，命中 [data-action] 时回调 */
  ui.delegate = function (root, eventName, actionName, handler) {
    root.addEventListener(eventName, function (event) {
      var target = event.target.closest('[data-action="' + actionName + '"]');
      if (!target || !root.contains(target)) {
        return;
      }
      handler(event, target);
    });
  };

  /** 时间格式：2026-10-20 14:32 */
  ui.fmtDateTime = function (iso) {
    if (!iso) {
      return '—';
    }
    var d = new Date(iso);
    if (isNaN(d.getTime())) {
      return iso;
    }
    var pad = function (n) {
      return n < 10 ? '0' + n : '' + n;
    };
    return (
      d.getFullYear() +
      '-' +
      pad(d.getMonth() + 1) +
      '-' +
      pad(d.getDate()) +
      ' ' +
      pad(d.getHours()) +
      ':' +
      pad(d.getMinutes())
    );
  };

  /** 时长：2.4s / 1m 05s */
  ui.fmtDuration = function (ms) {
    if (!ms || ms < 0) {
      return '—';
    }
    if (ms < 1000) {
      return Math.round(ms) + 'ms';
    }
    var s = ms / 1000;
    if (s < 60) {
      return (Math.round(s * 10) / 10) + 's';
    }
    var m = Math.floor(s / 60);
    var rest = Math.round(s - m * 60);
    return m + 'm ' + (rest < 10 ? '0' + rest : rest) + 's';
  };

  /** 从 URL 提取主机名，失败返回原文 */
  ui.hostOf = function (url) {
    try {
      var u = new URL(url);
      return u.host;
    } catch (e) {
      return url;
    }
  };

  /** 判断是否为合法 http(s) URL */
  ui.isHttpUrl = function (value) {
    try {
      var u = new URL(String(value).trim());
      return u.protocol === 'http:' || u.protocol === 'https:';
    } catch (e) {
      return false;
    }
  };

  /** 深拷贝（演示数据隔离用；仅支持 JSON 可序列化结构） */
  ui.clone = function (value) {
    return JSON.parse(JSON.stringify(value));
  };
})(window);
