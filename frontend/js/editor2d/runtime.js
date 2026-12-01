/* Trusted native interactions. Exported as self-contained code; never evaluates imported source. */
(function(global){'use strict';
global.CodepolitNativeRuntime=function(root){
 if(!root)return;
 for(const owner of root.querySelectorAll('[data-cp-action]')){
  const button=owner.querySelector('button');if(!button)continue;
  button.addEventListener('click',async e=>{
   e.preventDefault();let action;try{action=JSON.parse(owner.dataset.cpAction);}catch{return;}
   if(!['navigate','request'].includes(action.kind)||typeof action.url!=='string'||!action.url.trim())return;
   const url=action.url.trim();if(!/^(https?:\/\/|\/(?!\/)|\.\.?\/|#)/i.test(url))return;
   if(action.kind==='navigate'){location.assign(url);return;}
   const method=['GET','POST','PUT','PATCH','DELETE'].includes(action.method)?action.method:'GET';
   const status=document.createElement('span');status.setAttribute('role','status');status.className='cp-request-status';
   owner.querySelector('.cp-request-status')?.remove();owner.append(status);button.disabled=true;status.textContent='请求中…';
   try{
    const options={method,credentials:'same-origin',signal:AbortSignal.timeout(15000)};
    if(method!=='GET'&&action.body){JSON.parse(action.body);options.headers={'Content-Type':'application/json'};options.body=action.body;}
    const response=await fetch(url,options);if(!response.ok)throw Error('HTTP '+response.status);
    status.textContent='请求成功';owner.dispatchEvent(new CustomEvent('codepolit:response',{bubbles:true,detail:{response}}));
   }catch(error){status.textContent='请求失败：'+error.message;}finally{button.disabled=false;}
  });
 }
 for(const el of root.querySelectorAll('[data-trigger=click]'))el.addEventListener('click',()=>{el.removeAttribute('data-playing');void el.offsetWidth;el.setAttribute('data-playing','');});
 const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
 for(const tabs of root.querySelectorAll('.cp-tabs')){
  const buttons=[...tabs.querySelectorAll('[role=tab]')],panels=[...tabs.querySelectorAll('[role=tabpanel]')];
  const choose=i=>{buttons.forEach((b,j)=>{b.setAttribute('aria-selected',String(j===i));b.tabIndex=j===i?0:-1;});panels.forEach((p,j)=>p.hidden=j!==i);};
  buttons.forEach((b,i)=>{b.addEventListener('click',()=>choose(i));b.addEventListener('keydown',e=>{
   if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;e.preventDefault();
   const next=e.key==='Home'?0:e.key==='End'?buttons.length-1:(i+(e.key==='ArrowRight'?1:-1)+buttons.length)%buttons.length;choose(next);buttons[next].focus();
  });});
 }
 for(const carousel of root.querySelectorAll('.cp-carousel')){
  const track=carousel.querySelector('.cp-carousel-track');if(!track||!track.children.length)continue;const slides=[...track.children],dots=[...carousel.querySelectorAll('[data-slide]')];
  let index=0,paused=false,hovered=false;
  const go=i=>{index=(i+slides.length)%slides.length;track.scrollTo({left:slides[index].offsetLeft,behavior:reduced?'instant':'smooth'});update();};
  const update=()=>dots.forEach((b,i)=>b.setAttribute('aria-current',String(i===index)));
  carousel.querySelector('[data-prev]')?.addEventListener('click',()=>go(index-1));
  carousel.querySelector('[data-next]')?.addEventListener('click',()=>go(index+1));
  dots.forEach((b,i)=>b.addEventListener('click',()=>go(i)));
  carousel.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();go(index+(e.key==='ArrowRight'?1:-1));}});
  let drag=null;
  track.addEventListener('pointerdown',e=>{if(e.pointerType==='touch'||e.button!==0)return;drag={id:e.pointerId,x:e.clientX,left:track.scrollLeft};track.setPointerCapture(e.pointerId);e.preventDefault();});
  track.addEventListener('pointermove',e=>{if(drag?.id===e.pointerId)track.scrollLeft=drag.left+drag.x-e.clientX;});
  const end=e=>{if(drag?.id!==e.pointerId)return;drag=null;if(track.hasPointerCapture(e.pointerId))track.releasePointerCapture(e.pointerId);go(Math.round(track.scrollLeft/Math.max(1,track.clientWidth)));};
  track.addEventListener('pointerup',end);track.addEventListener('pointercancel',end);
  track.addEventListener('scroll',()=>{index=Math.max(0,Math.min(slides.length-1,Math.round(track.scrollLeft/Math.max(1,track.clientWidth))));update();},{passive:true});
  carousel.addEventListener('mouseenter',()=>hovered=true);carousel.addEventListener('mouseleave',()=>hovered=false);
  const owner=carousel.closest('[data-autoplay]'),enabled=owner?.dataset.autoplay==='on'&&!reduced;
  const pause=carousel.querySelector('[data-pause]');if(!pause)continue;pause.hidden=!enabled;
  pause.addEventListener('click',()=>{paused=!paused;pause.textContent=paused?'播放':'暂停';pause.setAttribute('aria-pressed',String(paused));});
  if(enabled){const timer=setInterval(()=>{if(!root.isConnected){clearInterval(timer);return;}if(!paused&&!hovered&&!carousel.contains(document.activeElement)&&!document.hidden)go(index+1);},Math.max(1,Math.min(20,Number(owner.dataset.interval)||4))*1000);}
 }
 const sticky=[...root.querySelectorAll('[data-position=sticky]')];
 const pin=()=>sticky.forEach(el=>{
  const start=Number(el.dataset.originY)||0,offset=Number(el.dataset.stickyOffset)||0,max=el.parentElement.clientHeight-el.offsetHeight;
  el.style.top=Math.max(start,Math.min(max,root.scrollTop+offset))+'px';el.style.zIndex='30';
 });
 if(sticky.length){root.addEventListener('scroll',pin,{passive:true});pin();}
 root.dataset.nativeReady='true';
};
})(window);

