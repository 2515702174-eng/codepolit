/* 2D prototype: parent-local coordinates and world-space collision checks. */
(function(root){'use strict';
const clone=v=>JSON.parse(JSON.stringify(v));
const initial=()=>({version:1,width:1000,height:680,nodes:[
{id:'panel-a',parentId:null,type:'container',name:'商品卡片',x:70,y:80,w:380,h:440,text:'商品展示',color:'#f1f5f9'},
{id:'title',parentId:'panel-a',type:'text',name:'商品标题',x:28,y:76,w:270,h:50,text:'为你的灵感留一盏灯',color:'#17212e'},
{id:'description',parentId:'panel-a',type:'text',name:'商品说明',x:28,y:150,w:280,h:62,text:'柔和光线，让专注自然发生。',color:'#64748b'},
{id:'button',parentId:'panel-a',type:'button',name:'查看详情',x:28,y:280,w:160,h:48,text:'查看详情',color:'#0f766e'},
{id:'panel-b',parentId:null,type:'container',name:'收藏区域',x:550,y:80,w:360,h:440,text:'收藏区域',color:'#edf4f2'},
{id:'hint',parentId:'panel-b',type:'text',name:'收藏说明',x:28,y:76,w:280,h:60,text:'把按钮或整张卡片拖到这里',color:'#64748b'}]});
const get=(s,id)=>s.nodes.find(n=>n.id===id);
function ancestors(s,id){const a=[];let n=get(s,id);while(n&&n.parentId){a.push(n.parentId);n=get(s,n.parentId);}return a;}
function rect(s,id){const n=get(s,id);let x=n.x,y=n.y;ancestors(s,id).forEach(id=>{const p=get(s,id);x+=p.x;y+=p.y;});return {x,y,w:n.w,h:n.h};}
const contains=(a,b)=>b.x>=a.x&&b.y>=a.y&&b.x+b.w<=a.x+a.w&&b.y+b.h<=a.y+a.h;
const intersects=(a,b)=>a.x<b.x+b.w&&a.x+a.w>b.x&&a.y<b.y+b.h&&a.y+a.h>b.y;
function feedback(s,id,originalParent){
 const box=rect(s,id),own=ancestors(s,id),original=originalParent?rect(s,originalParent):null;
 const crossing=!!(original&&intersects(box,original)&&!contains(original,box));
 const targets=s.nodes.filter(n=>n.type==='container'&&n.id!==id&&!ancestors(s,n.id).includes(id)&&contains(rect(s,n.id),box));
 targets.sort((a,b)=>ancestors(s,b.id).length-ancestors(s,a.id).length||a.w*a.h-b.w*b.h||a.id.localeCompare(b.id));
 const parentId=targets[0]?.id||null,parents=parentId?[parentId,...ancestors(s,parentId)]:[];
 const overlaps=s.nodes.filter(n=>n.id!==id&&!own.includes(n.id)&&!ancestors(s,n.id).includes(id)&&!parents.includes(n.id)&&intersects(box,rect(s,n.id))).map(n=>n.id);
 return {crossing,overlaps,parentId,warning:crossing||overlaps.length>0};
}
function reparent(s,id,parentId){
 if(parentId===id||(parentId&&(get(s,parentId)?.type!=='container'||ancestors(s,parentId).includes(id))))throw Error('不能把容器放进自身或子组件');
 const n=get(s,id),world=rect(s,id),p=parentId?rect(s,parentId):{x:0,y:0};
 n.parentId=parentId;n.x=world.x-p.x;n.y=world.y-p.y;
}
function group(s,ids,id){
 const roots=[...new Set(ids)].filter(i=>get(s,i)&&!ancestors(s,i).some(p=>ids.includes(p)));
 if(roots.length<2)throw Error('请按 Shift 选择至少两个组件');
 const boxes=roots.map(i=>rect(s,i)),x=Math.min(...boxes.map(b=>b.x)),y=Math.min(...boxes.map(b=>b.y));
 const n={id,type:'container',isGroup:true,parentId:null,name:'自定义组合',text:'',x,y,w:Math.max(...boxes.map(b=>b.x+b.w))-x,h:Math.max(...boxes.map(b=>b.y+b.h))-y,style:{background:'transparent',borderWidth:0}};
 s.nodes.push(n);roots.forEach(i=>reparent(s,i,id));return n;
}
function ungroup(s,id){const n=get(s,id);if(!n?.isGroup)throw Error('请选择组合');s.nodes.filter(c=>c.parentId===id).forEach(c=>reparent(s,c.id,n.parentId));s.nodes=s.nodes.filter(c=>c.id!==id);}
function scaleChildren(s,id,sx,sy){s.nodes.filter(n=>ancestors(s,n.id).includes(id)).forEach(n=>{n.x*=sx;n.y*=sy;n.w*=sx;n.h*=sy;});}
root.Editor2DModel={clone,initial,get,ancestors,rect,contains,intersects,feedback,reparent,group,ungroup,scaleChildren};
})(typeof window!=='undefined'?window:globalThis);

