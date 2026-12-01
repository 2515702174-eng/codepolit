(function () {
  'use strict';
  var cp=window.CodePilot,svc=cp.backendReviewService,e=cp.ui.escapeHtml;
  var outcomes={pass:'材料对照通过',fail:'材料存在冲突',inconclusive:'无法判定',not_tested:'未测',error:'执行错误'};
  var states={queued:'排队中',running:'执行中',completed:'计划执行完成',partial:'覆盖不完整',failed:'执行失败',timeout:'执行超时',cancelled:'已取消'};
  function esc(value){return e(String(value==null?'—':value));}
  function json(value){return esc(JSON.stringify(value,null,2));}
  // Labels describe evidence the user can check; blank booleans never mean false.
  var fieldLabels={method:'请求方法',path:'接口路径模板',protected:'此接口是否需要登录',
    allowedRoles:'允许访问的角色',configuredRoles:'实际配置的角色',ownershipRequired:'是否要求校验数据归属',ownershipEnforced:'实际是否校验数据归属',tenantRequired:'是否要求租户隔离',tenantEnforced:'实际是否执行租户隔离',
    direction:'核对请求还是响应',allowedFields:'允许出现的字段',resource:'资源名称',expectedVisibility:'要求的可见范围',configuredVisibility:'实际可见范围',anonymousWriteAllowed:'是否允许匿名写入',anonymousWriteConfigured:'实际是否开放匿名写入',
    maxAllowedBytes:'允许的请求大小（字节）',configuredMaxBytes:'实际请求大小上限（字节）',allowedOrigins:'允许的来源网址',configuredOrigins:'实际配置的来源网址',signatureRequired:'是否要求验签',signatureVerified:'实际是否验签',replayProtectionRequired:'是否要求防重放',replayProtectionEnabled:'实际是否开启防重放',idempotencyRequired:'是否要求幂等',idempotencyEnabled:'实际是否实现幂等',
    agentId:'Agent 名称',allowedTools:'允许使用的工具',grantedTools:'实际授予的工具',isolationRequired:'是否要求隔离外部内容',externalContentIsolated:'实际是否隔离外部内容',approvalRequired:'是否要求人工确认',approvalEnforced:'实际是否执行人工确认',
    workflow:'业务流程名称',operations:'流程中的接口',entity:'业务对象名称',states:'全部状态',initialState:'初始状态',terminalStates:'终止状态',transitions:'已声明的状态迁移',requiredTransitions:'业务必需的状态迁移',fromState:'起始状态',toState:'目标状态',
    model:'数据模型名称',requiredConstraints:'业务必需的约束',declaredConstraints:'实际声明的约束',migrationRequired:'是否需要迁移',migrationProvided:'是否提供迁移',operation:'业务操作名称',requiredGuarantees:'必需的一致性保障',declaredGuarantees:'实际声明的一致性保障',
    dependency:'依赖服务名称',timeoutBudgetMs:'允许的超时时间（毫秒）',configuredTimeoutMs:'实际超时时间（毫秒）',maxAllowedRetries:'允许的重试次数',configuredRetries:'实际重试次数',writes:'是否包含写操作',idempotent:'是否已实现幂等',retryScope:'实际重试范围',
    job:'任务名称',maxAllowedAttempts:'允许的总尝试次数',configuredAttempts:'实际总尝试次数',cancellationRequired:'是否要求可取消',cancellationSupported:'实际是否支持取消',cleanupRequired:'是否要求清理资源',cleanupConfigured:'实际是否配置资源清理',restartPolicy:'服务重启后的处理',
    unit:'资源计量单位',maxUnits:'允许的资源数量',configuredMaxUnits:'实际资源上限',maxCostMicros:'允许的成本上限（微货币单位）',configuredCostCapMicros:'实际成本上限（微货币单位）',
    service:'服务名称',requiredVariables:'必需的变量名（只填名称）',declaredVariables:'已声明的变量名（只填名称）',supportedPlatforms:'需要支持的平台',configuredPlatforms:'实际配置的平台',
    packageManager:'包管理器',lockfileRequired:'是否要求锁文件',lockfileProvided:'是否提供锁文件',integrityCheckRequired:'是否要求安装完整性校验',integrityCheckConfigured:'实际是否配置完整性校验',
    deployment:'部署名称',nonRootRequired:'是否要求非 root 运行',runAsRoot:'实际是否以 root 运行',persistenceRequired:'是否要求持久化',persistenceConfigured:'实际是否配置持久化',backupRequired:'是否要求备份',backupConfigured:'实际是否配置备份',rollbackRequired:'是否要求回滚',rollbackConfigured:'实际是否配置回滚',
    requiredEventFields:'审计事件必需字段',configuredEventFields:'实际审计事件字段',forbiddenLogFields:'禁止记录的字段名',configuredLogFields:'实际记录的字段名',retentionLimitDays:'允许的日志保留天数',configuredRetentionDays:'实际日志保留天数',
    change:'变更名称',affectedAreas:'本次变更影响的范围',regressionAreas:'实际覆盖的回归范围',requiredTestKinds:'必需的测试类型',configuredTestKinds:'已配置的测试类型'};
  var valueLabels={true:'是',false:'否',request:'请求',response:'响应',private:'私有',public:'公开',authenticated:'登录后可访问',before_send:'仅发送前失败',any_failure:'任意失败',never:'不重试',fail:'标记失败',resume:'继续执行',replay:'重新执行',requests:'请求数',bytes:'字节',items:'条目数',milliseconds:'毫秒',atomicWrite:'原子写入',idempotency:'幂等',concurrencyControl:'并发控制',cacheInvalidation:'缓存失效'};
  function fieldLabel(key){return fieldLabels[key]||key;}
  function resolveSchema(schema,defs){
    if(schema.$ref)return resolveSchema(defs[schema.$ref.split('/').pop()],defs);
    if(schema.anyOf)return Object.assign({},resolveSchema(schema.anyOf.find(function(s){return s.type!=='null';}),defs),{nullable:schema.anyOf.some(function(s){return s.type==='null';})});
    return schema;
  }
  function materialEditor(host,raw,rule,schema,onchange){
    var defs=schema.$defs||{},itemSchema=resolveSchema(schema.properties[rule.materialKey].items,defs),rows=[],bindings=[],actions=[];
    function read(){try{var parsed=raw.value.trim()?JSON.parse(raw.value):[];if(!Array.isArray(parsed))throw Error('需要 JSON 数组');rows=parsed;return true;}catch(_){return false;}}
    function sync(){raw.value=rows.length?JSON.stringify(rows,null,2):'';onchange(raw.value);}
    function control(s,value,set,key){
      s=resolveSchema(s,defs);var id='br-field-'+bindings.length,label=fieldLabel(key),html='';
      if(s.type==='object')return '<div class="br-field-group">'+objectFields(s,value||{},set)+'</div>';
      if(s.type==='array'&&resolveSchema(s.items,defs).type==='object'){
        var list=Array.isArray(value)?value:[],item=resolveSchema(s.items,defs);
        html='<fieldset class="br-nested"><legend>'+esc(label)+'</legend>'+list.map(function(v,i){return '<div class="br-nested-row">'+objectFields(item,v,function(next){list[i]=next;set(list);})+action('删除此项',function(){list.splice(i,1);set(list);sync();paint();})+'</div>';}).join('')+action('添加'+label,function(){list.push({});set(list);sync();paint();},list.length>=(s.maxItems||500))+'</fieldset>';return html;
      }
      bindings.push({id:id,schema:s,set:set});
      var attr=' id="'+id+'" data-guided-field="'+esc(key)+'"';
      if(s.type==='boolean'||s.enum){
        var values=s.enum||[true,false];html='<select'+attr+'><option value="">请选择，尚未核对请留空</option>'+values.map(function(v){return '<option value="'+esc(v)+'" '+(value===v?'selected':'')+'>'+esc(valueLabels[String(v)]||v)+'</option>';}).join('')+'</select>';
      }else if(s.type==='array'){
        var choices=resolveSchema(s.items,defs).enum;
        if(choices){html='<select'+attr+' multiple size="'+Math.min(choices.length,4)+'">'+choices.map(function(v){return '<option value="'+esc(v)+'" '+(Array.isArray(value)&&value.includes(v)?'selected':'')+'>'+esc(valueLabels[v]||v)+'</option>';}).join('')+'</select><small>可多选；不适用时不选。</small>';}
        else html='<textarea'+attr+' rows="2" placeholder="每行一项；没有则留空">'+esc(Array.isArray(value)?value.join('\n'):'')+'</textarea><small>每行一项，不需要 JSON 引号。</small>';
      }else{
        var numeric=s.type==='integer'||s.type==='number';
        html='<input'+attr+' type="'+(numeric?'number':'text')+'" '+(numeric?'step="1" '+(s.minimum!==undefined?'min="'+s.minimum+'" ':'')+(s.exclusiveMinimum!==undefined?'min="'+(s.exclusiveMinimum+1)+'" ':'')+(s.maximum!==undefined?'max="'+s.maximum+'" ':''):'')+(s.maxLength?'maxlength="'+s.maxLength+'" ':'')+'value="'+esc(value==null?'':value)+'" placeholder="'+(s.nullable?'未配置时可留空':key==='path'?'/orders/{id}':'填写已核对的信息')+'">';
      }
      return '<div class="br-field"><label for="'+id+'">'+esc(label)+'</label>'+html+'</div>';
    }
    function objectFields(s,obj,set){return Object.keys(s.properties||{}).map(function(key){return control(s.properties[key],obj[key],function(v){obj[key]=v;set(obj);},key);}).join('');}
    function action(label,fn,disabled){var i=actions.push(fn)-1;return '<button class="btn btn--ghost" type="button" data-material-action="'+i+'" '+(disabled?'disabled':'')+'>'+esc(label)+'</button>';}
    function paint(){
      bindings=[];actions=[];
      host.innerHTML=(rows.length?rows.map(function(row,i){return '<fieldset class="br-material-row"><legend>材料 '+(i+1)+'</legend><div class="br-fields">'+objectFields(itemSchema,row&&typeof row==='object'&&!Array.isArray(row)?row:{},function(next){rows[i]=next;})+'</div>'+action('删除这条材料',function(){rows.splice(i,1);sync();paint();})+'</fieldset>';}).join(''):'<div class="br-empty-material"><strong>先添加一条你要核对的材料</strong><p>按中文字段填写业务要求与实际配置。尚未核对的选项请留空，不会自动当作“否”。</p></div>')+action('添加一条材料',function(){rows.push({});sync();paint();},rows.length>=500);
      bindings.forEach(function(binding){var el=host.querySelector('#'+binding.id);el.oninput=function(){var s=binding.schema,value=el.value;if(s.type==='boolean')value=value===''?undefined:value==='true';else if(s.type==='array')value=el.multiple?Array.from(el.selectedOptions).map(function(o){return o.value;}):value.split(/\r?\n/).map(function(v){return v.trim();}).filter(Boolean);else if(s.type==='integer'||s.type==='number')value=value===''?(s.nullable?null:undefined):Number(value);else if(s.enum&&value==='')value=undefined;binding.set(value);sync();};});
      host.querySelectorAll('[data-material-action]').forEach(function(button){button.onclick=actions[Number(button.dataset.materialAction)];});
    }
    function validate(s,value,path){
      s=resolveSchema(s,defs);if(value===null&&s.nullable)return '';
      if(value===undefined||value===null)return path+'：请填写或核对';
      if(s.type==='object'){
        if(typeof value!=='object'||Array.isArray(value))return path+'：需要一条材料对象';
        var keys=Object.keys(s.properties||{});
        for(var i=0;i<keys.length;i++){var key=keys[i],v=value[key],child=resolveSchema(s.properties[key],defs);if(v===undefined&&child.type==='array'&&!(child.minItems>0))continue;var error=validate(child,v,path+' / '+fieldLabel(key));if(error)return error;}
      }else if(s.type==='array'){
        if(!Array.isArray(value))return path+'：需要列表';
        if(value.length<(s.minItems||0)||value.length>(s.maxItems||Infinity))return path+'：条目数量不符合要求';
        for(var j=0;j<value.length;j++){var issue=validate(s.items,value[j],path+' 第'+(j+1)+'项');if(issue)return issue;}
      }else if(s.type==='boolean'&&typeof value!=='boolean')return path+'：请选择是或否';
      else if(s.type==='integer'||s.type==='number'){
        if(!Number.isFinite(value)||(s.type==='integer'&&!Number.isInteger(value))||value<(s.minimum===undefined?-Infinity:s.minimum)||value>(s.maximum===undefined?Infinity:s.maximum)||(s.exclusiveMinimum!==undefined&&value<=s.exclusiveMinimum))return path+'：数值超出允许范围';
      }else if(s.type==='string'&&(typeof value!=='string'||value.length<(s.minLength||0)||value.length>(s.maxLength||Infinity)||(s.pattern&&!new RegExp(s.pattern).test(value))))return path+'：格式或长度不符合要求';
      if(s.enum&&!s.enum.includes(value))return path+'：请选择支持的值';return '';
    }
    function fillEmptyLists(s,obj){s=resolveSchema(s,defs);if(s.type==='object'&&obj&&typeof obj==='object')Object.keys(s.properties).forEach(function(k){var child=resolveSchema(s.properties[k],defs);if(child.type==='array'&&obj[k]===undefined)obj[k]=[];else fillEmptyLists(child,obj[k]);});else if(s.type==='array'&&Array.isArray(obj))obj.forEach(function(v){fillEmptyLists(s.items,v);});}
    read();if(host)paint();
    return {refresh:function(){if(!read())return false;paint();return true;},validate:function(){if(!read())return '需要有效的 JSON 数组';for(var i=0;i<rows.length;i++){fillEmptyLists(itemSchema,rows[i]);var error=validate(itemSchema,rows[i],'材料 '+(i+1));if(error)return error;}return '';},value:function(){return rows;}};
  }
  function link(t){return '<a href="'+(t.reviewGroup==='DATA_RELIABILITY'?'#/backend-reliability':'#/backend-review')+'?id='+esc(t.taskId)+'">'+esc(states[t.status]||t.status)+'</a>';}
  cp.pages.backendReview={title:'接口与权限安全',render:async function(root){
    if(this.cleanup)this.cleanup();
    var hash=location.hash,disposed=false,timer,busy=false,params=new URLSearchParams(hash.split('?')[1]||''),id=params.get('id');
    var group=hash.split('?')[0]==='#/backend-reliability'?'DATA_RELIABILITY':'API_SECURITY',groupPath=group==='DATA_RELIABILITY'?'#/backend-reliability':'#/backend-review',groupTitle=group==='DATA_RELIABILITY'?'数据与运行可靠性':'接口与权限安全';
    cp.pages.backendReview.title=groupTitle;
    function historyPage(cursor){return svc.list('reviewGroup='+group+(cursor?'&cursor='+cursor:''));}
    function live(){return !disposed&&location.hash===hash&&root.isConnected;}
    function cleanup(){disposed=true;clearTimeout(timer);document.removeEventListener('visibilitychange',visibility);window.removeEventListener('hashchange',cleanup);}
    this.cleanup=cleanup;
    function visibility(){clearTimeout(timer);if(!document.hidden&&id&&live())poll();}
    document.addEventListener('visibilitychange',visibility);window.addEventListener('hashchange',cleanup);
    root.innerHTML='<div class="page br-workspace"><header class="br-heading"><div><p class="br-eyebrow">CodePilot / 后端与工程审查</p><h1>'+cp.ui.icon(group==='DATA_RELIABILITY'?'database':'shield')+esc(groupTitle)+'</h1><p>核对业务要求与实际配置，找出提交材料中的矛盾。</p></div>'+(!id&&params.get('tab')!=='history'?'<button class="btn btn--ghost" type="submit" form="br-form" id="br-submit-top">开始审查</button>':'<a class="btn btn--ghost" href="'+groupPath+'">新建审查</a>')+'</header><nav class="br-tabs" aria-label="审查工作台"><a href="'+groupPath+'" '+(!id&&params.get('tab')!=='history'?'aria-current="page"':'')+'>材料与检查</a><a href="'+groupPath+'?tab=history" '+(params.get('tab')==='history'?'aria-current="page"':'')+'>任务历史</a>'+(id?'<span aria-current="page">任务报告</span>':'')+'</nav><p id="br-message" role="status" aria-live="polite">正在读取工作台…</p><div id="br-content"></div></div>';
    var content=root.querySelector('#br-content'),msg=root.querySelector('#br-message'),catalog;
    function say(text){if(live())msg.textContent=text;}
    function ruleName(ruleId){var rule=catalog&&catalog.rules.find(function(r){return r.ruleId===ruleId;});return rule?rule.title:ruleId;}
    function report(t){
      var c=t.coverage;
      content.innerHTML='<section class="br-report-head"><div><p class="br-eyebrow">'+esc(t.taskId)+'</p><h2>'+esc(states[t.status]||t.status)+'</h2><p>阶段 '+esc(t.stage)+' · 原因 '+esc(t.reasonCode)+'</p></div>'+(!t.isFinal?'<button type="button" class="btn btn--ghost" id="br-cancel">取消任务</button>':'')+'</section><div class="br-metrics">'+[['计划检查',c.planned],['材料冲突',c.failed],['未测',c.notTested],['无法判定',c.inconclusive],['执行错误',c.errors]].map(function(m){return '<div><span>'+m[0]+'</span><strong>'+m[1]+'</strong></div>';}).join('')+'</div><aside class="br-notice"><strong>运行安全尚未验证</strong><p>通过 '+c.passed+' · 适用 '+c.applicable+' · 适用性未知 '+c.applicabilityUnknown+' · 计划中可判定比例 '+(c.ratio===null?'—':Math.round(c.ratio*100)+'%')+'。材料摘要来自提交者，不能代替源码或隔离环境验证。</p></aside><div class="br-report-grid"><section class="br-panel"><h2>逐项检查</h2>'+(t.results.length?t.results.map(function(r){return '<article class="br-result" data-outcome="'+esc(r.outcome)+'"><header><strong>'+cp.ui.icon((catalog.rules.find(function(rule){return rule.ruleId===r.ruleId;})||{}).iconName||'doc')+esc(r.domainId||'材料')+' · '+esc(ruleName(r.ruleId))+'</strong><span>'+esc(outcomes[r.outcome]||r.outcome)+'</span></header><p>'+esc(r.reasonCode)+'</p>'+((r.evidence&&r.evidence.length)||r.limitations&&r.limitations.length?'<details><summary>查看证据与覆盖限制</summary><pre>'+json({evidence:r.evidence,limitations:r.limitations})+'</pre></details>':'')+(r.missingMaterials?'<p>缺少材料：'+esc(r.missingMaterials.join('、'))+'</p>':'')+'</article>';}).join(''):'<p>尚未生成检查结果。</p>')+'</section><section class="br-panel"><h2>待复核发现 · '+t.findings.length+'</h2>'+(t.findings.length?t.findings.map(function(f){return '<article class="br-result"><strong>'+cp.ui.icon((catalog.domains.find(function(d){return d.domainId===f.domainId;})||{}).iconName||'alert')+esc(f.title)+'</strong><p>证据等级：需人工复核 · 仅提交材料</p><p>'+esc(f.limitation)+'</p><details><summary>查看材料冲突</summary><pre>'+json(f.evidence)+'</pre></details></article>';}).join(''):'<p>当前没有材料冲突发现；无发现不代表后端安全。</p>')+'</section></div><section class="br-panel"><h2>接口清单 · '+t.operations.length+'</h2><div class="br-operations">'+t.operations.map(function(o){return '<p><code>'+esc(o.method)+' '+esc(o.pathTemplate)+'</code></p>';}).join('')+'</div></section><section class="br-panel"><h2>覆盖说明</h2>'+t.limitations.map(function(v){return '<p>'+esc(v)+'</p>';}).join('')+'<details><summary>查看领域覆盖边界</summary>'+t.uncoveredDomains.map(function(d){return '<p>'+esc(d.domainId+' · '+d.title+'：'+d.reason)+'</p>';}).join('')+'</details></section>';
      var button=content.querySelector('#br-cancel');
      if(button)button.onclick=async function(){button.disabled=true;clearTimeout(timer);try{await svc.cancel(id);await poll();}catch(err){say(err.message);button.disabled=false;}};
    }
    async function poll(){
      if(!live()||busy||document.hidden)return;
      busy=true;
      try{var task=await svc.get(id);if(!live())return;if((task.reviewGroup||'API_SECURITY')!==group){location.hash=(task.reviewGroup==='DATA_RELIABILITY'?'#/backend-reliability':'#/backend-review')+'?id='+id;return;}report(task);say(task.isFinal?'报告已保存；刷新可恢复。':'正在执行所选检查，结果逐项保存。');if(!task.isFinal)timer=setTimeout(poll,1000);}
      catch(err){say('读取失败：'+err.message);timer=setTimeout(poll,3000);}
      finally{busy=false;}
    }
    function historyMarkup(){return '<section class="br-panel"><h2>后端任务历史</h2><p>仅显示当前账号的任务，按创建时间倒序排列。</p><div id="br-history"></div><button class="btn btn--ghost" type="button" id="br-more" hidden>加载更多</button></section>';}
    function appendHistory(page){
      content.querySelector('#br-history').insertAdjacentHTML('beforeend',page.items.map(function(t){return '<article class="br-history-row"><div>'+link(t)+'<p>'+esc(t.createdAt)+' · '+esc(t.taskId)+'</p></div><span>'+t.coverage.planned+' 项计划 · '+t.coverage.failed+' 项材料冲突</span></article>';}).join('')||'<p class="br-empty">还没有后端审查任务。提交第一份契约后，可在这里找回报告。</p>');
      var more=content.querySelector('#br-more');more.hidden=!page.nextCursor;
      more.onclick=async function(){more.disabled=true;try{var next=await historyPage(page.nextCursor);if(live())appendHistory(next);}catch(err){say(err.message);}finally{more.disabled=false;}};
    }
    try{
      catalog=await svc.catalog();if(!live())return;
      if(id){await poll();return;}
      if(params.get('tab')==='history'){content.innerHTML=historyMarkup();appendHistory(await historyPage());say('');return;}
      var data=await Promise.all([cp.api.request('/projects'),historyPage()]);if(!live())return;
      var projects=data[0].items.filter(function(p){return p.status==='active';}),rules=catalog.rules.filter(function(r){return r.materialKey&&r.reviewGroup===group;}),drafts={},selected={},includeContract=true;
      rules.forEach(function(r){drafts[r.materialKey]='';selected[r.ruleId]=false;});
      content.innerHTML='<aside class="br-notice"><strong>先准备材料，再选择需要核对的专项</strong><p>这里核对你填写的要求与配置是否一致；不连接被审查后端。可选 '+rules.length+' 项专项检查。只读接口文档也能开始；不确定的配置不要猜填。</p></aside><form id="br-form"><section class="br-base br-panel"><div><h2>1. 选择项目</h2><label for="br-project">当前项目</label><select id="br-project" name="projectId" required><option value="">请选择项目</option>'+projects.map(function(p){return '<option value="'+esc(p.id)+'" '+(p===projects[0]?'selected':'')+'>'+esc(p.name)+'</option>';}).join('')+'</select><details id="br-quick-project" '+(!projects.length?'open':'')+'><summary>快速创建项目</summary><label for="br-project-url">项目网址（可选）</label><input id="br-project-url" type="text" inputmode="url" placeholder="https://example.org"><label for="br-project-name">项目名称</label><input id="br-project-name" maxlength="80" placeholder="例如：我的订单服务"><button class="btn btn--ghost" type="button" id="br-create-project">创建并选择</button><p class="br-hint">无网址时只需填写名称。只保存项目信息，不访问网站或上传源码。</p></details><label class="br-check"><input id="br-contract-check" type="checkbox" checked>结构读取与支持范围校验</label><p>'+(group==='DATA_RELIABILITY'?'B2–B12 可仅提交专项材料；没有契约时，结构读取和 B1 标记未测。':'结构读取默认选中，可按需要调整。选中但缺材料的专项检查会标为未测。')+'</p></div><div><h2>2. 提供接口文档</h2><div class="br-import"><label class="btn btn--ghost br-file-label" for="br-import-file">'+cp.ui.icon('upload')+'导入 OpenAPI / 材料包</label><input id="br-import-file" class="visually-hidden" type="file" accept=".json,application/json"><span class="br-hint">仅选择 JSON，无需上传整套项目。</span></div><label for="br-contract">接口文档（OpenAPI JSON）'+(group==='DATA_RELIABILITY'?'（可选）':'')+'</label><textarea id="br-contract" name="contract" rows="5" '+(group==='API_SECURITY'?'required':'')+' spellcheck="false" placeholder="粘贴接口文档 JSON，或使用上方按钮导入"></textarea><span class="br-hint">从项目的接口文档导出 OpenAPI 3.0 / 3.1 JSON（FastAPI 通常为 /openapi.json）。不接收源码包；整个请求最多 5 MiB，引用不展开。</span></div></section><header class="br-section-heading"><h2>3. 填写需要核对的专项</h2><p>添加材料后自动选中该专项；不相关的项目不用填写。</p></header><div class="br-mobile-picker"><label for="br-module-select">选择要填写的专项</label><select id="br-module-select">'+rules.map(function(r){return '<option value="'+esc(r.domainId)+'">'+esc(r.domainId+' · '+catalog.domains.find(function(d){return d.domainId===r.domainId;}).shortTitle)+'</option>';}).join('')+'</select></div><div class="br-builder"><nav class="br-module-nav" aria-label="审查模块">'+rules.map(function(r,i){return '<button type="button" data-module="'+esc(r.domainId)+'">'+cp.ui.icon(r.iconName)+'<span class="br-module-code">'+esc(r.domainId)+'</span><span>'+esc(catalog.domains.find(function(d){return d.domainId===r.domainId;}).shortTitle)+'<small data-ready="'+esc(r.materialKey)+'">尚未提供材料</small></span></button>';}).join('')+'</nav><section class="br-editor br-panel" id="br-editor"></section></div><footer class="br-submit"><div><strong id="br-selection"></strong><p id="br-preflight" role="status"></p></div><button class="btn btn--primary" type="submit">提交材料并审查</button></footer></form>'+historyMarkup();
      var active=rules[0],form=content.querySelector('#br-form'),editor=content.querySelector('#br-editor');
      var contractInput=form.elements.contract;
      function summary(){
        var chosen=rules.filter(function(r){return selected[r.ruleId];});
        content.querySelector('#br-selection').textContent='已选 '+((includeContract?1:0)+chosen.length)+' 项检查'+(includeContract?' · 含结构读取':' · 专项材料');
        var missing=chosen.filter(function(r){try{return !JSON.parse(drafts[r.materialKey]||'[]').length;}catch(_){return true;}});
        content.querySelector('#br-preflight').textContent=(missing.length?'缺少材料：'+missing.map(function(r){return r.domainId;}).join('、')+'；这些专项将记录为未测。':chosen.length?'已选专项均有材料，提交前仍会校验字段。':'尚未选择专项。可只读取接口文档，或在下方添加专项材料。')+(!contractInput.value.trim()?' 当前未提供接口文档。':'');
      }
      contractInput.oninput=summary;
      function readiness(rule){var label=content.querySelector('[data-ready="'+rule.materialKey+'"]'),text=drafts[rule.materialKey];try{var rows=text?JSON.parse(text):[];label.textContent=Array.isArray(rows)&&rows.length?'已填写 '+rows.length+' 条':'尚未提供材料';}catch(_){label.textContent='JSON 格式待修正';}}
      function openModule(rule){
        active=rule;
        content.querySelector('#br-module-select').value=rule.domainId;
        content.querySelectorAll('[data-module]').forEach(function(b){b.setAttribute('aria-current',b.dataset.module===rule.domainId?'page':'false');});
        var domain=catalog.domains.find(function(d){return d.domainId===rule.domainId;});
        editor.innerHTML='<header class="br-editor-head"><div><p class="br-eyebrow">专项材料 / '+esc(rule.domainId)+'</p><h2>'+cp.ui.icon(domain.iconName)+esc(domain.shortTitle)+'</h2></div><label class="br-check"><input type="checkbox" id="br-enabled" '+(selected[rule.ruleId]?'checked':'')+'>纳入本次检查</label></header><p>'+esc(rule.description)+'</p><p class="br-hint">材料来源：你核对过的接口文档、业务要求或配置摘要。只填策略和字段名称，请勿粘贴身份凭证或真实个人数据。</p><div id="br-guided"></div><p id="br-material-status" role="status"></p><details id="br-json"><summary>JSON 编辑（高级）</summary><label for="br-material">专项材料 JSON</label><textarea id="br-material" rows="8" spellcheck="false" placeholder="留空时，本项记录为未测">'+esc(drafts[rule.materialKey])+'</textarea><p class="br-hint">字段 '+esc(rule.materialKey)+'，最多 500 条。编辑后会同步到上方表单；格式错误时先保留原文。</p></details><details><summary>查看格式示例</summary><p class="br-hint">这是合成示例，不能证明你的项目已经实现这些策略。填写前请核对真实要求和配置。</p><button type="button" class="btn btn--ghost" id="br-example">填入格式示例</button><pre>'+json(rule.materialExample)+'</pre></details>';
        var raw=editor.querySelector('#br-material'),status=editor.querySelector('#br-material-status');
        function changed(value){drafts[rule.materialKey]=value;if(value.trim()){selected[rule.ruleId]=true;editor.querySelector('#br-enabled').checked=true;}readiness(rule);summary();status.textContent='';say('');}
        var guided=materialEditor(editor.querySelector('#br-guided'),raw,rule,catalog.materialsSchema,changed);
        editor.querySelector('#br-enabled').onchange=function(ev){selected[rule.ruleId]=ev.target.checked;summary();};
        raw.oninput=function(){changed(raw.value);var valid=guided.refresh();editor.querySelector('#br-guided').hidden=!valid;status.textContent=valid?'':'JSON 格式待修正。原文已保留，修正后恢复表单。';};
        if(!guided.refresh()){editor.querySelector('#br-guided').hidden=true;editor.querySelector('#br-json').open=true;status.textContent='JSON 格式待修正，原文已保留。';}
        editor.querySelector('#br-example').onclick=function(){raw.value=JSON.stringify(rule.materialExample,null,2);changed(raw.value);guided.refresh();editor.querySelector('#br-guided').hidden=false;status.textContent='已填入合成示例。请替换成核对过的项目材料后再提交。';};
      }
      content.querySelectorAll('[data-module]').forEach(function(b){b.onclick=function(){openModule(rules.find(function(r){return r.domainId===b.dataset.module;}));};});
      content.querySelector('#br-module-select').onchange=function(){var value=this.value;openModule(rules.find(function(r){return r.domainId===value;}));};
      openModule(active);summary();appendHistory(data[1]);
      content.querySelector('#br-contract-check').onchange=function(ev){includeContract=ev.target.checked;summary();};
      content.querySelector('#br-create-project').onclick=async function(){
        var button=this;button.disabled=true;
        try{
          var url=content.querySelector('#br-project-url').value.trim(),name=content.querySelector('#br-project-name').value.trim();
          if(url&&!/^https?:\/\//i.test(url))url='https://'+url;
          if(!name&&url)name=new URL(url).hostname;
          if(!name)throw Error('请输入项目名称，或粘贴网址自动命名。');
          var project=await cp.projectService.save({name:name,url:url,kind:url?'website':'materials'});
          if(!live())return;
          projects.push(project);var option=document.createElement('option');option.value=project.id;option.textContent=project.name;form.elements.projectId.appendChild(option);form.elements.projectId.value=project.id;
          content.querySelector('#br-quick-project').open=false;say('项目已创建并选中。请提交契约材料开始审查。');
        }catch(err){say('创建项目失败：'+err.message);}finally{button.disabled=false;}
      };
      var importTicket=0;
      content.querySelector('#br-import-file').onchange=async function(ev){
        var file=ev.target.files[0],ticket=++importTicket;if(!file)return;
        try{
          var bundle=await cp.reviewImport.read(file);if(!live()||ticket!==importTicket)return;
          if(bundle.reviewGroup&&bundle.reviewGroup!==group)throw Error('材料包属于另一审查分类，请切换分类后导入。');
          var material=bundle.materials||{},keys=rules.map(function(r){return r.materialKey;});
          if(Object.keys(material).some(function(k){return !keys.includes(k)||!Array.isArray(material[k]);}))throw Error('材料包包含当前分类不支持的材料字段或非数组材料。');
          var allowedChecks=['BE-CONTRACT-READ-001'].concat(rules.map(function(r){return r.ruleId;}));
          if(bundle.checks!==undefined&&(!Array.isArray(bundle.checks)||!bundle.checks.length||new Set(bundle.checks).size!==bundle.checks.length||bundle.checks.some(function(c){return !allowedChecks.includes(c);})))throw Error('材料包检查选择不符合当前分类。');
          if(bundle.checks!==undefined){includeContract=bundle.checks.includes('BE-CONTRACT-READ-001');content.querySelector('#br-contract-check').checked=includeContract;}
          form.elements.contract.value=bundle.openapi?JSON.stringify(bundle.openapi,null,2):'';
          rules.forEach(function(r){drafts[r.materialKey]=material[r.materialKey]?JSON.stringify(material[r.materialKey],null,2):'';selected[r.ruleId]=bundle.checks!==undefined?bundle.checks.includes(r.ruleId):!!(material[r.materialKey]&&material[r.materialKey].length);readiness(r);});
          if(bundle.project){
            content.querySelector('#br-project-url').value=bundle.project.url||'';
            content.querySelector('#br-project-name').value=bundle.project.name||'';
            var existing=projects.find(function(p){return bundle.project.url?p.url.replace(/\/$/,'')===bundle.project.url.replace(/\/$/,''):p.kind==='materials'&&p.name===bundle.project.name;});
            form.elements.projectId.value=existing?existing.id:'';content.querySelector('#br-quick-project').open=!existing;
          }
          openModule(active);summary();say('已导入 '+file.name+'。请确认项目与材料后点击开始审查；尚未创建任务。');
        }catch(err){say('导入失败：'+err.message);}finally{ev.target.value='';}
      };

      var key=crypto.randomUUID(),lastBody='';
      form.onsubmit=async function(ev){
        ev.preventDefault();var buttons=root.querySelectorAll('[type=submit]');if(buttons[0].disabled)return;buttons.forEach(function(b){b.disabled=true;});say('正在提交材料…');
        try{
          var materials={};
          rules.forEach(function(r){if(selected[r.ruleId]&&drafts[r.materialKey].trim()){
            var validator=materialEditor(null,{value:drafts[r.materialKey]},r,catalog.materialsSchema,function(){}),issue=validator.validate();
            if(issue){openModule(r);editor.querySelector('#br-material-status').textContent=issue;editor.scrollIntoView({block:'start'});throw Error(r.domainId+' '+issue);}
            materials[r.materialKey]=validator.value();
          }});
          if(!form.elements.projectId.value)throw Error('请先选择项目，或填写项目名称并点击“创建并选择”。');
          var contract;try{contract=group==='DATA_RELIABILITY'&&!form.elements.contract.value.trim()?null:JSON.parse(form.elements.contract.value);}catch(_){throw Error('OpenAPI JSON 格式无效');}
          var body={reviewGroup:group,projectId:form.elements.projectId.value,openapi:contract,materials:materials,checks:(includeContract?['BE-CONTRACT-READ-001']:[]).concat(rules.filter(function(r){return selected[r.ruleId];}).map(function(r){return r.ruleId;}))};
          if(!body.checks.length)throw Error('请至少选择一项检查。');
          if(!contract&&!Object.keys(materials).some(function(k){return materials[k].length;}))throw Error('尚无可审查的材料。请提供接口文档，或添加至少一条专项材料。');
          var serialized=JSON.stringify(body);if(lastBody&&lastBody!==serialized)key=crypto.randomUUID();lastBody=serialized;
          var task=await svc.create(body,key);if(live())location.hash=groupPath+'?id='+task.taskId;
        }catch(err){say('创建失败：'+err.message);}finally{buttons.forEach(function(b){b.disabled=false;});}
      };
      say('未提交的材料仅在本页暂存，离开后不保留。提交后保存审查报告和必要的材料摘要。');
    }catch(err){say('加载失败：'+err.message);}
  }};
})();
