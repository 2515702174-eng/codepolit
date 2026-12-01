/* CodePilot Frontend Inspector — Hash 路由 */
(function (global) {
  'use strict';

  var CodePilot = (global.CodePilot = global.CodePilot || {});

  var ROUTES = [ {id:'start',path:'#/start'}, {id:'editor-2d',path:'#/editor-2d'},
    {id:'backend-reliability',path:'#/backend-reliability'},
    {id:'backend-review',path:'#/backend-review'},
    {id:'projects',path:'#/projects'},
    {id:'projects',path:'#/project'},
    {id:'projects',path:'#/project/new'},
    {id:'account',path:'#/account'},
    {id:'account',path:'#/login'},
    {id:'account',path:'#/register'},
    { id: 'dashboard', path: '#/dashboard' },
    { id: 'screenshot-images', path: '#/images' },
    { id: 'screenshot-upload', path: '#/scan/upload' },
    { id: 'scan-new', path: '#/scan/new' },
    { id: 'scan-design', path: '#/scan/design' },
    { id: 'scan-progress', path: '#/scan/progress' },
    { id: 'report', path: '#/report' },
    { id: 'fix', path: '#/fix' },
    { id: 'verification', path: '#/verification' },
    { id: 'history', path: '#/history' },
    { id: 'settings', path: '#/settings' }
  ];

  // 路由 id → 页面渲染对象 key（CodePilot.pages 中的键）
  var PAGE_KEY = { start:'start', 'editor-2d':'editor2d',
    'backend-reliability':'backendReview',
    'backend-review':'backendReview',
    projects:'projects',
    account:'account',
    dashboard: 'dashboard',
    'screenshot-images': 'screenshotImages',
    'screenshot-upload': 'screenshotUpload',
    'scan-new': 'newScan',
    'scan-design': 'newScan',
    'scan-progress': 'scanProgress',
    report: 'report',
    fix: 'fixReview',
    verification: 'verification',
    history: 'history',
    settings: 'settings'
  };

  // 导航高亮 key
  var NAV_KEY = { 'editor-2d':'editor-2d',
    'backend-reliability':'backend-reliability',
    'backend-review':'backend-review',
    projects:'projects',
    'screenshot-images': 'screenshot-images',
    'screenshot-upload': 'screenshot-images',
    dashboard: 'dashboard',
    'scan-new': 'scan-new',
    'scan-design': 'scan-design',
    'scan-progress': 'scan-new',
    report: 'report',
    fix: 'fix',
    verification: 'verification',
    history: 'history',
    settings: 'settings'
  };

  function findRoute(path) {
    for (var i = 0; i < ROUTES.length; i++) {
      if (ROUTES[i].path === path) {
        return ROUTES[i];
      }
    }
    return null;
  }

  var router = (CodePilot.router = {
    start: function () {
      var self = this;
      this.render();
      window.addEventListener('hashchange', function () {
        self.render();
      });
    },

    render: async function () {
      var renderId = this.renderId = (this.renderId || 0) + 1;
      var hash = location.hash;
      if (!hash || hash === '#' || hash === '#/') {
        history.replaceState(null, '', '#/start');
        hash = '#/start';
      }

      var path = hash.split('?')[0];
      if (!CodePilot.config.DEMO_MODE) {
        try { CodePilot.user=await CodePilot.api.request('/auth/me'); }
        catch(e) {
          if (e.status !== 401) {
            document.getElementById('view').textContent='无法连接后端：'+e.message;
            return;
          }
          CodePilot.user=null;
          CodePilot.clearAccountState();
          if (['#/login','#/register'].indexOf(path)===-1) {
            history.replaceState(null,'','#/login'); path='#/login';
          }
        }
        if (renderId !== this.renderId) return;
      }

      if (CodePilot.user && ['#/login','#/register'].indexOf(path)!==-1) {
        history.replaceState(null,'','#/start'); path='#/start';
      }

      // 每次渲染后同步顶栏用户入口（登录/退出后头像与用户名随之更新）
      if (CodePilot.app && CodePilot.app.renderUserChip) {
        CodePilot.app.renderUserChip();
      }

      var route = findRoute(path);

      // 守卫：扫描进度页需要存在进行中的任务
      if (route && route.id === 'scan-progress' && !CodePilot.store.getPendingScan()) {
        history.replaceState(null, '', '#/scan/new');
        path = '#/scan/new';
        route = findRoute(path);
      }

      // 未知路由：回到总览
      if (!route) {
        history.replaceState(null, '', '#/start');
        path = '#/start';
        route = findRoute(path);
      }

      // 未登录访问登录/注册页时切换到全屏账号界面（隐藏工作台外壳）
      var wasAuthScreen = document.body.classList.contains('is-auth');
      var authScreen = route.id === 'account' && !CodePilot.user;
      document.body.classList.toggle('is-auth', authScreen);
      var standalone = route.id === 'start' || route.id === 'editor-2d';
      document.body.classList.toggle('is-standalone', standalone);

      var page = CodePilot.pages[PAGE_KEY[route.id]];
      if (route.id==='account') page.title=CodePilot.user?'个人中心':(path==='#/register'?'注册':'登录');
      var view = document.getElementById('view');
      if (!page || !view) {
        return;
      }

      if (typeof this.pageCleanup === 'function') this.pageCleanup();
      this.pageCleanup = null;
      view.innerHTML = '';
      if (!CodePilot.config.DEMO_MODE && ['account','start','editor-2d'].indexOf(route.id)===-1) {
        view.innerHTML = '<div class="page"><p role="status">正在读取本地审查记录…</p></div>';
        try {
          await CodePilot.store.refresh();
          if (route.id === 'report') {
            await CodePilot.store.loadReport(CodePilot.store.state.currentScanId);
          } else if (route.id === 'dashboard' && CodePilot.store.getScans().length) {
            await CodePilot.store.loadReport(CodePilot.store.getScans()[0].id);
          }
        } catch (err) {
          if (renderId !== this.renderId) return;
          view.innerHTML = '<div class="page"><h1 class="page-title">无法读取后端</h1><p>' + CodePilot.ui.escapeHtml(err.message) + '</p><p>请通过 http://127.0.0.1:8000 打开工作台，并确认后端正在运行。</p><button class="btn btn--primary" id="retry-route">重试</button></div>';
          document.getElementById('retry-route').onclick = this.render.bind(this);
          return;
        }
        if (renderId !== this.renderId) return;
      }
      if (!CodePilot.config.DEMO_MODE && (route.id === 'fix' || route.id === 'verification')) {
        view.innerHTML = '<div class="page"><h1 class="page-title">后续阶段能力</h1><p>本版本提供真实布局检测、截图和报告，尚未接入自动修复与修复验证。</p><a class="btn btn--primary" href="#/report">返回审查报告</a></div>';
      } else {
        this.pageCleanup = page.render(view);
      }

      // 从账号页进入工作台时，让导航与工作区从画面两侧相向入场。
      if (wasAuthScreen && !authScreen && !standalone) {
        document.body.classList.remove('is-workspace-entering');
        void document.body.offsetWidth;
        document.body.classList.add('is-workspace-entering');
        if (CodePilot.app && CodePilot.app.playWorkspaceMorph) CodePilot.app.playWorkspaceMorph();
        window.setTimeout(function () { document.body.classList.remove('is-workspace-entering'); }, 420);
      }

      document.title = page.title + ' · CodePilot Frontend Inspector';
      var titleEl = document.getElementById('page-title');
      if (titleEl) {
        titleEl.textContent = page.title;
      }

      // 导航高亮
      var navKey = NAV_KEY[route.id];
      var items = document.querySelectorAll('.nav-item[data-nav]');
      for (var i = 0; i < items.length; i++) {
        if (items[i].getAttribute('data-nav') === navKey) {
          items[i].setAttribute('aria-current', 'page');
        } else {
          items[i].removeAttribute('aria-current');
        }
      }

      window.scrollTo(0, 0);

      // 移动端：切换页面后收起抽屉
      if (CodePilot.app && CodePilot.app.closeDrawer) {
        CodePilot.app.closeDrawer();
      }
    }
  });
})(window);
