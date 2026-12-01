/* Native component definitions shared by editor and HTML export. No third-party runtime. */
(function(root){'use strict';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const options=(...v)=>v.map(x=>[x,x]);
const fields=[
{key:'background',label:'背景颜色',kind:'text',value:'transparent',color:true},
{key:'foreground',label:'文字颜色',kind:'text',value:'#17212e',color:true},
{key:'radius',label:'圆角 / px',min:0,max:500,value:4},
{key:'borderWidth',label:'边框宽 / px',min:0,max:20,value:0},
{key:'borderColor',label:'边框颜色',kind:'text',value:'#94a3b8',color:true},
{key:'borderStyle',label:'边框样式',kind:'select',choices:options('solid','dashed','dotted'),value:'solid'},
{key:'fontFamily',label:'字体',kind:'select',choices:[['sans','系统黑体'],['serif','宋体/衬线'],['mono','等宽字体']],value:'sans'},
{key:'fontSize',label:'字号 / px',min:8,max:120,value:16},
{key:'fontWeight',label:'字重',kind:'select',choices:options('400','500','600','700'),value:'400'},
{key:'lineHeight',label:'行高 / 倍',min:.8,max:3,value:1.5,step:.1},
{key:'letterSpacing',label:'字距 / px',min:-5,max:20,value:0,step:.1},
{key:'textAlign',label:'文字对齐',kind:'select',choices:[['left','左对齐'],['center','居中'],['right','右对齐']],value:'left'},
{key:'padding',label:'内边距 / px',min:0,max:100,value:0},
{key:'opacity',label:'不透明度',min:0,max:1,value:1,step:.05},
{key:'shadowX',label:'阴影 X / px',min:-100,max:100,value:0},
{key:'shadowY',label:'阴影 Y / px',min:-100,max:100,value:0},
{key:'shadowBlur',label:'阴影模糊 / px',min:0,max:100,value:0},
{key:'shadowSpread',label:'阴影扩展 / px',min:-30,max:50,value:0},
{key:'shadowColor',label:'阴影颜色',kind:'text',value:'#00000033',color:true},
{key:'hover',label:'悬停效果',kind:'select',choices:[['none','无'],['lift','上浮'],['dim','变暗']],value:'none'}
];
const definitions=[
['button','基础','按钮',160,48,'立即开始'],['text','基础','文字',260,60,'写下你的内容'],
['heading','基础','标题',320,64,'让创意成为页面'],['link','基础','超链接',180,40,'了解更多'],
['image','媒体','图片',260,160,'图片说明'],['container','布局','容器',300,220,'内容区域'],
['card','布局','卡片',280,180,'功能卡片'],['divider','布局','分隔线',280,24,''],
['badge','反馈','徽标',90,32,'新功能'],['progress','反馈','进度条',260,32,'加载进度'],
['spinner','反馈','加载指示',48,48,'正在加载'],['details','交互','折叠面板',300,160,'常见问题'],
['input','表单','输入框',260,48,'邮箱地址'],['textarea','表单','多行输入',280,110,'填写说明'],
['select','表单','下拉选择',260,48,'请选择'],['checkbox','表单','复选框',220,40,'同意使用条款'],
['radio','表单','单选框',220,40,'标准方案'],['switch','表单','开关',180,40,'接收通知'],
['range','表单','滑块',260,40,'音量'],['list','数据','列表',260,120,'设计\n开发\n交付'],
['table','数据','表格',320,140,'项目,状态\n首页,已完成\n详情页,进行中']
].map(([type,category,name,w,h,text])=>({type,category,name,w,h,text}));
const find=t=>definitions.find(d=>d.type===t);
const safeColor=v=>/^#(?:[0-9a-f]{3}|[0-9a-f]{4}|[0-9a-f]{6}|[0-9a-f]{8})$/i.test(v)||v==='transparent';
function defaults(n){
 const values=Object.fromEntries(fields.map(f=>[f.key,f.value]));
 values.background=n.type==='text'||n.type==='heading'||n.type==='link'?'transparent':n.color||'transparent';
 values.foreground=n.type==='button'?'#ffffff':n.type==='text'?n.color||'#17212e':'#17212e';
 if(n.type==='button'||n.type==='badge'){values.textAlign='center';values.radius=n.type==='badge'?16:8;}
 if(n.type==='navbar'){values.background='#ffffff';values.fontWeight='500';}
 if(n.type==='heading'){values.fontSize=28;values.fontWeight='700';}
 if(['input','textarea','select','card','details'].includes(n.type)){values.padding=12;values.borderWidth=1;values.background='#ffffff';}
 return values;
}
function values(n){
 const v=defaults(n),input=n.style||{};
 fields.forEach(f=>{const x=input[f.key];if(x===undefined)return;
 if(f.color){if(safeColor(String(x)))v[f.key]=String(x);}
 else if(f.kind==='select'){if(f.choices.some(([key])=>key===String(x)))v[f.key]=String(x);}
 else if(Number.isFinite(Number(x)))v[f.key]=Math.max(f.min,Math.min(f.max,Number(x)));
 });return v;
}
function update(n,key,value){
 const f=fields.find(f=>f.key===key);if(!f)return false;
 if(f.color&&!safeColor(value))return false;
 if(f.kind==='select'&&!f.choices.some(([k])=>k===String(value)))return false;
 if(!f.kind&&(!String(value).trim()||!Number.isFinite(Number(value))||Number(value)<f.min||Number(value)>f.max))return false;
 n.style={...(n.style||{}),[key]:f.kind?value:Number(value)};return true;
}
function style(n,parent){
 const v=values(n),inset=parent?values(parent).borderWidth:0;
 return {boxSizing:'border-box',position:'absolute',left:(n.x-inset)+'px',top:(n.y-inset)+'px',width:n.w+'px',height:n.h+'px',
 background:n.type.startsWith('shape-')?'transparent':v.background,color:v.foreground,borderRadius:v.radius+'px',borderWidth:v.borderWidth+'px',borderStyle:v.borderStyle,borderColor:v.borderColor,
 fontFamily:{sans:'"Segoe UI","Microsoft YaHei",sans-serif',serif:'"Noto Serif CJK SC","SimSun",serif',mono:'Consolas,monospace'}[v.fontFamily],
 fontSize:v.fontSize+'px',fontWeight:v.fontWeight,lineHeight:String(v.lineHeight),letterSpacing:v.letterSpacing+'px',textAlign:v.textAlign,
 padding:v.padding+'px',opacity:String(v.opacity),boxShadow:[v.shadowX+'px',v.shadowY+'px',v.shadowBlur+'px',v.shadowSpread+'px',v.shadowColor].join(' ')};
}
function safeURL(v,image=false){
 const s=String(v||'').trim();
 if(!s)return '';
 if(image&&/^data:image\/(png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+$/.test(s))return s;
 if(/[\u0000-\u0020<>"'\\]/.test(s))return '';
 if(/^(https?:\/\/|\.?\.?\/|#)/i.test(s)&&!s.startsWith('//'))return s;
 if(!image&&/^(mailto:|tel:)/i.test(s))return s;
 return '';
}
function content(n){
 if(n.imported&&typeof n.markup==='string')return n.markup;
 const t=esc(n.text),url=esc(safeURL(n.href)),src=esc(safeURL(n.src,true)),num=Math.max(0,Math.min(100,Number.isFinite(Number(n.value))?Number(n.value):50));
 const extra=root.Editor2DExtras?.content(n);if(extra!==undefined)return extra;
 switch(n.type){
 case 'button':return '<button type="button">'+t+'</button>';
 case 'heading':return '<h2>'+t+'</h2>';
 case 'link':return '<a href="'+(url||'#')+'">'+t+'</a>';
 case 'image':return src?'<img src="'+src+'" alt="'+t+'" style="object-fit:'+values(n).objectFit+'">':'<div class="cp-image-empty" role="img" aria-label="'+t+'">图片 · '+t+'</div>';
 case 'container':return '<span class="cp-container-label">'+t+'</span>';
 case 'card':return '<article><h3>'+t+'</h3><p>'+esc(n.detail||'在这里介绍你的产品或服务。')+'</p></article>';
 case 'divider':return '<hr>';
 case 'badge':return '<span>'+t+'</span>';
 case 'progress':return '<progress max="100" value="'+num+'" aria-label="'+t+'">'+num+'%</progress>';
 case 'spinner':return '<span class="cp-spinner" role="status" aria-label="'+t+'"></span>';
 case 'details':return '<details><summary>'+t+'</summary><p>'+esc(n.detail||'这里填写折叠内容。')+'</p></details>';
 case 'input':return '<input type="text" aria-label="'+t+'" placeholder="'+t+'">';
 case 'textarea':return '<textarea aria-label="'+t+'" placeholder="'+t+'"></textarea>';
 case 'select':return '<select aria-label="'+t+'"><option value="">'+t+'</option><option>选项一</option><option>选项二</option></select>';
 case 'checkbox':case 'radio':case 'switch':return '<label><input type="'+(n.type==='radio'?'radio':'checkbox')+'"'+(n.type==='switch'?' role="switch"':'')+' name="'+esc(n.group||(n.type==='radio'?'options':n.id))+'" value="'+esc(n.optionValue||n.text)+'"'+(n.checked?' checked':'')+'>'+t+'</label>';
 case 'range':return '<input type="range" min="0" max="100" value="'+num+'" aria-label="'+t+'">';
 case 'list':return '<ul>'+String(n.text).split('\n').slice(0,12).map(x=>'<li>'+esc(x)+'</li>').join('')+'</ul>';
 case 'table':{const rows=String(n.text).split('\n').slice(0,10).map(x=>x.split(',').slice(0,6));return '<table><thead><tr>'+rows[0].map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.slice(1).map(row=>'<tr>'+row.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table>';}
 default:return '<span>'+t+'</span>';
 }
}
function rules(scope){
 const p=scope+' .cp-body',spin=scope.replace(/[^a-z0-9]/gi,'')+'-spin';
 return p+'{width:100%;height:100%;box-sizing:border-box;border-radius:inherit;font:inherit;color:inherit;text-align:inherit}'+
 p+' *{box-sizing:border-box;font:inherit;color:inherit}'+
 p+' :is(button,input,select,textarea){max-width:100%;accent-color:currentColor}'+
 p+' > :is(button,a,input,textarea,select,progress,details,article){width:100%;height:100%;font:inherit;color:inherit}'+
 p+' > button{border:0;background:transparent;border-radius:inherit;cursor:pointer}'+
 p+' > a{display:flex;align-items:center;justify-content:inherit}'+
 p+' > :is(input,textarea,select){background:transparent;border:0;padding:0}'+
 p+' > :is(h2,article h3){margin:0}'+p+' p{margin:8px 0;font-size:.85em}'+
 p+' img{width:100%;height:100%;object-fit:cover;border-radius:inherit}'+
 p+' label{display:flex;align-items:center;gap:8px;height:100%}'+p+' label input{width:auto}'+
 p+' .cp-image-empty{display:grid;place-items:center;height:100%;background:#e2e8f0;color:#475569}'+
 p+' .cp-container-label{font-size:13px;opacity:.6}'+p+' hr{border:0;border-top:1px solid currentColor}'+
 p+' table{width:100%;border-collapse:collapse}'+p+' :is(th,td){border-bottom:1px solid #cbd5e1;padding:4px 8px;text-align:left}'+
 p+' :is(ul){margin:0;padding-left:24px}'+p+' .cp-spinner{display:block;width:80%;height:80%;border:3px solid #cbd5e1;border-top-color:currentColor;border-radius:50%;animation:'+spin+' 1s linear infinite}'+
 '@keyframes '+spin+'{to{transform:rotate(360deg)}}'+
 scope+' [data-hover=lift]{transition:translate .15s}'+scope+' [data-hover=lift]:hover{translate:0 -3px}'+scope+' [data-hover=dim]:hover{filter:brightness(.85)}'+
 '@media(prefers-reduced-motion:reduce){'+scope+' .cp-spinner{animation:none}'+scope+' [data-hover]{transition:none;translate:none}}'+(root.Editor2DExtras?.rules(scope)||'');
}
function create(type,id){
 const d=find(type);if(!d)throw Error('未知组件');
 return {id,parentId:null,type,name:d.name,text:d.text,x:30,y:30,w:d.w,h:d.h,color:['button','badge'].includes(type)?'#0f766e':type==='container'?'#edf4f2':type==='text'?'#17212e':'transparent'};
}
const kebab=s=>s.replace(/[A-Z]/g,c=>'-'+c.toLowerCase());
function exportHTML(scene,{full=false,prefix='cp-'+Math.random().toString(36).slice(2,10)}={}){
 if(!/^[a-z][a-z0-9-]{0,50}$/i.test(prefix))throw Error('无效导出命名空间');
 const scope='.'+prefix,css=rules(scope);
 function children(parent){
 return scene.nodes.filter(n=>n.parentId===parent).map(n=>{
 const visual=style(n,scene.nodes.find(p=>p.id===n.parentId));visual['--cp-duration']=values(n).duration+'s';
 const styles=Object.entries(visual).map(([k,v])=>kebab(k)+':'+v).join(';');
 return '<div class="cp-item" data-cp-id="'+esc(n.id)+'" data-cp-type="'+esc(n.type)+'" data-cp-name="'+esc(n.name)+'" data-hover="'+values(n).hover+'" style="'+esc(styles)+'"'+(root.Editor2DExtras?.attributes(n)||'')+'><div class="cp-body" data-cp-content>'+content({...n,id:prefix+'-'+n.id})+'</div>'+children(n.id)+'</div>';
 }).join('\n');
 }
 let html='<style>'+css+'</style>\n<div class="'+prefix+'" data-cp-export style="max-width:100%;overflow:auto;max-height:100vh"><div data-cp-scene data-cp-width="'+Number(scene.width)+'" data-cp-height="'+Number(scene.height)+'" style="position:relative;isolation:isolate;width:'+Number(scene.width)+'px;height:'+Number(scene.height)+'px;background:#ffffff">'+children(null)+'</div></div>';
 html+=(root.Editor2DExtras?.runtime(scene)||'');
 return full?'<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Codepolit 页面</title></head><body>'+html+'</body></html>':html;
}
root.Editor2DComponents={definitions,fields,esc,find,values,update,style,content,rules,create,exportHTML,safeURL};
})(typeof window!=='undefined'?window:globalThis);


