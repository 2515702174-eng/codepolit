/* Read only a user-selected JSON file. Never traverse a folder or follow refs. */
(function(){
  'use strict';
  var cp=window.CodePilot;
  cp.reviewImport={
    maxBytes:5*1024*1024,
    read:async function(file){
      if(!file)throw new Error('请先选择 JSON 文件。');
      var name=file.name.split(/[\\/]/).pop().toLowerCase();
      // Check the name before accessing file contents, including .env.json.
      if(name==='.env'||name.indexOf('.env.')===0)throw new Error('不允许读取环境文件。');
      if(!name.endsWith('.json'))throw new Error('仅支持 JSON；不读取目录、ZIP 或源码。');
      if(file.size>this.maxBytes)throw new Error('JSON 文件不能超过 5 MiB。');
      var value;try{value=JSON.parse(await file.text());}catch(_){throw new Error('文件不是有效 JSON。');}
      if(!value||typeof value!=='object'||Array.isArray(value))throw new Error('JSON 顶层必须是对象。');
      if(typeof value.openapi==='string')return {openapi:value};
      var allowed=['openapi','materials','project','reviewGroup','checks'];
      if(Object.keys(value).some(function(k){return !allowed.includes(k);}))throw new Error('材料包含未知字段。只接收 openapi、materials、project、reviewGroup、checks。');
      if(value.openapi==null){
        if(value.reviewGroup!=='DATA_RELIABILITY'||!value.materials)throw new Error('材料包缺少 OpenAPI 对象。');
      }else if(typeof value.openapi!=='object'||Array.isArray(value.openapi))throw new Error('openapi 必须是对象。');
      if(value.materials!==undefined&&(!value.materials||typeof value.materials!=='object'||Array.isArray(value.materials)))throw new Error('materials 必须是对象。');
      if(value.project!==undefined){
        if(!value.project||typeof value.project!=='object'||Array.isArray(value.project)||Object.keys(value.project).some(function(k){return !['name','url'].includes(k);})||(value.project.url!==undefined&&typeof value.project.url!=='string')||(value.project.name!==undefined&&typeof value.project.name!=='string'))throw new Error('project 只接收 name、url，提供的字段必须为字符串。');
      }
      if(value.reviewGroup!==undefined&&!['API_SECURITY','DATA_RELIABILITY'].includes(value.reviewGroup))throw new Error('reviewGroup 无效。');
      return value;
    }
  };
})();
