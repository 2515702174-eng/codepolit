(function(global){'use strict';
const M=global.Editor2DModel,C=global.Editor2DComponents,I=global.Editor2DImport;
function mount(host){
 let scene=M.initial(),selected='button',gesture=null,past=[],future=[],serial=0;
 let multi=new Set(),spaceHeld=false,handMode=false;
 let zoom=1, tx=0, ty=0, panelGesture=null, pan=null, libraryGesture=null, suppressCatalogClick=false;
 let messageTimer,imageEpoch=0;
 document.body.classList.add('ed2-open');
 const abort=new AbortController(),signal=abort.signal,on=(el,type,fn,options={})=>el.addEventListener(type,fn,{...options,signal});
 host.innerHTML='<section class="ed2" data-ui tabindex="-1"><header class="ed2-toolbar"><a class="ed2-back" href="./#/start">← 功能选择</a><h1>2D 组件编辑器</h1><button data-panel-toggle="left" aria-expanded="true" aria-controls="ed2-left">资源面板</button><button data-panel-toggle="right" aria-expanded="true" aria-controls="ed2-right">属性面板</button><button data-camera="out" aria-label="缩小画布">−</button><button data-camera="reset" class="ed2-zoom">100%</button><button data-camera="in" aria-label="放大画布">＋</button><button data-camera="fit">适应画布</button><button data-act="undo">撤销</button><button data-act="redo">重做</button><button data-act="image">添加图片</button><button data-act="preview">运行预览</button><button data-act="import">导入代码</button><button data-act="export">导出 HTML</button></header><div class="ed2-layout"><aside class="ed2-aside ed2-panel" id="ed2-left" data-panel="left"><header class="ed2-panel-head"><h2>资源</h2><button data-panel-close="left" aria-label="隐藏资源面板">×</button></header><div class="ed2-panel-content"><div class="ed2-resource-tabs" role="tablist" aria-label="资源"><button role="tab" id="ed2-tab-components" data-resource="components" aria-selected="true" aria-controls="ed2-components">组件</button><button role="tab" id="ed2-tab-layers" data-resource="layers" aria-selected="false" aria-controls="ed2-layers" tabindex="-1">图层</button></div><section class="ed2-library" id="ed2-components" role="tabpanel" aria-labelledby="ed2-tab-components"><input data-component-search aria-label="搜索组件" placeholder="搜索组件"><select data-component-category aria-label="组件分类"><option value="">全部分类</option></select><div class="ed2-catalog"></div></section><section id="ed2-layers" role="tabpanel" aria-labelledby="ed2-tab-layers" hidden><div class="ed2-tree"></div></section></div><div class="ed2-panel-resize" role="separator" tabindex="0" aria-label="调整资源面板宽度" aria-orientation="vertical"></div></aside><div class="ed2-work"><div class="ed2-stage" role="group" aria-label="页面编辑画布"></div><div class="ed2-selection" hidden aria-label="组件尺寸控制框"><i data-handle="nw"></i><i data-handle="n"></i><i data-handle="ne"></i><i data-handle="e"></i><i data-handle="se"></i><i data-handle="s"></i><i data-handle="sw"></i><i data-handle="w"></i><span class="ed2-selection-size"></span></div></div><aside class="ed2-aside ed2-inspector ed2-panel" id="ed2-right" data-panel="right"><header class="ed2-panel-head"><h2>组件属性</h2><button data-panel-close="right" aria-label="隐藏属性面板">×</button></header><div class="ed2-panel-content"><label>名称<input data-field="name" maxlength="80"></label><label>内容<textarea data-field="text" maxlength="1200" rows="2"></textarea></label><div class="ed2-fields"><label>X / px<input data-field="x" type="number" step="1"></label><label>Y / px<input data-field="y" type="number" step="1"></label><label>宽 / px<input data-field="w" type="number" min="24" max="1000"></label><label>高 / px<input data-field="h" type="number" min="24" max="680"></label></div><div class="ed2-extra-fields"><label data-for="href">链接地址<input data-extra="href" placeholder="https:// 或 /route"></label><label data-for="src">图片地址<input data-extra="src" placeholder="https:// 或 ./image.png"></label><label data-for="detail">说明内容<textarea data-extra="detail" rows="2"></textarea></label><label data-for="value">进度 / 数值<input data-extra="value" type="number" min="0" max="100"></label></div><details class="ed2-style-panel" open><summary>CSS 样式</summary><label>样式预设<select data-preset><option value="">选择预设</option><option value="round">圆润</option><option value="outline">描边</option><option value="elevated">轻阴影</option></select></label><div class="ed2-style-fields"></div></details><label>当前父级</label><div class="ed2-parent"></div></div><div class="ed2-panel-resize" role="separator" tabindex="0" aria-label="调整属性面板宽度" aria-orientation="vertical"></div></aside></div><div class="ed2-status" role="status" aria-live="polite" data-warning="false"></div></section>';
 const shell=host.querySelector('.ed2'),stage=host.querySelector('.ed2-stage'),tree=host.querySelector('.ed2-tree'),status=host.querySelector('.ed2-status');



 const canvasBar=document.createElement('div');canvasBar.className='ed2-canvas-settings';
 canvasBar.innerHTML='<label>画布<select data-device aria-label="画布设备"><option value="custom">自定义</option><option value="390,844">手机 · 390 × 844</option><option value="768,1024">平板 · 768 × 1024</option><option value="1440,900">电脑 · 1440 × 900</option><option value="1920,1080">桌面 · 1920 × 1080</option></select></label><label>宽<input data-canvas-size="width" aria-label="画布宽度" type="number" min="240" max="7680"></label><span>×</span><label>高<input data-canvas-size="height" aria-label="画布高度" type="number" min="240" max="7680"></label><label><input type="checkbox" data-scale-nodes checked>同步缩放组件</label><button data-apply-canvas>应用尺寸</button>';
 shell.querySelector('.ed2-toolbar').after(canvasBar);
 const customTab=document.createElement('button');customTab.type='button';customTab.role='tab';customTab.id='ed2-tab-custom';customTab.dataset.resource='custom';customTab.textContent='+';customTab.setAttribute('aria-label','自定义');customTab.setAttribute('aria-controls','ed2-custom');customTab.setAttribute('aria-selected','false');customTab.tabIndex=-1;shell.querySelector('.ed2-resource-tabs').append(customTab);
 const customPane=document.createElement('section');customPane.id='ed2-custom';customPane.hidden=true;customPane.role='tabpanel';customPane.setAttribute('aria-labelledby','ed2-tab-custom');customPane.innerHTML='<div class="ed2-custom-options"><button data-custom-view="compose">拼接组合</button><button data-custom-view="icon">图标按钮</button><button data-custom-view="animation">动画效果</button><button data-custom-view="shapes">绘制形状</button></div><section data-custom-page="compose"><h3>拼接组合</h3></section><section data-custom-page="icon" hidden><h3>图标按钮</h3><button data-icon-base>创建图标按钮</button><button data-icon-upload>上传图标图片</button><button data-icon-button>添加按钮</button></section><section data-custom-page="animation" hidden><h3>动画效果</h3></section><section data-custom-page="shapes" hidden><h3>绘制形状</h3><div class="ed2-custom-shapes"></div></section>';shell.querySelector('#ed2-layers').after(customPane);
 on(customPane,'click',e=>{const choice=e.target.closest('[data-custom-view]');if(choice){customPane.querySelectorAll('[data-custom-page]').forEach(p=>p.hidden=p.dataset.customPage!==choice.dataset.customView);customPane.querySelectorAll('[data-custom-view]').forEach(b=>b.setAttribute('aria-pressed',String(b===choice)));}
 if(e.target.closest('[data-icon-base]')){const before=M.clone(scene),id='icon-group-'+Date.now(),n=C.create('container',id);n.isGroup=true;n.name='图标按钮';n.text='';n.w=Math.min(280,scene.width-48);n.h=100;n.style={background:'transparent',borderWidth:0};const button=C.create('button',id+'-button');button.parentId=id;button.x=60;button.y=26;button.w=Math.min(160,n.w-60);scene.nodes.push(n,button);selected=id;multi.clear();remember(before);draw();}
 if(e.target.closest('[data-icon-upload]')){replacing=false;upload.multiple=true;upload.click();}
 if(e.target.closest('[data-icon-button]'))insertComponent('button');
 });
 customPane.querySelector('[data-custom-view]').setAttribute('aria-pressed','true');
 const groupTools=document.createElement('span');groupTools.className='ed2-group-tools';groupTools.innerHTML='<button data-group>组合</button><button data-ungroup>解组</button><input data-custom-name aria-label="自定义组件名称" placeholder="自定义组件名称" maxlength="60"><button data-save-custom>保存组件</button>';customPane.querySelector('[data-custom-page=compose]').append(groupTools);
 let saved=[];try{const v=JSON.parse(localStorage.getItem('codepolit.custom.v1')||'[]');if(Array.isArray(v))saved=v.slice(0,30);}catch{}
 const customList=document.createElement('section');customList.className='ed2-custom-library';customList.setAttribute('aria-label','自定义组件库');customPane.append(customList);
 function renderSaved(){customList.replaceChildren();if(!saved.length)return;const title=document.createElement('h3');title.textContent='我的组件';customList.append(title);saved.forEach((v,index)=>{const row=document.createElement('div'),add=document.createElement('button'),remove=document.createElement('button');add.textContent=v.name;remove.textContent='×';remove.setAttribute('aria-label','移除'+v.name);row.append(add,remove);customList.append(row);
 on(add,'click',()=>{try{const nodes=M.clone(v.nodes);if(!Array.isArray(nodes)||!nodes.length)throw Error('组件数据无效');const before=M.clone(scene),map=new Map(nodes.map(n=>[n.id,'custom-'+(++serial)+'-'+Date.now()]));nodes.forEach(n=>{n.id=map.get(n.id);n.parentId=map.get(n.parentId)||null;});const top=nodes.find(n=>!n.parentId);top.x=24;top.y=24;const scale=Math.min(1,(scene.width-48)/top.w,(scene.height-48)/top.h);nodes.forEach(n=>{n.x*=scale;n.y*=scale;n.w*=scale;n.h*=scale;});scene.nodes.push(...nodes);selected=top.id;multi.clear();remember(before);draw();}catch(error){message(error.message,true);}});
 on(remove,'click',()=>{const next=saved.filter((_,i)=>i!==index);try{localStorage.setItem('codepolit.custom.v1',JSON.stringify(next));saved=next;renderSaved();}catch{message('组件库保存失败',true);}});
 });}renderSaved();
 on(groupTools,'click',e=>{if(gesture)return;try{if(e.target.closest('[data-group]')){const before=M.clone(scene);const n=M.group(scene,[...multi], 'group-'+Date.now());selected=n.id;multi.clear();remember(before);draw();}
 if(e.target.closest('[data-ungroup]')){const before=M.clone(scene);M.ungroup(scene,selected);selected=null;multi.clear();remember(before);draw();}
 if(e.target.closest('[data-save-custom]')){const n=M.get(scene,selected);if(!n?.isGroup)throw Error('请先将组件组合');const name=groupTools.querySelector('input').value.trim()||n.name;const nodes=M.clone(scene.nodes.filter(c=>c.id===n.id||M.ancestors(scene,c.id).includes(n.id)));const next=[...saved,{name,nodes}];if(next.length>30)throw Error('最多保存30个组件');localStorage.setItem('codepolit.custom.v1',JSON.stringify(next));saved=next;renderSaved();}
 }catch(error){message(error.message,true);}});

 const hand=document.createElement('button');hand.dataset.hand='';hand.textContent='抓手';hand.setAttribute('aria-pressed','false');canvasBar.append(hand);
 const scrollMode=document.createElement('select');scrollMode.setAttribute('aria-label','滚轮操作');scrollMode.innerHTML='<option value="zoom">滚轮缩放</option><option value="scroll">滚轮滚动</option>';canvasBar.append(scrollMode);
 const selectTool=document.createElement('button');selectTool.textContent='选择';selectTool.dataset.selectTool='';selectTool.setAttribute('aria-pressed','true');canvasBar.insertBefore(selectTool,hand);
 function setHand(value){handMode=value;hand.setAttribute('aria-pressed',String(value));selectTool.setAttribute('aria-pressed',String(!value));work.classList.toggle('is-hand',value||spaceHeld);}
 on(hand,'click',()=>setHand(!handMode));on(selectTool,'click',()=>setHand(false));
 on(scrollMode,'change',()=>{if(scrollMode.value==='scroll'){zoom=1;tx=24;ty=24;camera();}});

 on(global,'keydown',e=>{if(e.code==='Space'&&!/INPUT|TEXTAREA|SELECT|BUTTON/.test(e.target.tagName)&&!preview.open&&!dialog.open&&!importDialog.open){e.preventDefault();spaceHeld=true;work.classList.add('is-hand');}});
 on(global,'keyup',e=>{if(e.code==='Space'){spaceHeld=false;work.classList.toggle('is-hand',handMode);}});
 on(global,'blur',()=>{spaceHeld=false;work.classList.toggle('is-hand',handMode);});

 function resizeCanvas(w,h){
  if(gesture)return;
  if(!Number.isInteger(w)||!Number.isInteger(h)||w<240||h<240||w>7680||h>7680){message('画布宽高须为 240–7680 的整数',true);return;}
  const before=M.clone(scene),sx=w/scene.width,sy=h/scene.height;
  if(canvasBar.querySelector('[data-scale-nodes]').checked)scene.nodes.forEach(n=>{n.x*=sx;n.y*=sy;n.w*=sx;n.h*=sy;});
  scene.width=w;scene.height=h;remember(before);draw();fit();
 }
 on(canvasBar,'change',e=>{if(e.target.matches('[data-device]')&&e.target.value!=='custom'){const [w,h]=e.target.value.split(',').map(Number);resizeCanvas(w,h);}});
 on(canvasBar,'click',e=>{if(e.target.closest('[data-apply-canvas]'))resizeCanvas(Number(canvasBar.querySelector('[data-canvas-size=width]').value),Number(canvasBar.querySelector('[data-canvas-size=height]').value));});
 const right=shell.querySelector('.ed2-inspector .ed2-panel-content');
 const properties=document.createElement('section');properties.id='ed2-properties';properties.setAttribute('role','tabpanel');properties.setAttribute('aria-labelledby','ed2-inspect-properties');
 while(right.firstChild)properties.append(right.firstChild);
 const tabs=document.createElement('div');tabs.className='ed2-inspector-tabs';tabs.role='tablist';tabs.setAttribute('aria-label','组件检查');
 tabs.innerHTML='<button role="tab" id="ed2-inspect-html" data-inspect="html" aria-selected="true" aria-controls="ed2-source">HTML</button><button role="tab" id="ed2-inspect-properties" data-inspect="properties" aria-selected="false" aria-controls="ed2-properties" tabindex="-1">属性</button>';
 const sourcePane=document.createElement('section');sourcePane.id='ed2-source';sourcePane.role='tabpanel';sourcePane.setAttribute('aria-labelledby','ed2-inspect-html');
 sourcePane.innerHTML='<div class="ed2-source-tools"><button data-source-apply>应用 HTML</button><button data-source-reset>还原</button><button data-source-copy>复制</button></div><div class="ed2-source-editor"><pre aria-hidden="true"><code></code></pre><textarea aria-label="页面 HTML" spellcheck="false" wrap="off"></textarea></div>';
 right.append(tabs,sourcePane,properties);properties.hidden=true;
 const actionPanel=document.createElement('fieldset');actionPanel.className='ed2-button-action';
 actionPanel.innerHTML='<legend>按钮行为</legend><label>点击行为<select data-bind="kind"><option value="none">无</option><option value="navigate">跳转页面</option><option value="request">请求接口</option></select></label><label data-binding-url>页面 / 接口地址<input data-bind="url" placeholder="/route 或 https://"></label><label data-binding-method>请求方法<select data-bind="method"><option>GET</option><option>POST</option><option>PUT</option><option>PATCH</option><option>DELETE</option></select></label><label data-binding-body>JSON 请求体<textarea data-bind="body" rows="3"></textarea></label>';
 properties.prepend(actionPanel);
 const choicePanel=document.createElement('fieldset');choicePanel.innerHTML='<legend>选择控件</legend><label>分组名称<input data-choice="group" maxlength="80"></label><label>提交值<input data-choice="optionValue" maxlength="120"></label><label><input data-choice="checked" type="checkbox">默认选中</label>';properties.prepend(choicePanel);
 on(choicePanel,'change',e=>{const n=M.get(scene,selected),key=e.target.dataset.choice;if(!n||!key)return;const before=M.clone(scene);n[key]=key==='checked'?e.target.checked:e.target.value;if(key==='checked'&&n.checked&&n.type==='radio')scene.nodes.filter(o=>o.id!==n.id&&o.type==='radio'&&(o.group||'options')===(n.group||'options')).forEach(o=>o.checked=false);remember(before);draw();});

 on(actionPanel,'change',e=>{
  const n=M.get(scene,selected),key=e.target.dataset.bind;if(!n||n.type!=='button'||!key||gesture)return;
  const binding={kind:'none',url:'',method:'GET',body:'',...n.action,[key]:e.target.value};
  if(binding.url&&!/^(https?:\/\/|\/(?!\/)|\.\.?\/|#)/i.test(binding.url)){controls();message('请使用 http(s)、页面路径或锚点地址',true);return;}
  if(binding.body){try{JSON.parse(binding.body);}catch{controls();message('请求体须为有效 JSON',true);return;}}
  const before=M.clone(scene);n.action=binding;remember(before);draw();
 });

 shell.querySelector('.ed2-inspector .ed2-panel-head h2').textContent='代码与属性';
 const sourceInput=sourcePane.querySelector('textarea'),sourcePre=sourcePane.querySelector('pre'),sourceCode=sourcePre.querySelector('code');
 let codeState=null,sourceDirty=false,lastHighlighted=null,mounted=true;
 function inspectTab(name){
  properties.hidden=name!=='properties';sourcePane.hidden=name!=='html';
  tabs.querySelectorAll('[data-inspect]').forEach(b=>{const active=b.dataset.inspect===name;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;});
 }
 on(tabs,'click',e=>{const b=e.target.closest('[data-inspect]');if(b)inspectTab(b.dataset.inspect);});
 on(tabs,'keydown',e=>{if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();e.stopPropagation();const name=e.key==='Home'?'html':e.key==='End'?'properties':e.target.dataset.inspect==='html'?'properties':'html';inspectTab(name);tabs.querySelector('[data-inspect="'+name+'"]').focus();});
 function highlightCode(){
  const range=!sourceDirty&&codeState?.ranges[selected],text=sourceInput.value;
  sourceCode.innerHTML=range?C.esc(text.slice(0,range.start))+'<mark data-selected-code>'+C.esc(text.slice(range.start,range.end))+'</mark>'+C.esc(text.slice(range.end)):C.esc(text);
  sourcePane.querySelector('[data-source-apply]').textContent=sourceDirty?'应用 HTML •':'应用 HTML';
  if(range&&lastHighlighted!==selected){
   const line=text.slice(0,range.start).split('\n').length-1;
   sourceInput.scrollTop=Math.max(0,line*20-sourceInput.clientHeight/3);lastHighlighted=selected;
  }
  sourcePre.scrollTop=sourceInput.scrollTop;sourcePre.scrollLeft=sourceInput.scrollLeft;
 }
 function syncCode(){if(!sourceDirty){codeState=I.serialize(scene);sourceInput.value=codeState.text;}highlightCode();}
 on(sourceInput,'input',()=>{sourceDirty=true;highlightCode();});
 on(sourceInput,'scroll',()=>{sourcePre.scrollTop=sourceInput.scrollTop;sourcePre.scrollLeft=sourceInput.scrollLeft;});
 on(sourcePane.querySelector('[data-source-reset]'),'click',()=>{sourceDirty=false;lastHighlighted=null;syncCode();});
 on(sourcePane.querySelector('[data-source-copy]'),'click',async()=>{try{await navigator.clipboard.writeText(sourceInput.value);}catch{sourceInput.select();}});
 const importDialog=document.createElement('dialog');importDialog.className='ed2-import';
 importDialog.innerHTML='<header><h2>导入组件源码</h2><button data-import-close>关闭</button></header><div class="ed2-import-tools"><select aria-label="源码格式"><option value="html">HTML</option><option value="react">React JSX / TSX</option><option value="vue">Vue SFC</option></select><label>选择文件<input type="file" accept=".html,.htm,.jsx,.tsx,.vue" aria-label="源码文件"></label></div><textarea aria-label="导入源码" spellcheck="false" rows="14"></textarea><div class="ed2-import-result" role="status"></div><label class="ed2-import-consent" hidden><input type="checkbox">已了解以上限制，导入静态结果</label><footer><button data-import-parse>解析预览</button><button data-import-commit disabled>导入画布</button></footer>';
 shell.append(importDialog);
 const importText=importDialog.querySelector('textarea'),importFormat=importDialog.querySelector('select'),importResult=importDialog.querySelector('[role=status]'),consent=importDialog.querySelector('.ed2-import-consent'),commitButton=importDialog.querySelector('[data-import-commit]');
 let pendingImport=null,importVersion=0,importBusy=false;
 function invalidateImport(){importVersion++;pendingImport=null;commitButton.disabled=true;consent.hidden=true;consent.querySelector('input').checked=false;importResult.textContent='';}
 function openImport(source='',format='html'){
  invalidateImport();importText.value=source;importFormat.value=format;importDialog.showModal();
 }
 function commitImport(result){
  const before=M.clone(scene);imageEpoch++;scene=result.scene;selected=scene.nodes.some(n=>n.id===selected)?selected:scene.nodes[0]?.id||null;
  serial=0;while(scene.nodes.some(n=>n.id==='added-'+(serial+1)))serial++;
  remember(before);sourceDirty=false;lastHighlighted=null;draw();fit();syncCode();
 }
 async function parseImport(){
  if(importBusy)return;importBusy=true;const version=++importVersion;
  pendingImport=null;commitButton.disabled=true;importResult.textContent='正在解析…';consent.hidden=true;
  importDialog.querySelector('[data-import-parse]').disabled=true;
  try{
   const result=await I.parseSource(importText.value,importFormat.value);
   if(version!==importVersion||!importDialog.open)return;
   pendingImport=result;importResult.replaceChildren();
   const title=document.createElement('p');title.textContent='识别到 '+result.scene.nodes.length+' 个组件';importResult.append(title);
   if(result.warnings.length){
    const ul=document.createElement('ul');result.warnings.forEach(w=>{const li=document.createElement('li');li.textContent=w;ul.append(li);});importResult.append(ul);consent.hidden=false;
   }
   consent.querySelector('input').checked=false;commitButton.disabled=!!result.warnings.length;
  }catch(error){if(version===importVersion)importResult.textContent=error.message;}
  finally{importBusy=false;importDialog.querySelector('[data-import-parse]').disabled=false;}
 }
 on(importText,'input',invalidateImport);on(importFormat,'change',invalidateImport);
 on(importDialog.querySelector('input[type=file]'),'change',async e=>{
  const file=e.target.files?.[0];if(!file)return;
  if(/^\.env(?:\.|$)/i.test(file.name)||!/\.(html?|jsx|tsx|vue)$/i.test(file.name)||file.size>(/\.html?$/i.test(file.name)?20*1024*1024:250000)){importResult.textContent='仅支持250 KB以内的HTML、JSX、TSX或Vue文件';e.target.value='';return;}
  invalidateImport();importText.value=await file.text();importFormat.value=/\.vue$/i.test(file.name)?'vue':/\.(jsx|tsx)$/i.test(file.name)?'react':'html';
 });
 on(consent.querySelector('input'),'change',()=>{commitButton.disabled=!pendingImport||(pendingImport.warnings.length>0&&!consent.querySelector('input').checked);});
 on(importDialog.querySelector('[data-import-parse]'),'click',parseImport);
 on(commitButton,'click',()=>{if(!pendingImport||commitButton.disabled)return;commitImport(pendingImport);importDialog.close();});
 on(importDialog.querySelector('[data-import-close]'),'click',()=>{invalidateImport();importDialog.close();});
 on(importDialog,'cancel',invalidateImport);
 on(sourcePane.querySelector('[data-source-apply]'),'click',()=>{openImport(sourceInput.value,'html');parseImport();});
 const publicImport=async({source,format='html',acceptWarnings=false})=>{
  const result=await I.parseSource(source,format);
  if(!mounted)throw Error('编辑器已关闭');
  if(result.warnings.length&&!acceptWarnings)return {...result,committed:false};
  commitImport(result);return {warnings:result.warnings,committed:true};
 };
 global.CodePilot.editor2d.importSource=publicImport;
 const liveStyle=document.createElement('style');liveStyle.textContent=C.rules('.ed2-stage')+C.rules('.ed2-catalog');shell.append(liveStyle);
 const styleFields=shell.querySelector('.ed2-style-fields');
 C.fields.forEach(f=>{
   const label=document.createElement('label');label.textContent=f.label;
   const input=document.createElement(f.kind==='select'?'select':'input');input.dataset.style=f.key;
   if(f.kind==='select')f.choices.forEach(([value,text])=>{const o=document.createElement('option');o.value=value;o.textContent=text;input.append(o);});
   else {input.type=f.kind==='text'?'text':'number';if(f.min!==undefined){input.min=f.min;input.max=f.max;input.step=f.step||1;}}
   label.append(input);
   if(f.color){const picker=document.createElement('input');picker.type='color';picker.dataset.colorFor=f.key;picker.setAttribute('aria-label',f.label+'取色');label.append(picker);}
   styleFields.append(label);
 });
 for(const key of ['motion','trigger','duration']){const field=styleFields.querySelector('[data-style="'+key+'"]');customPane.querySelector('[data-custom-page=animation]').append(field.closest('label'));}
 for(const d of C.definitions.filter(d=>d.type.startsWith('shape-'))){const b=document.createElement('button');b.type='button';b.dataset.add=d.type;b.textContent=d.name;customPane.querySelector('.ed2-custom-shapes').append(b);}
 const category=shell.querySelector('[data-component-category]');
 [...new Set(C.definitions.filter(d=>!d.type.startsWith('shape-')).map(d=>d.category))].forEach(name=>{const o=document.createElement('option');o.value=name;o.textContent=name;category.append(o);});

 const variants=[
 {type:'button',name:'描边按钮',style:{background:'transparent',foreground:'#0f766e',borderWidth:1,borderColor:'#0f766e'}},
 {type:'button',name:'胶囊按钮',style:{radius:40,background:'#334155'}},
 {type:'button',name:'轻量按钮',style:{background:'#e0f2fe',foreground:'#075985',radius:8}},
 {type:'button',name:'强调按钮',style:{background:'#1d4ed8',foreground:'#ffffff',radius:4,fontWeight:'600'}},
 {type:'card',name:'阴影卡片',style:{borderWidth:0,radius:16,shadowY:4,shadowBlur:16,shadowColor:'#00000020'}},
 {type:'card',name:'深色卡片',style:{background:'#17212e',foreground:'#eef3f8',borderWidth:0,radius:12}},
 {type:'badge',name:'描边徽标',style:{background:'transparent',foreground:'#7c3aed',borderWidth:1,borderColor:'#a78bfa',radius:16}},
 {type:'heading',name:'衬线标题',style:{fontFamily:'serif',fontSize:28}},
 {type:'input',name:'圆润输入框',style:{background:'#f1f5f9',borderWidth:0,radius:24,padding:14}},
 {type:'progress',name:'青色进度条',style:{foreground:'#0f766e'}}
 ];
 function resourceTab(name){
   shell.querySelectorAll('[data-resource]').forEach(b=>{const active=b.dataset.resource===name;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;});
   shell.querySelector('#ed2-components').hidden=name!=='components';shell.querySelector('#ed2-layers').hidden=name!=='layers';customPane.hidden=name!=='custom';
 }
 on(shell.querySelector('.ed2-resource-tabs'),'click',e=>{const b=e.target.closest('[data-resource]');if(b)resourceTab(b.dataset.resource);});
 on(shell.querySelector('.ed2-resource-tabs'),'keydown',e=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();e.stopPropagation();
   const names=['components','layers','custom'],index=names.indexOf(e.target.dataset.resource);const name=e.key==='Home'?names[0]:e.key==='End'?names[2]:names[(index+(e.key==='ArrowRight'?1:-1)+3)%3];
   resourceTab(name);shell.querySelector('[data-resource="'+name+'"]').focus();
 });
 function catalog(){
   const q=shell.querySelector('[data-component-search]').value.trim().toLowerCase(),group=category.value,list=shell.querySelector('.ed2-catalog');
   list.replaceChildren();
   const entries=C.definitions.filter(d=>!d.type.startsWith('shape-')).map(d=>({...d,variant:null})).concat(variants.map((v,i)=>({...C.find(v.type),name:v.name,variant:i})));
   const featured=['button:base','button:0','card:base','card:5','input:base','input:8','checkbox:base','radio:base','switch:base','heading:base','link:base','navbar:base','tabs:base','carousel:base','image:base','progress:base'];
   entries.sort((a,b)=>{const rank=d=>{const i=featured.indexOf(d.type+':'+(d.variant===null?'base':d.variant));return i<0?100:i;};return rank(a)-rank(b);});
   entries.filter(d=>(!group||d.category===group)&&(!q||(d.name+' '+d.type).toLowerCase().includes(q))).forEach(d=>{
     const card=document.createElement('div');card.className='ed2-component-tile';card.tabIndex=0;card.role='button';card.dataset.add=d.type;card.setAttribute('aria-label','添加'+d.name);
     if(d.variant!==null)card.dataset.variant=d.variant;
     const preview=document.createElement('div');preview.className='ed2-component-preview';preview.setAttribute('aria-hidden','true');preview.inert=true;
     const node=C.create(d.type,'preview');node.style=d.variant!==null?variants[d.variant].style:{};
     const miniature=document.createElement('div');miniature.className='ed2-component-miniature';
     const scale=Math.min(1,104/node.w,66/node.h);
     Object.assign(miniature.style,C.style({...node,x:0,y:0}));miniature.style.position='relative';miniature.style.flexShrink='0';miniature.style.transform='scale('+scale+')';
     const body=document.createElement('div');body.className='cp-body';body.innerHTML=C.content(node);miniature.append(body);preview.append(miniature);
     const label=document.createElement('span');label.className='ed2-component-name';label.textContent=d.name;card.append(preview,label);list.append(card);
   });
   if(!list.childElementCount)list.textContent='没有匹配组件';
 }
 on(shell.querySelector('.ed2-catalog'),'keydown',e=>{if(e.target.matches('[data-add]')&&['Enter',' '].includes(e.key)){e.preventDefault();e.stopPropagation();e.target.click();}});
 on(styleFields,'input',e=>{if(!e.target.dataset.colorFor)return;const input=styleFields.querySelector('[data-style='+e.target.dataset.colorFor+']');input.value=e.target.value;input.dispatchEvent(new Event('change',{bubbles:true}));});
 on(shell.querySelector('[data-component-search]'),'input',catalog);on(category,'change',catalog);catalog();

 function editableRoot(n){
  if(!n?.imported)return null;const el=new DOMParser().parseFromString(n.markup||'','text/html').body.firstElementChild;
  return el&&(/^(img|h[1-6]|p|span|button|a)$/.test(el.localName))&&!el.children.length?el:null;
 }
 function imageNode(n){return n?.type==='image'||(n?.imported&&/^\s*<img[\s>]/i.test(n.markup||''));}
 const upload=document.createElement('input');upload.type='file';upload.accept='.png,.jpg,.jpeg,.webp';upload.multiple=true;upload.hidden=true;upload.setAttribute('aria-label','本地图片');shell.append(upload);
 const replaceImage=document.createElement('button');replaceImage.type='button';replaceImage.dataset.replaceImage='';replaceImage.textContent='替换图片';properties.prepend(replaceImage);replaceImage.hidden=true;
 let replacing=false;
 on(replaceImage,'click',()=>{replacing=true;upload.multiple=false;upload.click();});
 async function addImages(files,point,replace=false){
  const epoch=imageEpoch,target=replace?selected:null,containerId=point?.containerId||(!point&&M.get(scene,selected)?.type==='container'?selected:null);
  try{
   if(files.length>6)throw Error('每次最多添加6张图片');
   const images=[];for(const file of files)images.push(await global.Editor2DImages.decode(file));
   if(!mounted||epoch!==imageEpoch)return;
   if(images.reduce((sum,i)=>sum+i.src.length,0)+scene.nodes.reduce((sum,n)=>sum+(n.src?.length||n.markup?.length||0),0)>16*1024*1024)throw Error('图片总量过大');
   const before=M.clone(scene);
   images.forEach((img,i)=>{
    let n=target&&M.get(scene,target);
    if(n&&!imageNode(n))throw Error('选中组件不是图片');
    if(!n){
     while(scene.nodes.some(n=>n.id==='added-'+(serial+1)))serial++;
     n=C.create('image','added-'+(++serial));
     const scale=Math.min(Math.max(1,24/Math.min(img.width,img.height)),320/img.width,(scene.height-48)/img.height);n.w=Math.max(24,Math.round(img.width*scale));n.h=Math.max(24,Math.round(img.height*scale));
     n.x=Math.round(Math.max(0,Math.min(scene.width-n.w,(point?.x??scene.width/2)-n.w/2+i*20)));
     n.y=Math.round(Math.max(0,Math.min(scene.height-n.h,(point?.y??scene.height/2)-n.h/2+i*20)));scene.nodes.push(n);
     const parent=M.get(scene,containerId);if(parent?.type==='container'){const r=M.rect(scene,parent.id),ratio=Math.min(1,parent.w/n.w,parent.h/n.h);n.w*=ratio;n.h*=ratio;n.x=Math.max(r.x,Math.min(r.x+parent.w-n.w,n.x));n.y=Math.max(r.y,Math.min(r.y+parent.h-n.h,n.y));M.reparent(scene,n.id,parent.id);}
    }
    n.type='image';n.imported=false;delete n.markup;n.src=img.src;n.name=img.name;n.text=img.name;
    selected=n.id;
   });
   remember(before);draw();
  }catch(error){message(error.message,true);}
 }
 on(upload,'change',()=>{const files=[...upload.files];upload.value='';if(files.length)addImages(files,null,replacing);replacing=false;});
 const preview=document.createElement('dialog');preview.className='ed2-preview';preview.innerHTML='<header><h2>整体预览</h2><select aria-label="预览设备"><option value="100%">填满窗口</option><option value="390px">手机</option><option value="768px">平板</option><option value="1440px">电脑</option></select><button data-preview-close>关闭预览</button></header><iframe title="运行页面" sandbox="allow-scripts"></iframe>';shell.append(preview);
 on(preview.querySelector('select'),'change',e=>{preview.querySelector('iframe').style.width=e.target.value;});
 function runPreview(){
  const html=C.exportHTML(scene,{full:true}),doc=new DOMParser().parseFromString(html,'text/html');doc.querySelectorAll('script').forEach(s=>s.remove());
  for(const path of ['runtime.js','preview-runtime.js']){const script=doc.createElement('script');script.src=new URL('js/editor2d/'+path,location.href).href;doc.body.append(script);}
  preview.showModal();const frame=document.createElement('iframe');frame.title='运行页面';frame.setAttribute('sandbox','allow-scripts');preview.querySelector('iframe').replaceWith(frame);frame.style.width=preview.querySelector('select').value;frame.srcdoc='<!doctype html>'+doc.documentElement.outerHTML;
 }
 on(preview.querySelector('[data-preview-close]'),'click',()=>{preview.close();preview.querySelector('iframe').srcdoc='';});
 on(preview,'cancel',()=>preview.querySelector('iframe').srcdoc='');
 const dialog=document.createElement('dialog');dialog.className='ed2-export';
 dialog.innerHTML='<header><h2>导出 HTML</h2><button data-export="close">关闭</button></header><label>HTML 代码<textarea readonly rows="12" aria-label="HTML 代码"></textarea></label><footer><button data-export="copy">复制 HTML 片段</button><button data-export="download">下载 HTML</button></footer><p role="status" class="ed2-export-status"></p>';
 shell.append(dialog);
 on(dialog,'click',async e=>{
   const action=e.target.closest('[data-export]')?.dataset.export;if(!action)return;
   if(action==='close')dialog.close();
   if(action==='copy'){
     try{await navigator.clipboard.writeText(dialog.querySelector('textarea').value);dialog.querySelector('[role=status]').textContent='已复制，可粘贴到 HTML 的 body 内。';}
     catch{dialog.querySelector('textarea').select();dialog.querySelector('[role=status]').textContent='请按 Ctrl+C 复制已选中的代码。';}
   }
   if(action==='download'){
     const url=URL.createObjectURL(new Blob([C.exportHTML(scene,{full:true})],{type:'text/html;charset=utf-8'})),a=document.createElement('a');
     a.href=url;a.download='codepolit-page.html';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
   }
 });
 const work=shell.querySelector('.ed2-work'),layout=shell.querySelector('.ed2-layout'),selection=shell.querySelector('.ed2-selection');
 const scrollbar=document.createElement('div');scrollbar.className='ed2-canvas-scrollbar';scrollbar.tabIndex=0;scrollbar.setAttribute('aria-label','画布垂直滚动');
 const scrollSpace=document.createElement('div');scrollbar.append(scrollSpace);work.append(scrollbar);
 let scrollMax=24,expectedScroll=0;
 on(scrollbar,'scroll',()=>{if(Math.abs(scrollbar.scrollTop-expectedScroll)<.5)return;ty=scrollMax-scrollbar.scrollTop;camera();});
 on(scrollbar,'pointerdown',e=>e.stopPropagation());
 on(scrollbar,'wheel',e=>e.stopPropagation());

 on(work,'dragover',e=>{if(e.dataTransfer?.types.includes('Files')){e.preventDefault();work.classList.add('is-file-drop');}});
 on(work,'dragleave',e=>{if(!work.contains(e.relatedTarget))work.classList.remove('is-file-drop');});
 on(work,'drop',e=>{if(!e.dataTransfer?.files.length)return;e.preventDefault();work.classList.remove('is-file-drop');const point=cameraPoint(e),hit=e.target.closest('[data-node]');let n=hit&&M.get(scene,hit.dataset.node);while(n&&n.type!=='container')n=M.get(scene,n.parentId);point.containerId=n?.id;addImages([...e.dataTransfer.files],point);});
 on(shell,'paste',e=>{
  if(/INPUT|TEXTAREA/.test(e.target.tagName)||importDialog.open||dialog?.open)return;
  const images=[...e.clipboardData.items].filter(i=>i.type.startsWith('image/')).map(i=>i.getAsFile()).filter(Boolean);
  if(images.length){e.preventDefault();addImages(images);}
 });
 const panels=Object.fromEntries(['left','right'].map(side=>[side,shell.querySelector('[data-panel="'+side+'"]')]));
 const cameraPoint=e=>{const r=stage.getBoundingClientRect();return {x:(e.clientX-r.left)/zoom,y:(e.clientY-r.top)/zoom};};
 function syncSelection(){
   if(!selected){selection.hidden=true;return;}
   const n=M.get(scene,selected),r=M.rect(scene,selected),f=M.feedback(scene,selected,gesture?gesture.parentId:n.parentId);
   selection.hidden=false;selection.classList.toggle('is-warning',!!f.warning);
   Object.assign(selection.style,{left:(tx+r.x*zoom)+'px',top:(ty+r.y*zoom)+'px',width:(n.w*zoom)+'px',height:(n.h*zoom)+'px'});
   selection.querySelector('.ed2-selection-size').textContent=n.w+' × '+n.h;
 }
 function camera(){
 const height=work.clientHeight,minimum=Math.min(24,height-scene.height*zoom-24,ty);scrollMax=Math.max(24,ty);
 scrollSpace.style.height=(height+scrollMax-minimum)+'px';expectedScroll=scrollMax-ty;
 if(Math.abs(scrollbar.scrollTop-expectedScroll)>.5)scrollbar.scrollTop=expectedScroll;
 stage.style.transform='translate('+tx+'px,'+ty+'px) scale('+zoom+')';shell.querySelector('.ed2-zoom').textContent=Math.round(zoom*100)+'%';syncSelection();}
 function zoomAt(next,x,y){const old=zoom;zoom=Math.max(.25,Math.min(3,next));tx=x-(x-tx)*zoom/old;ty=y-(y-ty)*zoom/old;camera();}

 const widths={left:304,right:420}, remembered={left:304,right:420};
 const splitters={};
 ['left','right'].forEach(side=>{
   const splitter=panels[side].querySelector('.ed2-panel-resize');
   splitter.dataset.dock=side;splitter.setAttribute('aria-controls',panels[side].id);
   splitter.title=side==='right'?'向左展开，向右收起；双击切换':'向右展开，向左收起；双击切换';
   layout.insertBefore(splitter,side==='left'?work:panels.right);splitters[side]=splitter;
 });
 function fit(){
   const w=work.clientWidth,h=work.clientHeight;
   zoom=Math.max(.25,Math.min(1,(w-48)/scene.width,(h-64)/scene.height));
   tx=(w-scene.width*zoom)/2;ty=(h-scene.height*zoom)/2;camera();
 }
 function setDock(side,requested){
   const other=side==='left'?'right':'left';
   const max=Math.max(0,Math.min(480,layout.clientWidth-176-widths[other]));
   const width=requested<100||max<160?0:Math.min(max,Math.max(160,requested));
   widths[side]=width;if(width)remembered[side]=width;
   panels[side].hidden=width===0;
   layout.style.setProperty('--'+side+'-width',width+'px');
   const toggle=shell.querySelector('[data-panel-toggle="'+side+'"]');
   toggle.setAttribute('aria-expanded',String(width>0));
   splitters[side].setAttribute('aria-valuemin','0');
   splitters[side].setAttribute('aria-valuemax',String(Math.max(0,max)));
   splitters[side].setAttribute('aria-valuenow',String(Math.round(width)));
   splitters[side].setAttribute('aria-valuetext',width?Math.round(width)+' 像素':'已收起，拖动展开');
   splitters[side].classList.toggle('is-collapsed',!width);
 }
 function togglePanel(side,hidden){
   if(!hidden){
     const other=side==='left'?'right':'left';
     if(layout.clientWidth-176-widths[other]<160)setDock(other,0);
   }
   setDock(side,hidden?0:remembered[side]);
 }
 on(layout,'pointerdown',e=>{
   const splitter=e.target.closest('[data-dock]');
   if(!splitter||e.button!==0||gesture||pan||panelGesture)return;
   e.preventDefault();splitter.focus({preventScroll:true});
   panelGesture={pointerId:e.pointerId,side:splitter.dataset.dock,x:e.clientX,width:widths[splitter.dataset.dock],before:{...widths}};
   layout.setPointerCapture(e.pointerId);
 });
 on(layout,'pointermove',e=>{
   const g=panelGesture;if(!g||g.pointerId!==e.pointerId)return;
   setDock(g.side,g.width+(e.clientX-g.x)*(g.side==='right'?-1:1));
 });
 function endPanel(e,cancel=false){
   const g=panelGesture;if(!g||g.pointerId!==e.pointerId)return;panelGesture=null;
   if(cancel){setDock('left',0);setDock('right',0);setDock('left',g.before.left);setDock('right',g.before.right);}
   if(layout.hasPointerCapture(e.pointerId))layout.releasePointerCapture(e.pointerId);
 }
 on(layout,'pointerup',e=>endPanel(e));on(layout,'pointercancel',e=>endPanel(e,true));on(layout,'lostpointercapture',e=>endPanel(e,true));
 on(layout,'dblclick',e=>{const splitter=e.target.closest('[data-dock]');if(splitter)togglePanel(splitter.dataset.dock,!!widths[splitter.dataset.dock]);});
 on(layout,'keydown',e=>{
   const splitter=e.target.closest('[data-dock]');
   if(e.key==='Escape'&&panelGesture){e.stopPropagation();endPanel({pointerId:panelGesture.pointerId},true);return;}
   if(!splitter)return;const side=splitter.dataset.dock;
   if(['Enter',' '].includes(e.key)){e.preventDefault();e.stopPropagation();togglePanel(side,!!widths[side]);return;}
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
   e.preventDefault();e.stopPropagation();
   if(e.key==='Home')setDock(side,0);
   else if(e.key==='End')togglePanel(side,false);
   else {const d=(e.key==='ArrowRight'?1:-1)*(side==='right'?-1:1);
     setDock(side,widths[side]===0&&d>0?160:widths[side]+d*(e.shiftKey?40:10));}
 });
 on(work,'wheel',e=>{e.preventDefault();if(gesture||pan||panelGesture)return;const r=work.getBoundingClientRect(),delta=e.deltaY*(e.deltaMode===1?16:e.deltaMode===2?work.clientHeight:1);if(scrollMode.value==='scroll'&&!e.ctrlKey&&!e.metaKey){tx-=e.deltaX;ty-=delta;camera();return;}zoomAt(zoom*Math.exp(-Math.max(-100,Math.min(100,delta))*.002),e.clientX-r.left,e.clientY-r.top);},{passive:false});
 on(work,'pointerdown',e=>{
   if(e.target.closest('.ed2-canvas-scrollbar')||(e.button!==1&&!(e.button===0&&(spaceHeld||handMode)))||gesture||panelGesture)return;e.preventDefault();e.stopPropagation();pan={id:e.pointerId,x:e.clientX,y:e.clientY,tx,ty};work.setPointerCapture(e.pointerId);work.classList.add('is-panning');
 },{capture:true});
 on(work,'pointermove',e=>{if(!pan||pan.id!==e.pointerId)return;tx=pan.tx+e.clientX-pan.x;ty=pan.ty+e.clientY-pan.y;camera();});
 const endPan=e=>{if(!pan||pan.id!==e.pointerId)return;pan=null;work.classList.remove('is-panning');if(work.hasPointerCapture(e.pointerId))work.releasePointerCapture(e.pointerId);};
 on(work,'pointerup',endPan);on(work,'pointercancel',endPan);on(work,'lostpointercapture',endPan);
 on(work,'auxclick',e=>{if(e.button===1)e.preventDefault();});
 on(shell,'click',e=>{
   const toggle=e.target.closest('[data-panel-toggle]'),close=e.target.closest('[data-panel-close]'),button=e.target.closest('[data-camera]');
   if(toggle)togglePanel(toggle.dataset.panelToggle,!panels[toggle.dataset.panelToggle].hidden);
   if(close)togglePanel(close.dataset.panelClose,true);
   if(button&&!gesture){const action=button.dataset.camera;if(action==='fit')fit();else zoomAt(action==='reset'?1:zoom*(action==='in'?1.2:1/1.2),work.clientWidth/2,work.clientHeight/2);}
 });
 function message(text,warning=false){
 clearTimeout(messageTimer);status.textContent=warning?text:'';status.dataset.warning=String(warning);
 status.classList.toggle('is-visible',warning);if(warning)messageTimer=setTimeout(()=>status.classList.remove('is-visible'),2600);
 }
 function remember(before){past.push(before);if(past.length>50)past.shift();future=[];}
 function controls(){
 canvasBar.querySelectorAll('[data-canvas-size]').forEach(el=>el.value=scene[el.dataset.canvasSize]);
 canvasBar.querySelector('[data-device]').value=[...canvasBar.querySelector('[data-device]').options].some(o=>o.value===scene.width+','+scene.height)?scene.width+','+scene.height:'custom';
 const choice=M.get(scene,selected);choicePanel.hidden=!['radio','checkbox','switch'].includes(choice?.type);choicePanel.querySelectorAll('[data-choice]').forEach(el=>{if(el.type==='checkbox')el.checked=!!choice?.checked;else el.value=choice?.[el.dataset.choice]||'';});
 const activeNode=M.get(scene,selected),binding=activeNode?.action||{};actionPanel.hidden=activeNode?.type!=='button';
 actionPanel.querySelectorAll('[data-bind]').forEach(el=>el.value=binding[el.dataset.bind]||({kind:'none',method:'GET'}[el.dataset.bind]||''));
 actionPanel.querySelector('[data-binding-url]').hidden=!binding.kind||binding.kind==='none';
 actionPanel.querySelector('[data-binding-method]').hidden=binding.kind!=='request';
 actionPanel.querySelector('[data-binding-body]').hidden=binding.kind!=='request'||(binding.method||'GET')==='GET';

 syncCode();
 shell.querySelector('[data-act=undo]').disabled=!past.length;shell.querySelector('[data-act=redo]').disabled=!future.length;
 shell.querySelector('[data-field=w]').max=scene.width;shell.querySelector('[data-field=h]').max=scene.height;
 const n=M.get(scene,selected);replaceImage.hidden=!imageNode(n);shell.querySelectorAll('[data-field]').forEach(input=>{input.disabled=!n||(n.imported&&input.dataset.field==='text'&&!editableRoot(n));input.value=n?n[input.dataset.field]:'';});
 
 const v=n?C.values(n):null;
 shell.querySelectorAll('[data-style]').forEach(input=>{input.disabled=!n;input.value=n?v[input.dataset.style]:'';});
 shell.querySelectorAll('[data-color-for]').forEach(input=>{const color=v?.[input.dataset.colorFor]||'';input.value=/^#[0-9a-f]{6,8}$/i.test(color)?color.slice(0,7):'#000000';input.disabled=!n;});
 shell.querySelectorAll('[data-extra]').forEach(input=>{
   const key=input.dataset.extra,types={href:['link'],src:['image'],detail:['details','card'],value:['progress','range']}[key];
   input.closest('label').hidden=!n||!types.includes(n.type);input.value=n?(n[key]??(key==='value'?50:'')):'';input.disabled=!n;
 });
 shell.querySelector('.ed2-parent').textContent=n?(M.get(scene,n.parentId)?.name||'页面画布'):'未选择';
 }
 function draw(){
 stage.style.width=scene.width+'px';stage.style.height=scene.height+'px';
 stage.replaceChildren();tree.replaceChildren();
 function children(parentId,parent,depth){scene.nodes.filter(n=>n.parentId===parentId).forEach(n=>{
 const el=document.createElement('div');el.className='ed2-node';el.dataset.node=n.id;el.dataset.kind=n.type;el.setAttribute('role','group');el.setAttribute('aria-label',n.name);el.tabIndex=0;
 const body=document.createElement('div');body.className='cp-body';body.innerHTML=C.content(n);el.append(body);
 parent.append(el);
 const row=document.createElement('button');row.type='button';row.dataset.select=n.id;row.style.paddingLeft=(8+depth*16)+'px';row.textContent=(n.type==='container'?'▣ ':'↳ ')+n.name;row.setAttribute('aria-pressed',String(n.id===selected));tree.append(row);
 children(n.id,el,depth+1);});}
 children(null,stage,0);paint();controls();
 }
 function paint(){
 stage.querySelectorAll('.ed2-size').forEach(el=>el.remove());
 stage.querySelectorAll('[data-node]').forEach(el=>{const n=M.get(scene,el.dataset.node);
 Object.assign(el.style,{left:n.x+'px',top:n.y+'px',width:n.w+'px',height:n.h+'px'});
 Object.assign(el.style,C.style(n,M.get(scene,n.parentId)));el.dataset.hover=C.values(n).hover;
 const effect=C.values(n);el.dataset.motion=effect.motion;el.dataset.trigger=effect.trigger;el.style.setProperty('--cp-duration',effect.duration+'s');
 el.classList.toggle('is-multi-selected',multi.has(n.id));el.classList.toggle('is-selected',n.id===selected);el.classList.toggle('is-dragging',!!(gesture?.active&&n.id===selected));el.classList.remove('is-conflict','is-target');});
 if(!selected){syncSelection();return;}
 const f=M.feedback(scene,selected,gesture?gesture.parentId:M.get(scene,selected).parentId),el=stage.querySelector('[data-node="'+selected+'"]');
 el.classList.toggle('is-conflict',f.warning);
 f.overlaps.forEach(id=>stage.querySelector('[data-node="'+id+'"]')?.classList.add('is-conflict'));
 if(gesture?.active&&f.parentId)stage.querySelector('[data-node="'+f.parentId+'"]')?.classList.add('is-target');
 syncSelection();
 if(gesture?.active)message(f.crossing?'正在跨出父容器 · 完全移出后可释放':f.overlaps.length?'组件重叠 · 松手可保留，或继续移动避开':'可放置 → '+(M.get(scene,f.parentId)?.name||'页面画布'),f.warning);
 }
 function finish(cancel){
 if(!gesture)return;clearTimeout(gesture.timer);const g=gesture;gesture=null;
 if(g.active){const f=M.feedback(scene,selected,g.parentId);
 if(cancel||f.crossing){scene=g.before;message(cancel?'已取消拖动':'仍跨在父容器边界，已还原位置',!cancel);}
 else{M.reparent(scene,selected,f.parentId);if(JSON.stringify(scene)!==JSON.stringify(g.before))remember(g.before);message('已放置 · 父级：'+(M.get(scene,f.parentId)?.name||'页面画布')+(f.overlaps.length?' · 存在组件重叠':''),!!f.overlaps.length);}}
 if(stage.hasPointerCapture(g.pointerId))stage.releasePointerCapture(g.pointerId);if(selection.hasPointerCapture(g.pointerId))selection.releasePointerCapture(g.pointerId);draw();
 }
 on(stage,'click',e=>e.preventDefault());
 on(stage,'pointerdown',e=>{
 const target=e.target.closest('[data-node]');if(!target||e.button!==0||gesture||pan||panelGesture||spaceHeld||handMode)return;e.preventDefault();
 let id=target.dataset.node;if(!e.altKey){let node=M.get(scene,id);while(node?.parentId){const p=M.get(scene,node.parentId);if(p?.isGroup)id=p.id;node=p;}}
 if(e.shiftKey){if(!multi.size&&selected)multi.add(selected);multi.has(id)?multi.delete(id):multi.add(id);selected=id;paint();controls();return;}multi.clear();
 const n=M.get(scene,id),pointer=cameraPoint(e);
 selected=id;gesture={id,pointerId:e.pointerId,startX:e.clientX,startY:e.clientY,worldX:pointer.x,worldY:pointer.y,parentId:n.parentId,before:M.clone(scene),active:true};
 stage.setPointerCapture(e.pointerId);stage.querySelector('[data-node="'+id+'"]')?.focus({preventScroll:true});paint();controls();
 tree.querySelectorAll('[data-select]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.select===id)));
 });
 on(stage,'pointermove',e=>{
 const g=gesture;if(!g||e.pointerId!==g.pointerId)return;
 if(!g.active){if(Math.hypot(e.clientX-g.startX,e.clientY-g.startY)>8)finish(true);return;}
 const n=M.get(scene,g.id),parent=n.parentId?M.rect(scene,n.parentId):{x:0,y:0},world=M.rect(g.before,g.id),pointer=cameraPoint(e);
 n.x=Math.round(Math.max(0,Math.min(scene.width-n.w,world.x+pointer.x-g.worldX))-parent.x);
 n.y=Math.round(Math.max(0,Math.min(scene.height-n.h,world.y+pointer.y-g.worldY))-parent.y);
 paint();controls();
 });

 on(selection,'pointerdown',e=>{
   const handle=e.target.closest('[data-handle]');if(!handle||e.button!==0||gesture||pan||panelGesture||spaceHeld||handMode||!selected)return;
   e.preventDefault();e.stopPropagation();const pointer=cameraPoint(e),n=M.get(scene,selected);
   shell.focus({preventScroll:true});gesture={id:selected,pointerId:e.pointerId,parentId:n.parentId,before:M.clone(scene),active:true,resize:handle.dataset.handle,worldX:pointer.x,worldY:pointer.y};
   selection.setPointerCapture(e.pointerId);
 });
 on(selection,'pointermove',e=>{
   const g=gesture;if(!g?.resize||g.pointerId!==e.pointerId)return;
   const n=M.get(scene,g.id),start=M.get(g.before,g.id),box=M.rect(g.before,g.id),p=cameraPoint(e);
   const dx=Math.round(p.x-g.worldX),dy=Math.round(p.y-g.worldY);
   let left=box.x,top=box.y,right=box.x+start.w,bottom=box.y+start.h;
   if(g.resize.includes('e'))right=Math.min(scene.width,Math.max(left+24,right+dx));
   if(g.resize.includes('s'))bottom=Math.min(scene.height,Math.max(top+24,bottom+dy));
   if(g.resize.includes('w'))left=Math.max(0,Math.min(right-24,left+dx));
   if(g.resize.includes('n'))top=Math.max(0,Math.min(bottom-24,top+dy));
   n.x=start.x+left-box.x;n.y=start.y+top-box.y;if(n.isGroup){scene.nodes.filter(c=>M.ancestors(scene,c.id).includes(n.id)).forEach(c=>{const old=M.get(g.before,c.id);c.x=old.x*(right-left)/start.w;c.y=old.y*(bottom-top)/start.h;c.w=old.w*(right-left)/start.w;c.h=old.h*(bottom-top)/start.h;});}n.w=right-left;n.h=bottom-top;paint();controls();
 });
 on(selection,'pointerup',e=>{if(gesture?.pointerId===e.pointerId){finish(false);if(selection.hasPointerCapture(e.pointerId))selection.releasePointerCapture(e.pointerId);}});
 on(selection,'pointercancel',()=>finish(true));on(selection,'lostpointercapture',()=>finish(true));

 on(stage,'pointerup',e=>{if(gesture?.pointerId===e.pointerId)finish(false);});
 on(stage,'pointercancel',()=>finish(true));on(stage,'lostpointercapture',()=>finish(true));on(stage,'contextmenu',e=>{e.preventDefault();const node=e.target.closest('[data-node]');if(!node||gesture)return;selected=node.dataset.node;draw();menu.hidden=false;menu.style.left=Math.min(e.clientX,innerWidth-150)+'px';menu.style.top=Math.min(e.clientY,innerHeight-60)+'px';menu.querySelector('button').focus();});
 const menu=document.createElement('div');menu.className='ed2-context-menu';menu.hidden=true;menu.setAttribute('role','menu');menu.innerHTML='<button role="menuitem">删除组件</button>';shell.append(menu);
 function deleteSelected(){if(!selected||gesture)return;const before=M.clone(scene),id=selected;scene.nodes=scene.nodes.filter(n=>n.id!==id&&!M.ancestors(before,n.id).includes(id));selected=null;remember(before);menu.hidden=true;draw();shell.focus();}
 on(menu,'click',deleteSelected);on(shell,'pointerdown',e=>{if(!menu.contains(e.target))menu.hidden=true;});
 on(menu,'keydown',e=>{if(e.key==='Escape'){menu.hidden=true;shell.focus();e.stopPropagation();}});

 on(tree,'click',e=>{const b=e.target.closest('[data-select]');if(b){if(e.shiftKey){if(!multi.size&&selected)multi.add(selected);multi.has(b.dataset.select)?multi.delete(b.dataset.select):multi.add(b.dataset.select);}else multi.clear();selected=b.dataset.select;draw();stage.querySelector('[data-node='+selected+']')?.focus({preventScroll:true});message('已选择 '+M.get(scene,selected).name);}});
 on(stage,'focusin',e=>{
 const el=e.target.closest('[data-node]');if(!el||gesture)return;
 selected=el.dataset.node;paint();controls();tree.querySelectorAll('[data-select]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.select===selected)));
 });
 function commitEdit(before){
 const f=M.feedback(scene,selected,M.get(before,selected).parentId);
 if(f.crossing){scene=before;message('组件跨出父容器边界，修改已还原',true);}
 else{M.reparent(scene,selected,f.parentId);remember(before);message(f.warning?'修改已应用 · 存在组件重叠':'修改已应用',f.warning);}draw();
 }

 on(shell,'change',e=>{
   const input=e.target,n=M.get(scene,selected);if(!n||gesture)return;
   const before=M.clone(scene);
   if(input.dataset.style){
     if(input.dataset.style==='positionMode'&&input.value==='sticky'&&n.parentId){controls();message('吸顶组件请先移到页面顶层',true);return;}
     if(!C.update(n,input.dataset.style,input.value)){controls();message('样式值无效：颜色使用 #RGB / #RRGGBB / #RRGGBBAA 或 transparent',true);return;}
   }else if(input.dataset.extra){
     const key=input.dataset.extra;
     if(key==='href'||key==='src'){if(input.value&&!C.safeURL(input.value,key==='src')){controls();message('地址格式不支持',true);return;}n[key]=input.value;}
     else if(key==='value'){const value=Number(input.value);if(!Number.isFinite(value)||value<0||value>100){controls();return;}n.value=value;}
     else n[key]=input.value.slice(0,1200);
   }else if(input.matches('[data-preset]')){
     const presets={round:{radius:24},outline:{background:'transparent',foreground:'#0f766e',borderWidth:2,borderColor:'#0f766e'},elevated:{shadowY:6,shadowBlur:18,shadowColor:'#00000026'}};
     if(!presets[input.value])return;n.style={...(n.style||{}),...presets[input.value]};input.value='';
   }else return;
   remember(before);draw();message('组件样式已更新');
 });
 on(shell,'change',e=>{
 const field=e.target.dataset.field;if(!field||!selected||gesture)return;
 const before=M.clone(scene),n=M.get(scene,selected);
 if(['x','y','w','h'].includes(field)){
 const value=Number(e.target.value);if(!e.target.value||!Number.isFinite(value)||(['w','h'].includes(field)&&value<24)){controls();message('请输入有效尺寸，宽高至少 24 px',true);return;}
 if(n.isGroup&&['w','h'].includes(field))M.scaleChildren(scene,n.id,field==='w'?value/n.w:1,field==='h'?value/n.h:1);n[field]=Math.round(value);
 if(!M.contains({x:0,y:0,w:scene.width,h:scene.height},M.rect(scene,selected))){scene=before;controls();message('组件须位于页面画布内',true);return;}
 }else {n[field]=e.target.value.slice(0,field==='name'?80:1200);if(field==='text'&&n.imported){const el=editableRoot(n);if(el){if(el.localName==='img')el.setAttribute('alt',n.text);else el.textContent=n.text;n.markup=el.outerHTML;}}}commitEdit(before);
 });

 function insertComponent(type,variant,point){
   const before=M.clone(scene);while(scene.nodes.some(n=>n.id==='added-'+(serial+1)))serial++;
   const id='added-'+(++serial),n=C.create(type,id),parent=M.get(scene,selected);
   n.w=Math.min(n.w,scene.width);n.h=Math.min(n.h,scene.height);
   if(variant!==undefined&&variants[Number(variant)]?.type===type){n.style={...variants[Number(variant)].style};n.name=variants[Number(variant)].name;}
   n.x=24+(serial*20)%120;n.y=24+(serial*68)%Math.max(1,scene.height-n.h-48);
   if(point){n.x=Math.round(Math.max(0,Math.min(scene.width-n.w,point.x-n.w/2)));n.y=Math.round(Math.max(0,Math.min(scene.height-n.h,point.y-n.h/2)));}
   else if(parent?.type==='container'&&n.w+32<=parent.w&&n.h+32<=parent.h){n.parentId=parent.id;n.x=16;n.y=16;}
   scene.nodes.push(n);if(point)M.reparent(scene,id,M.feedback(scene,id,null).parentId);
   selected=id;remember(before);draw();
 }
 on(shell.querySelector('.ed2-catalog'),'pointerdown',e=>{
   const tile=e.target.closest('[data-add]');if(!tile||e.button!==0||gesture||panelGesture||pan)return;
   libraryGesture={pointerId:e.pointerId,x:e.clientX,y:e.clientY,type:tile.dataset.add,variant:tile.dataset.variant,name:tile.getAttribute('aria-label'),active:false};
 });
 on(shell,'pointermove',e=>{
   const g=libraryGesture;if(!g||g.pointerId!==e.pointerId)return;
   if(!g.active&&Math.hypot(e.clientX-g.x,e.clientY-g.y)>4){
     g.active=true;shell.setPointerCapture(e.pointerId);const ghost=document.createElement('div');ghost.className='ed2-library-ghost';ghost.textContent=g.name;shell.append(ghost);g.ghost=ghost;
   }
   if(g.active){e.preventDefault();g.ghost.style.left=(e.clientX+14)+'px';g.ghost.style.top=(e.clientY+14)+'px';}
 });
 function endLibrary(e,cancel=false){
   const g=libraryGesture;if(!g||g.pointerId!==e.pointerId)return;libraryGesture=null;g.ghost?.remove();
   if(g.active){
     suppressCatalogClick=true;setTimeout(()=>suppressCatalogClick=false,0);
     if(shell.hasPointerCapture(e.pointerId))shell.releasePointerCapture(e.pointerId);
     const r=work.getBoundingClientRect();
     if(!cancel&&e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom){
       const point=cameraPoint(e);
       if(point.x>=0&&point.x<=scene.width&&point.y>=0&&point.y<=scene.height)insertComponent(g.type,g.variant,point);
     }
   }
 }
 on(shell,'pointerup',e=>endLibrary(e));on(shell,'pointercancel',e=>endLibrary(e,true));on(shell,'lostpointercapture',e=>endLibrary(e,true));
 on(shell,'click',e=>{
 const add=e.target.closest('[data-add]'),act=e.target.closest('[data-act]');if(gesture)return;
 if(add){if(suppressCatalogClick){suppressCatalogClick=false;return;}insertComponent(add.dataset.add,add.dataset.variant);}
 if(!act)return;
 if(act.dataset.act==='undo'&&past.length){future.push(M.clone(scene));scene=past.pop();}
 if(act.dataset.act==='redo'&&future.length){past.push(M.clone(scene));scene=future.pop();}
 if(act.dataset.act==='image'){replacing=false;upload.multiple=true;upload.click();return;}
 if(act.dataset.act==='preview'){runPreview();return;}
 if(act.dataset.act==='import'){openImport();return;}
 if(act.dataset.act==='export'){dialog.querySelector('textarea').value=C.exportHTML(scene);dialog.querySelector('[role=status]').textContent='';dialog.showModal();return;}
 if(!M.get(scene,selected))selected=null;draw();
 });
 on(shell,'keydown',e=>{
 if(e.key==='Escape'&&(e.target===sourceInput||importDialog.open||dialog.open||preview.open))return;
 if(e.key==='Escape'){spaceHeld=false;setHand(false);finish(true);if(libraryGesture)endLibrary({pointerId:libraryGesture.pointerId},true);return;}if(dialog.open||importDialog.open||preview.open||/INPUT|TEXTAREA|SELECT|BUTTON/.test(e.target.tagName)||!selected||gesture)return;
 if(['Delete','Backspace'].includes(e.key)){e.preventDefault();deleteSelected();return;}
 const dirs={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};if(!dirs[e.key])return;e.preventDefault();
 const before=M.clone(scene),n=M.get(scene,selected),d=dirs[e.key],step=e.shiftKey?10:1;n.x+=d[0]*step;n.y+=d[1]*step;
 if(!M.contains({x:0,y:0,w:scene.width,h:scene.height},M.rect(scene,selected))){scene=before;message('已到达画布边界',true);return;}
 commitEdit(before);stage.querySelector('[data-node="'+selected+'"]')?.focus({preventScroll:true});
 });
 

 setDock('left',layout.clientWidth<800?0:304);
 setDock('right',layout.clientWidth<1000?0:420);
 let previousWidth=layout.clientWidth,cameraW=work.clientWidth,cameraH=work.clientHeight;
 const observer=new ResizeObserver(()=>{
   const width=layout.clientWidth;
   if(width<800&&previousWidth>=800){setDock('left',0);setDock('right',0);}
   else {setDock('left',widths.left);setDock('right',widths.right);}
   previousWidth=width;const nextW=work.clientWidth,nextH=work.clientHeight;tx+=(nextW-cameraW)/2;ty+=(nextH-cameraH)/2;cameraW=nextW;cameraH=nextH;camera();
 });observer.observe(layout);observer.observe(work);
 draw();fit();message('滚轮缩放 · 中键平移 · 长按组件拖动 · 拖动空心点调整尺寸');

 return ()=>{mounted=false;imageEpoch++;if(preview.open)preview.close();preview.querySelector('iframe').srcdoc='';finish(true);importVersion++;if(importDialog.open)importDialog.close();if(global.CodePilot.editor2d.importSource===publicImport)delete global.CodePilot.editor2d.importSource;clearTimeout(messageTimer);libraryGesture?.ghost?.remove();if(dialog.open)dialog.close();observer.disconnect();abort.abort();document.body.classList.remove('ed2-open');host.replaceChildren();};
}
global.CodePilot=global.CodePilot||{};global.CodePilot.editor2d={mount};global.CodePilot.pages=global.CodePilot.pages||{};global.CodePilot.pages.editor2d={title:'2D 可视化搭建',render:mount};
const host=document.getElementById('editor-host');if(host)mount(host);
})(window);

