import re

METHODS = {'get','put','post','delete','options','head','patch','trace'}
WARNING = '本次只审查提交材料，运行安全尚未验证。'


def read_contract(doc, checkpoint=lambda:None):
    if not re.fullmatch(r'3\.(0\.\d+|1\.\d+)', str(doc.get('openapi',''))):
        raise ValueError('unsupported_openapi_version')
    if not isinstance(doc.get('info'),dict) or not isinstance(doc['info'].get('title'),str) or not isinstance(doc['info'].get('version'),str):
        raise ValueError('invalid_info')
    if not isinstance(doc.get('paths'),dict):
        raise ValueError('invalid_paths')
    stack=[(doc,0)]; references=0
    while stack:
        checkpoint()
        value,depth=stack.pop()
        if depth>64: raise ValueError('structure_too_deep')
        if isinstance(value,dict):
            if '$ref' in value:
                if not isinstance(value['$ref'],str):raise ValueError('invalid_ref')
                references+=1
            stack.extend((v,depth+1) for v in value.values())
        elif isinstance(value,list):stack.extend((v,depth+1) for v in value)
    operations=[]
    for path,item in doc['paths'].items():
        checkpoint()
        if not path.startswith('/') or '?' in path or '#' in path or len(path)>2048 or not isinstance(item,dict):raise ValueError('invalid_path_item')
        for method,operation in item.items():
            if method not in METHODS:continue
            if not isinstance(operation,dict):raise ValueError('invalid_operation')
            operations.append(dict(method=method.upper(),pathTemplate=path))
            if len(operations)>10000:raise ValueError('too_many_operations')
    limitations=[WARNING,'只做结构读取与支持范围校验，未完成 OpenAPI 语义校验。',
                 '静态对照只反映提交材料，未执行接口、权限代码、数据库或工程交付验证。']
    if references:limitations.append('所有 $ref 均未展开（含本地及远程引用）；引用内接口和语义不在覆盖范围。')
    if 'webhooks' in doc:limitations.append('webhooks 未解析。')
    if any(isinstance(op,dict) and 'callbacks' in op for item in doc['paths'].values() for op in item.values()):limitations.append('callbacks 未解析。')
    return dict(operations=operations,limitations=limitations,referenceCount=references)
