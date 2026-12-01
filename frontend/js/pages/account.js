(function () {
  var cp=window.CodePilot, ui=cp.ui;
  cp.clearAccountState=function () {
    sessionStorage.removeItem('cp:current'); sessionStorage.removeItem('cp:pending');
    sessionStorage.removeItem('cp:last-scan'); cp.store.init();
  };

  function eyeIcon() {
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.8 12s3.2-5.2 9.2-5.2 9.2 5.2 9.2 5.2-3.2 5.2-9.2 5.2S2.8 12 2.8 12Z"/><circle cx="12" cy="12" r="2.5"/></svg>';
  }

  // 全屏账号界面：真实表单覆盖在 P1 几何背景上，不使用截图冒充交互。
  function authMarkup(register) {
    var title=register?'创建账号':'登录';
    var lead=register?'创建账号，开始网页审查或可视化搭建。':'登录后选择网页审查或可视化搭建。';
    var action=register?'注册并登录':'登录';
    var switchLead=register?'已有账号':'还没有账号？';
    var switchLink=register?'去登录':'创建新账号';
    var switchHref=register?'#/login':'#/register';
    var autocomplete=register?'new-password':'current-password';
    return '' +
      '<div class="auth-shell" data-auth-mode="'+(register?'register':'login')+'">' +
      '  <aside class="auth-visual">' +
      '    <p class="auth-visual-index">CODEPILOT · FRONTEND INSPECTOR</p>' +
      '    <div class="auth-visual-copy">' +
      '      <h2 class="auth-wordmark">CODEPILOT</h2>' +
      '      <div class="auth-product-line"><img class="auth-visual-logo" src="assets/logo/codepilot-logo.png" alt="" width="40" height="40"><span>可视化核验工具</span></div>' +
      '      <p class="auth-visual-note">多视口截图 · 几何证据 · 真实审查记录</p>' +
      '    </div>' +
      '  </aside>' +
      '  <main class="auth-panel" aria-label="'+(register?'创建账号':'登录')+'">' +
      '    <div class="auth-card">' +
      '      <form class="auth-form" id="account-form">' +
      '        <header class="auth-brand">' +
      '          <img class="auth-brand-logo" src="assets/logo/codepilot-logo.png" alt="" width="34" height="34">' +
      '          <span class="auth-brand-name">CodePilot</span>' +
      '        </header>' +
      '        <div class="auth-heading">' +
      '          <h1 class="auth-title">'+title+'</h1>' +
      '          <p class="auth-lead">'+lead+'</p>' +
      '        </div>' +
      '        <div class="auth-fields">' +
      '          <label class="auth-field"><input name="username" autocomplete="username" minlength="3" maxlength="254" placeholder=" " required><span class="auth-floating-label">邮箱或用户名</span>' +
      '            <span class="field-hint">新用户可使用邮箱注册；已有账户继续使用用户名登录</span>' +
      '          </label>' +
      '          <label class="auth-field auth-field--password"><input name="password" type="password" autocomplete="'+autocomplete+'" minlength="6" maxlength="12" pattern="(?=.*[a-z])(?=.*[A-Z])(?=.*\\d).{6,12}" title="6–12 位，需同时包含大写字母、小写字母和数字" placeholder=" " required><span class="auth-floating-label">密码</span>' +
      '            <button class="auth-password-toggle" type="button" aria-label="显示密码" aria-pressed="false">'+eyeIcon()+'</button>' +
      '            <span class="field-hint">6–12 位，同时包含大写字母、小写字母和数字</span>' +
      '          </label>' +
      '          <p id="account-error" class="auth-error" role="alert"></p>' +
      '        </div>' +
      '        <button class="btn btn--primary auth-submit" type="submit">'+action+'</button>' +
      '        <p class="auth-switch">'+switchLead+' <a href="'+switchHref+'">'+switchLink+'</a></p>' +
      '        <footer class="auth-meta"><span>v'+cp.config.VERSION+'</span><span>本地运行</span><span>仅本机可见</span></footer>' +
      '      </form>' +
      '    </div>' +
      '  </main>' +
      '</div>';
  }

  function prefersReducedMotion() {
    return window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function leaveAuth(target) {
    var shell=document.querySelector('.auth-shell');
    if (!shell || prefersReducedMotion()) { navigate(target); return; }
    shell.classList.add('is-leaving');
    window.setTimeout(function () { navigate(target); }, 400);
  }

  function renderAuth() {
    var view=document.getElementById('auth-view');
    if (!view) return;
    var register=location.hash==='#/register';
    view.innerHTML=authMarkup(register);
    var form=view.querySelector('#account-form');
    var switchLink=view.querySelector('.auth-switch a');
    var password=form.elements.password;
    var passwordToggle=view.querySelector('.auth-password-toggle');
    if (switchLink) switchLink.onclick=function (e) { e.preventDefault(); leaveAuth(this.getAttribute('href')); };
    if (passwordToggle) passwordToggle.onclick=function () {
      var visible=password.type==='text';
      password.type=visible?'password':'text';
      this.setAttribute('aria-pressed',visible?'false':'true');
      this.setAttribute('aria-label',visible?'显示密码':'隐藏密码');
      password.focus();
    };
    form.onsubmit=async function (e) {
      e.preventDefault();
      var button=form.querySelector('button[type="submit"]');
      if (button.disabled) return;
      button.disabled=true;
      button.setAttribute('aria-busy','true');
      var errorEl=view.querySelector('#account-error');
      errorEl.textContent='';
      try {
        cp.user=await cp.api.request('/auth/'+(register?'register':'login'),{method:'POST',body:JSON.stringify({username:form.elements.username.value,password:form.elements.password.value})});
        cp.clearAccountState(); leaveAuth('#/start');
      } catch(err) { errorEl.textContent=err.message; }
      finally { button.disabled=false; button.removeAttribute('aria-busy'); }
    };
  }

  function navigate(target) {
    // hash 不变时不会触发 hashchange，显式重渲染，避免停留在旧界面
    if (location.hash === target) {
      cp.router.render();
    } else {
      location.hash = target;
    }
  }

  cp.pages.account={title:'个人中心',render:function (root) {
    var user=cp.user;
    if (user) {
      if (cp.renderUserCenter) { cp.renderUserCenter(root); return; }
      root.innerHTML='<div class="page account-page"><h1 class="page-title">个人中心</h1><section class="panel"><div class="panel-body"><h2>'+ui.escapeHtml(user.username)+'</h2><p>注册时间：'+new Date(user.createdAt*1000).toLocaleDateString()+'</p><p>你的审查记录、报告和截图仅对当前账号开放。</p><a class="btn btn--primary" href="#/scan/new">开始审查</a> <button class="btn btn--ghost" id="logout">退出登录</button><p id="account-error" role="alert"></p></div></section></div>';
      root.querySelector('#logout').onclick=async function () {
        try { await cp.api.request('/logout',{method:'POST'}); cp.user=null; cp.clearAccountState(); navigate('#/login'); }
        catch(e) { root.querySelector('#account-error').textContent=e.message; }
      };
      return;
    }
    renderAuth();
  }};
})();
