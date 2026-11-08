(function (global) {
  'use strict';
  var cp = global.CodePilot;
  cp.pages.screenshotImages = {title:'历史图片查看', render:function (root) { cp.screenshotModule.render(root, false); }};
  cp.screenshotModule = {
    render: function (root, upload) {
      var scans = cp.store.getScans().filter(function (scan) { return scan.inputSource === 'screenshot-upload' && scan.image; });
      root.innerHTML = '<section class="screenshot-module" aria-label="截图管理"><div class="screenshot-main"><header class="screenshot-header"><h1>历史图片查看</h1><div class="screenshot-actions"><span class="screenshot-count"></span><button type="button" class="upload-secondary" data-tool="upload">图片上传</button></div></header><p class="screenshot-notice" role="status"></p><div class="screenshot-grid"></div></div><div class="screenshot-upload-host"></div><dialog class="screenshot-lightbox" aria-labelledby="image-preview-title"><header><h2 id="image-preview-title"></h2><div><button type="button" class="upload-secondary" data-delete>删除图片</button><button type="button" class="upload-secondary" data-close>关闭预览</button></div></header><div class="screenshot-original"><img alt="截图原图"></div><p role="status"></p></dialog></section>';
      var grid = root.querySelector('.screenshot-grid');
      var notice = root.querySelector('.screenshot-notice');
      var lightbox = root.querySelector('.screenshot-lightbox');
      var active = null, deleting = false;
      function mark(tool) {
        root.querySelectorAll('[data-tool]').forEach(function (button) {
          var selected = button.dataset.tool === tool;
          button.classList.toggle('is-active', selected);
          if (selected) button.setAttribute('aria-current','page'); else button.removeAttribute('aria-current');
        });
      }
      function paint() {
        grid.replaceChildren();
        root.querySelector('.screenshot-count').textContent = scans.length + ' 张图片';
        if (!scans.length) {
          var empty = document.createElement('p'); empty.className = 'screenshot-empty'; empty.textContent = '暂无图片，点击右上角「图片上传」添加截图。'; grid.appendChild(empty);
        }
        scans.forEach(function (scan) {
          var card = document.createElement('article'); card.className = 'screenshot-card';
          var open = document.createElement('button'); open.type = 'button'; open.className = 'screenshot-open';
          open.setAttribute('aria-label', '查看原图：' + scan.name);
          var image = document.createElement('img'); image.src = scan.image.url; image.alt = scan.name; image.loading = 'lazy';
          var info = document.createElement('span'); info.className = 'screenshot-card-info';
          var time = document.createElement('time'); time.dateTime = scan.createdAt;
          var date = new Date(scan.createdAt);
          var dateText = document.createElement('span');
          dateText.textContent = date.getFullYear() + ' / ' + String(date.getMonth() + 1).padStart(2, '0') + ' / ' + String(date.getDate()).padStart(2, '0');
          time.appendChild(dateText);
          card.title = dateText.textContent;
          var frame = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
          frame.setAttribute('class', 'screenshot-card-frame'); frame.setAttribute('viewBox', '0 0 1000 700');
          frame.setAttribute('preserveAspectRatio', 'none'); frame.setAttribute('aria-hidden', 'true');
          var line = document.createElementNS('http://www.w3.org/2000/svg', 'path');
          line.setAttribute('d', 'M22 .5 H314 M328 .5 H714 M730 .5 H978 M999.5 22 V280 M999.5 294 V453 M999.5 470 V678 M978 699.5 H685 M668 699.5 H244 M228 699.5 H22 M.5 678 V339 M.5 321 V22');
          frame.appendChild(line);
          card.append(image, frame);
          ['tl','tr','bl','br','left','right'].forEach(function (position) {
            var mark = document.createElement('span'); mark.setAttribute('aria-hidden', 'true');
            mark.className = 'screenshot-card-' + (position.length === 2 ? 'corner ' : 'node ') + position;
            card.appendChild(mark);
          });
          var trash = document.createElement('button'); trash.type = 'button'; trash.className = 'screenshot-trash';
          trash.setAttribute('aria-label', '删除图片：' + scan.name); trash.title = '删除图片';
          trash.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><g class="trash-lid"><path d="M4 6h16M9 6V3h6v3"/></g><path d="m6 9 1 12h10l1-12M10 10v7M14 10v7"/></svg>';
          trash.onclick = function (event) { event.stopPropagation(); removeScan(scan, trash, false); };
          info.append(time, trash); card.append(open, info); grid.appendChild(card);
          image.onerror = function () { card.classList.add('image-unavailable'); open.setAttribute('aria-label', '图片暂时无法读取：' + scan.name); };
          open.onclick = function () {
            if (deleting) return;
            active = scan;
            lightbox.querySelector('h2').textContent = scan.name;
            lightbox.querySelector('img').src = scan.image.url;
            lightbox.querySelector('p').textContent = '';
            lightbox.showModal();
          };
        });
      }
      function closePreview() { if (!deleting) { lightbox.close(); lightbox.querySelector('img').removeAttribute('src'); active = null; } }
      lightbox.querySelector('[data-close]').onclick = closePreview;
      lightbox.oncancel = function (event) { event.preventDefault(); closePreview(); };
      async function removeScan(scan, button, confirmDelete) {
        if (!scan || deleting || (confirmDelete && !global.confirm('删除这张图片及其记录？'))) return;
        deleting = true; button.disabled = true; notice.textContent = '';
        try {
          await cp.api.request('/scans/' + encodeURIComponent(scan.id), {method:'DELETE'});
          scans = scans.filter(function (item) { return item.id !== scan.id; });
          deleting = false;
          if (active && active.id === scan.id) closePreview();
          paint(); await cp.store.refresh();
        } catch (error) {
          if (lightbox.open) lightbox.querySelector('p').textContent = error.message;
          else notice.textContent = error.message;
        } finally { deleting = false; button.disabled = false; }
      }
      lightbox.querySelector('[data-delete]').onclick = function () {
        removeScan(active, lightbox.querySelector('[data-delete]'), true);
      };
      function openUpload() {
        mark('upload');
        cp.pages.screenshotUpload.open(root.querySelector('.screenshot-upload-host'), function (scan) {
          cp.store.addScan(scan); scans.unshift(scan); paint(); mark('history'); notice.textContent = '截图已保存，视觉审查尚未配置。';
        }, function () { mark('history'); });
      }
      root.querySelector('[data-tool="upload"]').onclick = openUpload;
      function cleanup() {
        if (lightbox.open) lightbox.close();
        global.removeEventListener('hashchange', cleanup);
      }
      global.addEventListener('hashchange', cleanup);
      paint(); mark(upload ? 'upload' : 'history');
      if (upload) openUpload();
    }
  };
})(window);
