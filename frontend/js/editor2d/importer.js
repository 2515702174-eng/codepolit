/* Static source ingestion. Scripts never execute; layout is measured in a sandbox. */
(function(root){'use strict';
const C=root.Editor2DComponents;
const tags=new Set('div span p section article header footer main nav aside h1 h2 h3 h4 h5 h6 button a img input textarea select option label ul ol li table thead tbody tr td th details summary progress hr br strong em b i small code pre blockquote figure figcaption'.split(' '));
const atomic=new Set('button a img input textarea select ul ol table details progress hr'.split(' '));
const attrs=new Set('class id style title alt href src type value placeholder name checked selected disabled readonly required min max step rows cols open role tabindex aria-label aria-labelledby aria-describedby aria-hidden aria-checked aria-expanded aria-controls aria-selected aria-current aria-roledescription scope colspan rowspan data-trigger data-cp-group data-cp-choice data-cp-action data-cp-id data-cp-type data-cp-scene data-cp-width data-cp-height data-cp-content data-cp-name data-hover data-motion data-position data-origin-y data-sticky-offset data-autoplay data-interval data-duration data-prev data-next data-slide data-pause'.split(' '));
function cleanCSS(text,warn){
 if(/url\s*\(|@import|expression\s*\(|behavior\s*:|-moz-binding|<\/style/i.test(text)){
  warn.add('CSS 外部资源或不支持的声明已移除');
  return '';
 }
 return text.slice(0,100000);
}
function sanitize(doc,warn){
 for(const el of [...doc.body.querySelectorAll('*')]){
  const tag=el.localName;
  if(!tags.has(tag)){
   if(tag==='style')continue;
   warn.add('不支持的标签 '+tag+' 已移除');
   if(['script','iframe','object','embed','svg','math','link','meta','base','template'].includes(tag))el.remove();
   else el.replaceWith(...el.childNodes);
   continue;
  }
  for(const a of [...el.attributes]){
   if(!attrs.has(a.name)){el.removeAttribute(a.name);warn.add('事件或未知属性已移除');continue;}
   if(a.name==='class'&&/\bed2-/.test(a.value)){el.removeAttribute('class');warn.add('编辑器保留类名已移除');}
   if(a.name==='id'&&/^(ed2-|editor-host$|sidebar$|view$|main$|auth-view$)/.test(a.value)){el.removeAttribute('id');warn.add('编辑器保留ID已移除');}
   if(a.name==='style')el.setAttribute('style',cleanCSS(a.value,warn));
   if(a.name==='href'||a.name==='src'){
    const safe=C.safeURL(a.value,a.name==='src');if(!safe&&a.value){el.removeAttribute(a.name);warn.add('不安全地址已移除');}
   }
  }
  if(tag==='button')el.setAttribute('type','button');
  if(tag==='input'&&['file','password','submit','image'].includes(el.getAttribute('type'))){el.setAttribute('type','text');warn.add('特殊输入类型已转为普通输入');}
 }
 for(const style of [...doc.querySelectorAll('style')])style.textContent=cleanCSS(style.textContent,warn);
}
const color=value=>{
 const m=value.match(/^rgba?\(([\d.]+),\s*([\d.]+),\s*([\d.]+)(?:,\s*([\d.]+))?\)$/);
 if(!m)return /^#[0-9a-f]{3,8}$/i.test(value)?value:'transparent';
 return '#'+m.slice(1,4).map(v=>Math.round(Number(v)).toString(16).padStart(2,'0')).join('')+(m[4]!==undefined?Math.round(Number(m[4])*255).toString(16).padStart(2,'0'):'');
};
function styleOf(s,canonical=false){
 return {background:color(s.backgroundColor),foreground:color(s.color),radius:parseFloat(s.borderTopLeftRadius)||0,
 borderWidth:parseFloat(s.borderTopWidth)||0,borderColor:color(s.borderTopColor),borderStyle:['solid','dashed','dotted'].includes(s.borderTopStyle)?s.borderTopStyle:'solid',
 fontSize:parseFloat(s.fontSize)||16,fontWeight:['400','500','600','700'].includes(s.fontWeight)?s.fontWeight:'400',
 fontFamily:/mono/i.test(s.fontFamily)?'mono':/serif/i.test(s.fontFamily)&&!/sans-serif/i.test(s.fontFamily)?'serif':'sans',
 lineHeight:(parseFloat(s.lineHeight)||parseFloat(s.fontSize)*1.5)/(parseFloat(s.fontSize)||16),letterSpacing:parseFloat(s.letterSpacing)||0,
 textAlign:['left','center','right'].includes(s.textAlign)?s.textAlign:'left',padding:canonical?(parseFloat(s.paddingTop)||0):0,opacity:Number(s.opacity),shadowBlur:0};
}
async function parseSource(source,format='html'){
 if(typeof source!=='string'||new TextEncoder().encode(source).length>20*1024*1024||typeof source==='string'&&new TextEncoder().encode(source.replace(/data:image\/(?:png|jpeg|webp);base64,[A-Za-z0-9+/=]+/g,'[图片]')).length>250000)throw Error('源码不得超过250 KB（内嵌图片总计可到20 MB）');
 if(!source.trim())throw Error('请填写源码');
 if(!['html','react','vue'].includes(format))throw Error('不支持的源码格式');
 const converted=root.Editor2DSourceParsers.convert(source,format),warn=new Set(converted.warnings);
 const doc=new DOMParser().parseFromString(converted.html,'text/html');
 if(doc.querySelectorAll('*').length>600)throw Error('源码节点过多，最多600个DOM元素');
 if(doc.head.querySelector('script,link,base'))warn.add('页面脚本、外部样式和base未加载');
 sanitize(doc,warn);
 const styles=[...doc.querySelectorAll('style')].map(s=>s.textContent).join('\n')+cleanCSS(converted.css,warn);
 doc.body.querySelectorAll('style').forEach(e=>e.remove());
 const canonical=doc.body.querySelector('[data-cp-scene]');
 const width=Math.max(320,Math.min(4000,Number(canonical?.dataset.cpWidth)||1000));
 const frame=document.createElement('iframe');
 frame.setAttribute('sandbox','allow-same-origin');frame.setAttribute('aria-hidden','true');
 frame.style.cssText='position:fixed;left:-20000px;top:0;width:'+width+'px;height:800px;visibility:hidden;border:0;pointer-events:none';
 const policy="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src 'none'; base-uri 'none'; form-action 'none'";
 const html='<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="'+policy+'"><style>html,body{margin:0;padding:0}*,*::before,*::after{box-sizing:border-box}body{font:16px/1.5 sans-serif}'+styles+' *{animation:none!important;transition:none!important}'+'</style></head><body>'+doc.body.innerHTML+'</body></html>';
 try{
  await new Promise((resolve,reject)=>{const t=setTimeout(()=>reject(Error('布局测量超时')),5000);frame.onload=()=>{clearTimeout(t);resolve();};frame.srcdoc=html;document.body.append(frame);});
  const d=frame.contentDocument,body=d.body,nodes=[],map=new Map(),ids=new Set();let index=0;
  const sceneRoot=d.querySelector('[data-cp-scene]'),base=sceneRoot||body;
  const baseRect=base.getBoundingClientRect(),reserved=new Set([...base.querySelectorAll('[data-cp-id]')].map(el=>el.dataset.cpId));
  const make=(el,parentId,canon=false)=>{
   if(nodes.length>=200)throw Error('可编辑组件最多200个');
   const r=el.getBoundingClientRect(),s=frame.contentWindow.getComputedStyle(el);
   if(s.display==='none'||r.width<1||r.height<1)return null;
   let id=el.dataset.cpId;
   if(!/^[a-z][a-z0-9-]{0,60}$/i.test(id||'')||ids.has(id))id='new-import-'+(++index);
   while(ids.has(id)||(!el.dataset.cpId&&reserved.has(id)))id='new-import-'+(++index);ids.add(id);
   const parent=map.get(parentId),worldX=r.left-baseRect.left,worldY=r.top-baseRect.top;
   const content=canon?el.querySelector(':scope > [data-cp-content]'):null;
   let markup;
   if(canon){if(!content)throw Error('HTML组件缺少内容区域');markup=content.innerHTML;}
   else{
    const copy=el.cloneNode(false);copy.removeAttribute('style');copy.removeAttribute('id');copy.removeAttribute('class');
    if(atomic.has(el.localName))copy.innerHTML=el.innerHTML;
    else for(const child of el.childNodes)if(child.nodeType===3)copy.append(d.createTextNode(child.textContent));
    markup=copy.outerHTML;
   }
   const n={id,parentId,type:canon?el.dataset.cpType:'html',imported:true,name:el.dataset.cpName||el.getAttribute('aria-label')||el.localName,
    text:(content||el).textContent.slice(0,1200),markup,x:Math.round(worldX-(parent?.worldX||0)),y:Math.round(worldY-(parent?.worldY||0)),
    w:Math.max(24,Math.round(r.width)),h:Math.max(24,Math.round(r.height)),style:styleOf(s,canon)};
   const shadow=s.boxShadow.match(/(rgba?\([^)]+\)|#[0-9a-f]+)\s+(-?[\d.]+)px\s+(-?[\d.]+)px\s+([\d.]+)px(?:\s+(-?[\d.]+)px)?/i);
   if(shadow)Object.assign(n.style,{shadowColor:color(shadow[1]),shadowX:Number(shadow[2]),shadowY:Number(shadow[3]),shadowBlur:Number(shadow[4]),shadowSpread:Number(shadow[5])||0});
   if(canon&&['none','lift','dim'].includes(el.dataset.hover))n.style.hover=el.dataset.hover;
   if(n.w>4000||n.h>4000||worldX+n.w>4000||worldY+n.h>4000)throw Error('组件超出4000像素导入范围');
   // Imported nodes are generic containers when they own independently selectable children.
   if(!canon&&!atomic.has(el.localName)&&el.children.length)n.type='container';
   if(!['container','html'].includes(n.type)&&!C.find(n.type))n.type='html';
   if(canon&&el.dataset.cpGroup==='true')n.isGroup=true;
   if(canon&&['radio','checkbox','switch'].includes(n.type)&&el.dataset.cpChoice){try{const c=JSON.parse(el.dataset.cpChoice);n.group=String(c.group||'');n.optionValue=String(c.optionValue||'');n.checked=c.checked===true;}catch{}}
   if(canon&&n.type==='button'&&el.dataset.cpAction){try{n.action=JSON.parse(el.dataset.cpAction);}catch{}}
   if(canon){const props={trigger:el.dataset.trigger,motion:el.dataset.motion,duration:el.dataset.duration,positionMode:el.dataset.position==='sticky'?'sticky':'free',stickyOffset:el.dataset.stickyOffset,autoplay:el.dataset.autoplay,interval:el.dataset.interval};for(const [key,value] of Object.entries(props))if(value!==undefined)C.update(n,key,value);}
   const image=canon?content?.querySelector(':scope > img'):el.localName==='img'?el:null;
   if(image){n.type='image';n.imported=false;n.src=image.getAttribute('src')||'';n.text=image.getAttribute('alt')||'';n.style.objectFit=frame.contentWindow.getComputedStyle(image).objectFit;delete n.markup;}
   nodes.push(n);map.set(id,{worldX,worldY});return n;
  };
  const generic=(el,parentId)=>{if(el.localName==='style')return;const n=make(el,parentId);if(!n)return;if(!atomic.has(el.localName))for(const child of el.children)generic(child,n.id);};
  if(sceneRoot){
   const walk=(parent,parentId)=>{for(const el of parent.children){
    if(el.hasAttribute('data-cp-content'))continue;
    if(!el.hasAttribute('data-cp-id')){generic(el,parentId);continue;}
    const n=make(el,parentId,true);if(n)walk(el,n.id);
   }};
   walk(sceneRoot,null);
  }else for(const el of body.children)generic(el,null);
  if(!nodes.length)throw Error('没有找到可见HTML组件');
  const maxX=Math.max(...[...map.values()].map(p=>p.worldX)),maxY=Math.max(...[...map.values()].map(p=>p.worldY));
  const height=Math.max(680,Number(sceneRoot?.dataset.cpHeight)||0,Math.ceil(base.scrollHeight));
  if(height>4000||maxX>4000||maxY>4000)throw Error('页面超出4000像素导入范围');
  if(styles&&(!sceneRoot||styles.trim()!==C.rules('.cp-code-scene').trim()))warn.add('已将可见静态样式转换为编辑属性；复杂选择器、响应式和伪元素不保证完整还原');
  if(nodes.some(n=>n.src||n.markup?.includes('src=')))warn.add('布局测量不加载远程图片；图片需在目标环境可访问');
  return {scene:{version:1,width:Math.max(width,...nodes.map(n=>{const p=map.get(n.id);return Math.ceil(p.worldX+n.w);})),height,nodes},warnings:[...warn],format};
 }finally{frame.remove();}
}
function serialize(scene){
 let text='<style>'+C.rules('.cp-code-scene')+'</style>\n<div class="cp-code-scene" data-cp-scene data-cp-width="'+scene.width+'" data-cp-height="'+scene.height+'" style="position:relative;width:'+scene.width+'px;height:'+scene.height+'px;background:#fff">\n';
 const ranges={};
 function walk(parent,depth){
  for(const n of scene.nodes.filter(n=>n.parentId===parent)){
   const start=text.length,indent='  '.repeat(depth);
   const styles=Object.entries(C.style(n,scene.nodes.find(p=>p.id===n.parentId))).map(([k,v])=>k.replace(/[A-Z]/g,c=>'-'+c.toLowerCase())+':'+v).join(';');
   text+=indent+'<div data-cp-id="'+C.esc(n.id)+'" data-cp-type="'+C.esc(n.type)+'" data-cp-name="'+C.esc(n.name)+'" data-hover="'+C.values(n).hover+'" style="'+C.esc(styles)+';--cp-duration:'+C.values(n).duration+'s"'+(root.Editor2DExtras?.attributes(n)||'')+'>\n';
   text+=indent+'  <div class="cp-body" data-cp-content>'+C.content(n)+'</div>\n';
   walk(n.id,depth+1);text+=indent+'</div>\n';ranges[n.id]={start,end:text.length};
  }
 }
 walk(null,1);text+='</div>';return {text,ranges};
}
root.Editor2DImport={parseSource,serialize};
})(window);


