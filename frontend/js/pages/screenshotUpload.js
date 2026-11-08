(function (global) {
  'use strict';
  var cp = global.CodePilot;
  cp.pages.screenshotUpload = {
    title: '截图上传',
    render: function (root) { cp.screenshotModule.render(root, true); },
    open: function (root, onSaved, onClose) {
      root.innerHTML = '<dialog class="image-upload-dialog" aria-labelledby="upload-title"><header class="upload-heading"><h1 id="upload-title">上传截图</h1><button type="button" class="upload-close" aria-label="关闭">×</button></header><p class="upload-intro">上传页面截图并保存。视觉审查尚未配置，当前不会生成审查结果。</p><section class="upload-channel"><button type="button" class="upload-capture" id="upload-capture"><img src="assets/icons/screenshot-upload-entry.png" width="24" height="24" alt="">获取屏幕截图 / 粘贴剪贴板图片</button><p class="upload-hint">截图时临时隐藏本窗口，也可粘贴剪贴板图片</p></section><section class="upload-channel upload-local"><input type="file" id="upload-file" accept="image/png,image/jpeg,.png,.jpg,.jpeg" hidden><button type="button" class="upload-secondary" id="upload-choose">选择文件</button><span id="upload-file-state">未选择任何文件</span></section><section id="upload-preview-area" class="upload-preview-area" hidden><img id="upload-preview" alt="待上传图片预览"><div class="upload-preview-footer"><span id="upload-meta"></span><button type="button" class="upload-secondary" id="upload-clear">清除图片</button></div></section><p id="upload-message" role="status" aria-live="polite"></p><footer class="upload-footer"><p class="upload-hint" id="upload-spec">不超过 10 MiB，宽高不超过20000，总像素不超过25,000,000</p><button type="button" class="upload-submit" id="upload-submit" disabled>提交</button></footer></dialog><dialog class="image-crop-dialog" aria-labelledby="crop-title"><header class="upload-heading"><h2 id="crop-title">拖动框选截图区域</h2><button type="button" class="upload-secondary" id="crop-cancel">取消</button></header><canvas id="crop-canvas" aria-label="拖动选择要上传的区域"></canvas><footer class="upload-footer"><span id="crop-size" role="status">拖动框选，也可使用整张截图</span><button type="button" class="upload-submit" id="crop-confirm">使用截图</button></footer></dialog>';
      var dialog = root.querySelector('.image-upload-dialog');
      var input = root.querySelector('#upload-file'), submit = root.querySelector('#upload-submit');
      var capture = root.querySelector('#upload-capture'), choose = root.querySelector('#upload-choose');
      var clear = root.querySelector('#upload-clear'), message = root.querySelector('#upload-message');
      var preview = root.querySelector('#upload-preview'), area = root.querySelector('#upload-preview-area');
      var status = root.querySelector('#upload-file-state'), meta = root.querySelector('#upload-meta');
      var selected = null, limits = null, busy = false, revision = 0, stream = null, skipClipboard = false;
      var crop = root.querySelector('.image-crop-dialog'), cropAbort = null;
      dialog.showModal();
      function alive() { return root.isConnected && ['#/scan/upload', '#/images', '#/history'].includes(location.hash.split('?')[0]); }
      function stopStream() { if (stream) stream.getTracks().forEach(function (t) { t.stop(); }); stream = null; }
      function setBusy(value) {
        busy = value;
        capture.disabled = choose.disabled = clear.disabled = input.disabled = value;
        submit.disabled = value || !selected;
      }
      function clearImage() {
        revision++; selected = null; input.value = ''; preview.removeAttribute('src'); area.hidden = true;
        meta.textContent = ''; status.textContent = '未选择任何文件'; submit.disabled = true;
      }
      function report(error) { message.textContent = error && error.message ? error.message : '操作失败，请重试。'; }
      var limitsReady = cp.api.request('/upload-limits').then(function (value) {
        limits = value;
        root.querySelector('#upload-spec').textContent = '不超过 ' + (value.maxBytes / 1048576) + ' MiB，宽高不超过' + value.maxDimension + '，总像素不超过' + value.maxPixels.toLocaleString('en-US');
      }).catch(function () { /* Selection remains available; ingestion retries configuration. */ });
      async function load(file) {
        if (!file || busy) return;
        clearImage(); message.textContent = '';
        var version = revision;
        try {
          await limitsReady;
          if (!limits) limits = await cp.api.request('/upload-limits');
          if (!/\.(png|jpe?g)$/i.test(file.name) || !['image/png', 'image/jpeg'].includes(file.type)) throw Error('仅支持单张 PNG、JPEG 图片。');
          if (file.size > limits.maxBytes) throw Error('图片大小不能超过 ' + (limits.maxBytes / 1048576) + ' MiB。');
          var data = await new Promise(function (resolve, reject) {
            var reader = new FileReader(); reader.onload = function () { resolve(reader.result); };
            reader.onerror = function () { reject(Error('文件读取失败。')); }; reader.readAsDataURL(file);
          });
          var image = new Image(); image.src = data; await image.decode();
          if (Math.max(image.naturalWidth, image.naturalHeight) > limits.maxDimension || image.naturalWidth * image.naturalHeight > limits.maxPixels) throw Error('图片尺寸或总像素超限。');
          if (version !== revision || !alive()) return;
          selected = file; preview.src = data; area.hidden = false;
          status.textContent = '已选择：' + file.name + '（' + (file.size / 1024).toFixed(1) + ' KiB）';
          meta.textContent = image.naturalWidth + ' × ' + image.naturalHeight;
          submit.disabled = false;
        } catch (e) { if (version === revision && alive()) report(e.name === 'EncodingError' ? Error('图片无法解码，请重新选择。') : e); }
      }
      choose.onclick = function () { input.click(); };
      input.onchange = function () { load(input.files[0]); };
      clear.onclick = function () { clearImage(); message.textContent = ''; };
      function exit() { if (!busy) { dispose(); onClose(); } }
      root.querySelector('.upload-close').onclick = exit;
      dialog.addEventListener('cancel', function (event) { event.preventDefault(); exit(); });
      dialog.addEventListener('paste', function (event) {
        var files = Array.from(event.clipboardData.files);
        if (!files.length || busy) return;
        event.preventDefault();
        if (files.length !== 1) { report(Error('一次只能载入一张图片。')); return; }
        load(files[0]);
      });
      function selectRegion(frame) {
        return new Promise(function (resolve) {
          var canvas = root.querySelector('#crop-canvas'), ctx = canvas.getContext('2d');
          var start = null, region = null;
          canvas.width = frame.width; canvas.height = frame.height;
          function draw() {
            ctx.clearRect(0, 0, canvas.width, canvas.height); ctx.drawImage(frame, 0, 0);
            if (region) {
              ctx.fillStyle = 'rgba(0,0,0,.5)'; ctx.fillRect(0, 0, canvas.width, canvas.height);
              if (region.w && region.h) ctx.drawImage(frame, region.x, region.y, region.w, region.h, region.x, region.y, region.w, region.h);
              ctx.strokeStyle = '#95ded3'; ctx.lineWidth = Math.max(2, canvas.width / 600); ctx.strokeRect(region.x, region.y, region.w, region.h);
            }
          }
          function point(e) {
            var rect = canvas.getBoundingClientRect();
            return {x: Math.round(Math.max(0, Math.min(canvas.width, (e.clientX - rect.left) * canvas.width / rect.width))), y: Math.round(Math.max(0, Math.min(canvas.height, (e.clientY - rect.top) * canvas.height / rect.height)))};
          }
          canvas.onpointerdown = function (e) { start = point(e); region = null; canvas.setPointerCapture(e.pointerId); };
          canvas.onpointermove = function (e) {
            if (!start) return;
            var p = point(e); region = {x: Math.min(start.x,p.x), y: Math.min(start.y,p.y), w: Math.abs(p.x-start.x), h: Math.abs(p.y-start.y)};
            draw(); root.querySelector('#crop-size').textContent = region.w + ' × ' + region.h;
          };
          canvas.onpointerup = function () { start = null; };
          canvas.onpointercancel = function () { start = null; region = null; draw(); };
          function finish(result) { crop.close(); cropAbort = null; resolve(result); }
          cropAbort = function () { finish(null); };
          root.querySelector('#crop-cancel').onclick = cropAbort;
          crop.oncancel = function (e) { e.preventDefault(); finish(null); };
          root.querySelector('#crop-size').textContent = '拖动框选，也可使用整张截图';
          root.querySelector('#crop-confirm').onclick = function () {
            var r = region || {x:0,y:0,w:frame.width,h:frame.height};
            if (!r.w || !r.h) { root.querySelector('#crop-size').textContent = '请选择有效区域'; return; }
            var result = document.createElement('canvas'); result.width = r.w; result.height = r.h;
            result.getContext('2d').drawImage(frame,r.x,r.y,r.w,r.h,0,0,r.w,r.h);
            result.toBlob(function (blob) { finish(blob); }, 'image/png');
          };
          draw(); crop.showModal();
        });
      }
      capture.onclick = async function () {
        if (busy) return;
        setBusy(true); message.textContent = '';
        var file = null;
        try {
          if (!skipClipboard && navigator.clipboard && navigator.clipboard.read) {
            try {
              var items = await navigator.clipboard.read();
              var item = items.find(function (i) { return i.types.includes('image/png') || i.types.includes('image/jpeg'); });
              if (item) {
                var type = item.types.includes('image/png') ? 'image/png' : 'image/jpeg';
                file = new File([await item.getType(type)], 'clipboard.' + (type === 'image/png' ? 'png' : 'jpg'), {type:type});
              }
            } catch (e) { /* Permission denial must not prevent a screen capture attempt. */ }
          }
          if (!file) {
            if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) throw Error('当前浏览器不支持屏幕捕获，请选择文件或粘贴图片。');
            dialog.close();
            await new Promise(function (resolve) { requestAnimationFrame(function () { requestAnimationFrame(resolve); }); });
            stream = await navigator.mediaDevices.getDisplayMedia({video:{displaySurface:'monitor'},audio:false});
            var video = document.createElement('video'); video.muted = true; video.srcObject = stream;
            await video.play();
            if (!alive()) return;
            if (!video.videoWidth || !video.videoHeight) throw Error('未捕获到画面，请重试。');
            var frame = document.createElement('canvas'); frame.width = video.videoWidth; frame.height = video.videoHeight;
            frame.getContext('2d').drawImage(video,0,0); stopStream(); video.srcObject = null;
            var blob = await selectRegion(frame);
            if (blob) file = new File([blob], 'screenshot.png', {type:'image/png'});
          }
        } catch (e) {
          skipClipboard = true;
          if (alive()) report(Error(e.name === 'NotAllowedError' || e.name === 'InvalidStateError' ? '屏幕捕获未获授权或已取消。再次点击可重新截图，也可选择文件或按 Ctrl+V 粘贴。' : e.message));
        } finally {
          stopStream(); setBusy(false);
          if (alive() && !dialog.open) dialog.showModal();
        }
        if (file && alive()) { skipClipboard = false; await load(file); }
      };
      submit.onclick = async function () {
        if (!selected || busy) return;
        setBusy(true); revision++; submit.textContent = '上传中…'; submit.setAttribute('aria-busy','true');
        try {
          var scan = await cp.api.request('/screenshot-uploads?filename=' + encodeURIComponent(selected.name), {method:'POST',headers:{'Content-Type':selected.type},body:selected});
          cp.store.setCurrentScan(scan.id); dispose(); onSaved(scan);
        } catch (e) { report(e); }
        finally { setBusy(false); submit.textContent = '提交'; submit.removeAttribute('aria-busy'); }
      };
      function dispose() {
        revision++; stopStream(); if (cropAbort) cropAbort();
        if (dialog.open) dialog.close(); if (crop.open) crop.close();
        global.removeEventListener('hashchange',dispose);
      }
      global.addEventListener('hashchange',dispose);
    }
  };
})(window);
