/* Framework-free additions inspired by common navigation and carousel patterns. */
(function(root){'use strict';const C=root.Editor2DComponents;
C.definitions.push(...[
 ['navbar','导航','导航栏',620,64,'品牌\n首页\n产品\n联系我们'],
 ['breadcrumb','导航','面包屑',360,40,'首页\n项目\n详情'],
 ['tabs','交互','标签切换',420,200,'概览\n详情\n评价'],
 ['carousel','媒体','滑动轮播',480,250,'第一张\n第二张\n第三张'],
 ['steps','导航','步骤条',460,60,'填写资料\n确认信息\n完成'],
 ['alert','反馈','提示条',360,60,'操作已成功完成']
].map(([type,category,name,w,h,text])=>({type,category,name,w,h,text})));
const shapes={rectangle:['矩形','none'],ellipse:['椭圆 / 圆形','ellipse(50% 50% at 50% 50%)'],triangle:['三角形','polygon(50% 0,100% 100%,0 100%)'],diamond:['菱形','polygon(50% 0,100% 50%,50% 100%,0 50%)'],arrow:['右箭头','polygon(0 25%,65% 25%,65% 0,100% 50%,65% 100%,65% 75%,0 75%)'],hexagon:['六边形','polygon(25% 0,75% 0,100% 50%,75% 100%,25% 100%,0 50%)'],star:['五角星','polygon(50% 0,61% 35%,98% 35%,68% 57%,79% 91%,50% 70%,21% 91%,32% 57%,2% 35%,39% 35%)'],parallelogram:['平行四边形','polygon(25% 0,100% 0,75% 100%,0 100%)']};
for(const [key,[name]] of Object.entries(shapes))C.definitions.push({type:'shape-'+key,category:'形状',name,w:160,h:120,text:''});
C.fields.push(
 {key:'motion',label:'动效',kind:'select',choices:[['none','无'],['breathe','呼吸'],['spin','旋转'],['blink','闪烁'],['fade','淡入'],['slide','滑入'],['bounce','弹跳'],['flip','翻转']],value:'none'},
 {key:'trigger',label:'动画触发',kind:'select',choices:[['always','自动'],['hover','悬停'],['click','点击']],value:'always'},
 {key:'duration',label:'动效时长 / 秒',min:.3,max:20,value:2,step:.1},
 {key:'positionMode',label:'滚动行为',kind:'select',choices:[['free','普通'],['sticky','吸顶（页面顶层）']],value:'free'},
 {key:'stickyOffset',label:'吸顶距离 / px',min:0,max:120,value:0},
 {key:'autoplay',label:'轮播自动播放',kind:'select',choices:[['off','关闭'],['on','开启']],value:'off'},
 {key:'interval',label:'轮播间隔 / 秒',min:1,max:20,value:4,step:.5},
 {key:'objectFit',label:'图片适配',kind:'select',choices:[['cover','裁切铺满'],['contain','完整显示'],['fill','拉伸']],value:'cover'}
);
function content(n){
 const items=String(n.text||'').split('\n').filter(Boolean).slice(0,10),e=C.esc,id=String(n.id).replace(/[^a-z0-9-]/gi,'');
 if(n.type.startsWith('shape-')&&shapes[n.type.slice(6)])return '<div class="cp-shape" style="clip-path:'+shapes[n.type.slice(6)][1]+';background:'+e(C.values(n).background==='transparent'?C.values(n).foreground:C.values(n).background)+';width:100%;height:100%;display:grid;place-items:center"><span style="color:'+e(C.values(n).background==='transparent'?'#ffffff':C.values(n).foreground)+'">'+e(n.text)+'</span></div>';
 switch(n.type){
 case 'navbar':return '<nav class="cp-navbar" aria-label="主导航">'+items.map((s,i)=>i===0?'<strong>'+e(s)+'</strong>':'<a href="#'+encodeURIComponent(s)+'">'+e(s)+'</a>').join('')+'</nav>';
 case 'breadcrumb':return '<nav class="cp-breadcrumb" aria-label="面包屑">'+items.map((s,i)=>i===items.length-1?'<span aria-current="page">'+e(s)+'</span>':'<a href="#'+encodeURIComponent(s)+'">'+e(s)+'</a><span aria-hidden="true">/</span>').join('')+'</nav>';
 case 'steps':return '<ol class="cp-steps">'+items.map((s,i)=>'<li><b>'+String(i+1)+'</b>'+e(s)+'</li>').join('')+'</ol>';
 case 'alert':return '<div class="cp-alert" role="status">'+e(n.text)+'</div>';
 case 'tabs':return '<div class="cp-tabs"><div role="tablist" aria-label="内容标签">'+items.map((s,i)=>'<button type="button" role="tab" id="tab-'+id+'-'+i+'" aria-controls="panel-'+id+'-'+i+'" aria-selected="'+(i===0)+'" tabindex="'+(i===0?0:-1)+'">'+e(s)+'</button>').join('')+'</div>'+items.map((s,i)=>'<section role="tabpanel" id="panel-'+id+'-'+i+'" aria-labelledby="tab-'+id+'-'+i+'"'+(i?' hidden':'')+'>'+e(s)+'的内容</section>').join('')+'</div>';
 case 'carousel':return '<section class="cp-carousel" role="region" aria-roledescription="轮播" aria-label="内容轮播" tabindex="0"><div class="cp-carousel-track">'+(items.length?items:['轮播内容']).map((s,i)=>'<div class="cp-slide" role="group" aria-label="'+(i+1)+' / '+items.length+'">'+e(s)+'</div>').join('')+'</div><div class="cp-carousel-controls"><button type="button" data-prev aria-label="上一张">‹</button><div>'+items.map((_,i)=>'<button type="button" data-slide="'+i+'" aria-label="第'+(i+1)+'张" aria-current="'+(i===0)+'"></button>').join('')+'</div><button type="button" data-next aria-label="下一张">›</button><button type="button" data-pause aria-pressed="false" hidden>暂停</button></div></section>';
 }
}
function attributes(n){
 const v=C.values(n);
 return (n.isGroup?' data-cp-group="true"':'')+' data-trigger="'+v.trigger+'"'+(['radio','checkbox','switch'].includes(n.type)?' data-cp-choice="'+C.esc(JSON.stringify({group:n.group,optionValue:n.optionValue,checked:n.checked}))+'"':'')+(n.type==='button'&&n.action?' data-cp-action="'+C.esc(JSON.stringify(n.action))+'"':'')+' data-motion="'+v.motion+'" data-position="'+(!n.parentId&&v.positionMode==='sticky'?'sticky':'free')+'" data-origin-y="'+n.y+'" data-sticky-offset="'+v.stickyOffset+'" data-autoplay="'+v.autoplay+'" data-interval="'+v.interval+'" data-duration="'+v.duration+'"';
}
function rules(scope){
 const p=scope+' .cp-body ',key=scope.replace(/[^a-z0-9]/gi,'');
 return p+':is(.cp-navbar,.cp-breadcrumb){display:flex;align-items:center;gap:20px;height:100%;padding:12px;overflow:auto;white-space:nowrap}'+p+'.cp-navbar strong{margin-right:auto}'+
 p+'.cp-steps{display:flex;gap:18px;list-style:none;margin:0;padding:8px}'+p+'.cp-steps li{display:flex;align-items:center;gap:8px}'+p+'.cp-steps b{border:1px solid currentColor;border-radius:50%;padding:3px 9px}'+
 p+'.cp-alert{padding:14px;background:#d1fae5;color:#065f46;border-radius:8px}'+
 p+'.cp-tabs [role=tablist]{display:flex;gap:8px;border-bottom:1px solid #cbd5e1}'+p+'.cp-tabs button{border:0;background:transparent;padding:10px;cursor:pointer}'+p+'.cp-tabs [aria-selected=true]{color:#0f766e;border-bottom:2px solid currentColor}'+p+'.cp-tabs [role=tabpanel]{padding:20px}'+
 p+'.cp-carousel{height:100%;display:flex;flex-direction:column;overflow:hidden}'+p+'.cp-carousel-track{position:relative;display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;flex:1;min-height:0;touch-action:pan-x}'+
 p+'.cp-slide{flex:0 0 100%;scroll-snap-align:start;display:grid;place-items:center;background:#dbeafe;font-size:24px}'+p+'.cp-slide:nth-child(2n){background:#ccfbf1}'+
 p+'.cp-carousel-controls{display:flex;gap:10px;justify-content:center;align-items:center;padding:8px}'+p+'.cp-carousel-controls button{border:0;border-radius:4px;cursor:pointer;background:#e2e8f0;padding:3px 10px}'+p+'.cp-carousel-controls [data-slide]{width:8px;height:8px;padding:0;border-radius:50%;margin:0 4px}'+p+'.cp-carousel-controls [aria-current=true]{background:#0f766e}'+
 scope+' [data-motion=breathe]{animation:'+key+'-breathe var(--cp-duration,2s) ease-in-out infinite}'+scope+' [data-motion=spin]{animation:'+key+'-spin var(--cp-duration,2s) linear infinite}'+scope+' [data-motion=blink]{animation:'+key+'-blink var(--cp-duration,2s) ease-in-out infinite}'+scope+' [data-motion=fade]{animation:'+key+'-fade var(--cp-duration,2s) ease both}'+
 '@keyframes '+key+'-breathe{50%{scale:1.035}}@keyframes '+key+'-spin{to{rotate:360deg}}@keyframes '+key+'-blink{50%{opacity:.25}}@keyframes '+key+'-fade{from{opacity:0;translate:0 12px}to{opacity:1;translate:0 0}}'+
 scope+' [data-motion=slide]{animation:'+key+'-slide var(--cp-duration,2s) ease both}'+scope+' [data-motion=bounce]{animation:'+key+'-bounce var(--cp-duration,2s) ease infinite}'+scope+' [data-motion=flip]{animation:'+key+'-flip var(--cp-duration,2s) ease infinite}'+scope+' [data-trigger=hover]:not(:hover),'+scope+' [data-trigger=click]:not([data-playing]){animation:none}'+
 '@keyframes '+key+'-slide{from{translate:-40px 0;opacity:0}to{translate:0 0;opacity:1}}@keyframes '+key+'-bounce{50%{translate:0 -15px}}@keyframes '+key+'-flip{50%{transform:rotateY(180deg)}}'+
 '@media(prefers-reduced-motion:reduce){'+scope+' [data-motion]{animation:none!important}}';
}
const runtime=scene=>scene.nodes.some(n=>['tabs','carousel'].includes(n.type)||(n.type==='button'&&n.action?.kind&&n.action.kind!=='none')||C.values(n).trigger==='click'||C.values(n).positionMode==='sticky')?'<script>('+root.CodepolitNativeRuntime.toString()+')(document.currentScript.previousElementSibling);</script>':'';
root.Editor2DExtras={content,rules,attributes,runtime};
})(window);

