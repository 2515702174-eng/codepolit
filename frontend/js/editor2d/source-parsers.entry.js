import {parse,parseExpression} from '@babel/parser';
import {parse as parseSFC} from '@vue/compiler-sfc';
import {baseParse} from '@vue/compiler-dom';
const escape=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const kebab=s=>s.replace(/[A-Z]/g,c=>'-'+c.toLowerCase());
export function convert(source,format){
 const warnings=new Set(),warn=s=>warnings.add(s);let html='',css='';
 const literal=n=>{
  if(!n)return undefined;
  if(['StringLiteral','NumericLiteral','BooleanLiteral'].includes(n.type))return n.value;
  if(n.type==='NullLiteral')return '';
  if(n.type==='TemplateLiteral'&&!n.expressions.length)return n.quasis.map(q=>q.value.cooked).join('');
  if(n.type==='UnaryExpression'&&n.operator==='-'&&n.argument.type==='NumericLiteral')return -n.argument.value;
  return undefined;
 };
 const attr=(key,val)=>' '+key+'="'+escape(val)+'"';
 const jsx=n=>{
  if(!n)return '';
  if(n.type==='JSXText')return escape(n.value);
  if(n.type==='JSXFragment')return n.children.map(jsx).join('');
  if(n.type==='JSXExpressionContainer'){
   if(n.expression.type==='JSXEmptyExpression')return '';
   const value=literal(n.expression);
   if(value!==undefined)return escape(value);
   warn('动态 JSX 表达式未执行，已保留占位');return escape('[动态内容]');
  }
  if(n.type!=='JSXElement')throw Error('仅支持返回静态 JSX 的组件');
  const raw=n.openingElement.name,original=raw.name||'Component',native=/^[a-z][a-z0-9-]*$/.test(original),tag=native?original:'div';
  if(!native)warn('自定义 React 组件 '+original+' 未展开');
  let attrs='';
  for(const a of n.openingElement.attributes){
   if(a.type==='JSXSpreadAttribute'){warn('JSX 展开属性未展开');continue;}
   let key=a.name.name;if(!key){warn('命名空间属性未导入');continue;}
   if(/^on[A-Z]/.test(key)||key==='ref'||key==='key'){warn('React 事件和引用未执行');continue;}
   key=({className:'class',htmlFor:'for',tabIndex:'tabindex'}[key]||key);
   let value=a.value?.type==='JSXExpressionContainer'?literal(a.value.expression):a.value?.value??true;
   if(key==='style'&&a.value?.expression?.type==='ObjectExpression'){
    const declarations=[];
    for(const p of a.value.expression.properties){
     const name=p.key?.name||p.key?.value,v=literal(p.value);
     if(p.type!=='ObjectProperty'||!name||v===undefined){warn('动态 React 样式未导入');continue;}
     declarations.push(kebab(name)+':'+v+(typeof v==='number'&&!['opacity','zIndex','fontWeight','lineHeight','flex','flexGrow','flexShrink','order'].includes(name)?'px':''));
    }
    value=declarations.join(';');
   }
   if(value===undefined){warn('动态 React 属性 '+key+' 未导入');continue;}
   if(value===false)continue;attrs+=attr(key,value===true?'':value);
  }
  const voidTag=/^(img|input|br|hr|area|base|col|embed|link|meta|param|source|track|wbr)$/.test(tag);
  return '<'+tag+attrs+'>'+(voidTag?'':n.children.map(jsx).join('')+'</'+tag+'>');
 };
 if(format==='react'){
  let node;
  try{node=parseExpression(source,{plugins:['jsx','typescript']});if(!['JSXElement','JSXFragment','ArrowFunctionExpression'].includes(node.type))node=null;}catch{}
  if(!node){
   const ast=parse(source,{sourceType:'module',plugins:['jsx','typescript']}).program,bindings=new Map();let target;
   for(const item of ast.body){
    const d=item.type==='ExportNamedDeclaration'?item.declaration:item;
    if(d?.type==='VariableDeclaration')for(const v of d.declarations)if(v.id.type==='Identifier')bindings.set(v.id.name,v.init);
    if(d?.type==='FunctionDeclaration')bindings.set(d.id.name,d);
    if(item.type==='ExportDefaultDeclaration')target=item.declaration;
    if(item.type==='ImportDeclaration')warn('import 依赖未加载');
   }
   if(target?.type==='Identifier')target=bindings.get(target.name);
   node=target||[...bindings.values()].find(n=>['ArrowFunctionExpression','FunctionDeclaration','FunctionExpression'].includes(n?.type));
   warn('React 脚本、Hook 和事件逻辑不会运行');
  }
  if(['ArrowFunctionExpression','FunctionExpression','FunctionDeclaration'].includes(node?.type)){
   const body=node.body;
   if(body.type==='BlockStatement'){
    const result=body.body.filter(s=>s.type==='ReturnStatement');
    if(result.length!==1)throw Error('组件需包含一个直接 return 的静态 JSX');
    node=result[0].argument;
   }else node=body;
  }
  if(!node)throw Error('没有找到可导入的 JSX 组件');
  html=jsx(node);
 }else if(format==='vue'){
  const result=parseSFC(source,{filename:'Import.vue'});
  if(result.errors.length)throw Error(String(result.errors[0].message||result.errors[0]));
  const d=result.descriptor;if(!d.template)throw Error('Vue SFC 缺少 template');
  if(d.template.lang&&d.template.lang!=='html')throw Error('暂不支持 '+d.template.lang+' 模板');
  if(d.script||d.scriptSetup)warn('Vue script/setup 未执行');
  for(const s of d.styles){if(s.lang&&s.lang!=='css')warn('非 CSS 样式未导入');else css+='\n'+s.content;}
  const ast=baseParse(d.template.content);
  const vue=n=>{
   if(n.type===2)return escape(n.content);
   if(n.type===3)return '';
   if(n.type===5){warn('Vue 插值未执行，已保留占位');return escape('[动态内容]');}
   if(n.type!==1)return '';
   const native=n.tagType===0,tag=native?n.tag:'div';if(!native)warn('自定义 Vue 组件 '+n.tag+' 未展开');
   let attrs='';
   for(const p of n.props){
    if(p.type===6)attrs+=attr(p.name,p.value?.content||'');
    else if(p.type===7&&p.name==='bind'&&p.arg?.isStatic&&p.exp){
     try{const value=literal(parseExpression(p.exp.content));if(value!==undefined)attrs+=attr(p.arg.content,value);else warn('Vue 动态绑定未导入');}catch{warn('Vue 动态绑定未导入');}
    }else warn('Vue 指令 v-'+p.name+' 未执行');
   }
   return '<'+tag+attrs+'>'+n.children.map(vue).join('')+'</'+tag+'>';
  };
  html=ast.children.map(vue).join('');
 }else html=source;
 return {html,css,warnings:[...warnings]};
}

