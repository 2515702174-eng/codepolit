/* CodePilot Frontend Inspector — 应用启动 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});
  var ui = CodePilot.ui;
  var config = CodePilot.config;

  var app = (CodePilot.app = {
    openDrawer: function () {},
    closeDrawer: function () {}
  });

  // 顶栏右侧用户入口：头像（用户名首字符）+ 用户名/ID，点击进入个人中心。
  app.renderUserChip = function () {
    var chip = document.getElementById('user-chip');
    if (!chip) return;
    var user = CodePilot.user;
    if (!user) {
      chip.hidden = true;
      chip.removeAttribute('aria-label');
      return;
    }
    var name = String(user.username || '');
    chip.hidden = false;
    chip.innerHTML =
      '<span class="user-avatar" aria-hidden="true">' + ui.escapeHtml(name.slice(0, 1).toUpperCase()) + '</span>' +
      '<span class="user-name">' + ui.escapeHtml(name) + '</span>';
    chip.setAttribute('aria-label', '个人中心：' + name);
    chip.title = '个人中心 · ' + name;
  };

  // P1 → P2 背景形变。SVG 路径不参与布局，也不接收指针事件。
  app.playWorkspaceMorph = function () {
    if (!config.ENABLE_WORKSPACE_MORPH) return;
    if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.querySelectorAll('.workspace-morph animate[data-morph]').forEach(function (animation, index) {
      window.setTimeout(function () {
        if (typeof animation.beginElement === 'function') animation.beginElement();
      }, index % 2 ? 24 : 0);
    });
  };

  function init() {
    document.body.classList.toggle('is-standalone', !location.hash || /^#\/(start|editor-2d)(\?|$)/.test(location.hash));
    document.body.classList.toggle('workspace-morph-disabled', !config.ENABLE_WORKSPACE_MORPH);

    // 首屏即进入登录/注册时，先隐藏工作台外壳，避免侧边栏闪现
    if (/^#\/(login|register)$/.test(location.hash)) {
      document.body.classList.add('is-auth');
    }

    // 初始化演示数据（历史扫描样例）
    CodePilot.store.init();

    var sidebar = document.getElementById('sidebar');
    var overlay = document.getElementById('drawer-overlay');
    var toggle = document.getElementById('menu-toggle');
    var topbarDemo = document.getElementById('topbar-demo');
    var sidebarDemo = document.getElementById('sidebar-demo');

    // Share the same drawn icons between navigation, page tools and the brand.
    var navigationIcons = { projects:'folder', dashboard:'chart', 'scan-new':'scan', 'scan-design':'fields', 'screenshot-images':'screenshotUpload', 'backend-review':'shield', 'backend-reliability':'database', report:'doc', fix:'wrench', verification:'shield', history:'clock', settings:'settings' };
    Object.keys(navigationIcons).forEach(function (key) {
      var link = document.querySelector('[data-nav="' + key + '"]');
      if (!link) return;
      var oldIcon = link.querySelector('svg');
      if (oldIcon) oldIcon.remove();
      link.insertAdjacentHTML('afterbegin', ui.icon(navigationIcons[key]));
    });
    if (toggle) toggle.innerHTML = ui.icon('menu');

    // 演示标识：页面显著位置（顶栏 + 侧边栏）
    if (config.DEMO_MODE) {
      if (topbarDemo) {
        topbarDemo.innerHTML = ui.demoTag(true);
      }
      if (sidebarDemo) {
        sidebarDemo.innerHTML = ui.demoTag(true);
      }
      document.querySelector('.version-chip').textContent = 'v' + config.VERSION + ' · frontend-mock';
    } else if (topbarDemo) {
      if (sidebarDemo) sidebarDemo.innerHTML = '<span class="mode-label">本地工作台</span>';
      document.querySelector('.version-chip').textContent = 'v' + config.VERSION;
      document.querySelectorAll('[data-nav="fix"], [data-nav="verification"]').forEach(function (el) { el.hidden = true; });
      document.querySelector('meta[name="description"]').content = 'CodePilot 前端网页布局审查工具，提供多视口检测与真实截图证据。';
    }
    app.renderUserChip();

    var closeDrawer = function () {
      if (!sidebar) {
        return;
      }
      sidebar.classList.remove('is-open');
      if (overlay) {
        overlay.classList.remove('is-open');
        overlay.setAttribute('aria-hidden', 'true');
      }
      if (toggle) {
        toggle.setAttribute('aria-expanded', 'false');
        toggle.setAttribute('aria-label', '打开导航');
      }
    };

    var openDrawer = function () {
      if (!sidebar) {
        return;
      }
      sidebar.classList.add('is-open');
      if (overlay) {
        overlay.classList.add('is-open');
        overlay.setAttribute('aria-hidden', 'false');
      }
      if (toggle) {
        toggle.setAttribute('aria-expanded', 'true');
        toggle.setAttribute('aria-label', '关闭导航');
      }
      var first = sidebar.querySelector('.nav-item');
      if (first) {
        first.focus();
      }
    };

    app.openDrawer = openDrawer;
    app.closeDrawer = closeDrawer;

    if (toggle) {
      toggle.addEventListener('click', function () {
        if (sidebar.classList.contains('is-open')) {
          closeDrawer();
        } else {
          openDrawer();
        }
      });
    }

    if (overlay) {
      overlay.addEventListener('click', closeDrawer);
    }

    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' || event.key === 'Esc') {
        closeDrawer();
      }
    });

    if (sidebar) {
      sidebar.addEventListener('click', function (event) {
        if (event.target.closest('.nav-item')) {
          closeDrawer();
        }
      });
    }

    CodePilot.router.start();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window);
