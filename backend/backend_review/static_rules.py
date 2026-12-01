"""Deterministic comparisons of explicit requirements and submitted manifests.

These runners never execute source, identities, network requests or tools. A
failed comparison confirms a material discrepancy, not an exploited backend.
"""
from .catalog import STATIC_RULES, DOMAINS, RULESET_VERSION
from .adapters import METHODS


def security_snapshot(value):
    if not isinstance(value,list):return {'invalid':True}
    if any(not isinstance(v,dict) or any(not isinstance(scopes,list) for scopes in v.values()) for v in value):return {'invalid':True}
    return [{name:[] for name in v} for v in value]


def schema_snapshot(value):
    if not isinstance(value,dict):return {'unsupported':True}
    if '$ref' in value or any(k in value for k in ('allOf','anyOf','oneOf','additionalProperties','patternProperties')):
        return {'unsupported':True}
    if value.get('type')!='object' or not isinstance(value.get('properties'),dict):return {'unsupported':True}
    return {'type':'object','properties':{k:{flag:True for flag in ('readOnly','writeOnly') if isinstance(v,dict) and v.get(flag) is True} for k,v in value['properties'].items()}}


def content_snapshot(value):
    if not isinstance(value,dict) or '$ref' in value:return {'unsupported':True}
    media=value.get('content',{}).get('application/json') if isinstance(value.get('content',{}),dict) else None
    return {'schema':schema_snapshot(media.get('schema'))} if isinstance(media,dict) else {'unsupported':True}


def contract_snapshot(doc):
    result={'openapi':doc['openapi'],'info':{'title':'Contract snapshot','version':'1'},'paths':{}}
    if 'security' in doc:result['security']=security_snapshot(doc['security'])
    schemes=doc.get('components',{}).get('securitySchemes',{}) if isinstance(doc.get('components',{}),dict) else {}
    result['declaredSchemes']=list(schemes) if isinstance(schemes,dict) else []
    for path,item in doc['paths'].items():
        result['paths'][path]={}
        for method,operation in item.items():
            if method not in METHODS:continue
            out={}
            if '$ref' in item or '$ref' in operation:out['unsupported']=True
            if 'security' in operation:out['security']=security_snapshot(operation['security'])
            out['requestBody']=content_snapshot(operation.get('requestBody'))
            responses=operation.get('responses',{})
            out['responses']={code:content_snapshot(value) for code,value in responses.items() if str(code).startswith('2')} if isinstance(responses,dict) else {}
            result['paths'][path][method]=out
    return result


def compare(rule,material,checkpoint):
    rows=material.get('materials',{}).get(rule['materialKey'],[])
    base=dict(ruleId=rule['ruleId'],domainId=rule['domainId'],reviewGroup='API_SECURITY',
              category=next(c for i,t,c in DOMAINS if i==rule['domainId']),ruleVersion=RULESET_VERSION,
              scope='submitted_materials_only',findings=[])
    if not rows:return dict(base,outcome='not_tested',reasonCode='missing_material',missingMaterials=[rule['materialKey']]),{}
    doc=material['openapi'];observations=[];unknown=[]
    def mismatch(index,code,**details):observations.append(dict(materialIndex=index,reasonCode=code,**details))
    for index,row in enumerate(rows):
        checkpoint();domain=rule['domainId'];op=None
        if 'method' in row:
            op=doc['paths'].get(row['path'],{}).get(row['method'].lower())
            if op is None:
                if domain=='A1' and not material.get('referenceCount'):mismatch(index,'operation_missing',method=row['method'],pathTemplate=row['path'])
                else:unknown.append(dict(materialIndex=index,reasonCode='operation_unavailable'))
                continue
            if op.get('unsupported'):
                unknown.append(dict(materialIndex=index,reasonCode='unsupported_operation_reference'));continue
        if domain=='A2' and row['protected']:
            security=op.get('security',doc.get('security',[]))
            if not isinstance(security,list):unknown.append(dict(materialIndex=index,reasonCode='unsupported_security'));continue
            if not security or any(not alternative for alternative in security):mismatch(index,'protected_operation_allows_anonymous')
            elif any(name not in doc.get('declaredSchemes',[]) for alternative in security for name in alternative):unknown.append(dict(materialIndex=index,reasonCode='undeclared_security_scheme'))
        elif domain=='A3':
            excess=sorted(set(row['configuredRoles'])-set(row['allowedRoles']))
            if excess:mismatch(index,'roles_exceed_policy',roles=excess)
            for needed,actual,code in [('ownershipRequired','ownershipEnforced','ownership_boundary_missing'),('tenantRequired','tenantEnforced','tenant_boundary_missing')]:
                if row[needed] and not row[actual]:mismatch(index,code)
        elif domain=='A4':
            schemas=[op.get('requestBody',{})] if row['direction']=='request' else list(op.get('responses',{}).values())
            if not schemas:unknown.append(dict(materialIndex=index,reasonCode='schema_unavailable'))
            for schema in schemas:
                schema=schema.get('schema',{})
                if schema.get('unsupported') or schema.get('type')!='object':unknown.append(dict(materialIndex=index,reasonCode='unsupported_schema'));continue
                visible={k for k,v in schema['properties'].items() if not v.get('readOnly' if row['direction']=='request' else 'writeOnly')}
                excess=sorted(visible-set(row['allowedFields']))
                if excess:mismatch(index,'fields_exceed_allowlist',fields=excess,direction=row['direction'])
        elif domain=='A5':
            if row['expectedVisibility']!=row['configuredVisibility']:mismatch(index,'storage_visibility_mismatch',resource=row['resource'])
            if row['anonymousWriteConfigured'] and not row['anonymousWriteAllowed']:mismatch(index,'anonymous_write_exceeds_policy',resource=row['resource'])
        elif domain=='A6':
            if row['configuredMaxBytes'] is None or row['configuredMaxBytes']>row['maxAllowedBytes']:mismatch(index,'input_limit_exceeds_policy')
            if '*' not in row['allowedOrigins'] and set(row['configuredOrigins'])-set(row['allowedOrigins']):mismatch(index,'origins_exceed_policy')
        elif domain=='A7':
            for needed,actual,code in [('signatureRequired','signatureVerified','signature_verification_missing'),('replayProtectionRequired','replayProtectionEnabled','replay_protection_missing'),('idempotencyRequired','idempotencyEnabled','idempotency_missing')]:
                if row[needed] and not row[actual]:mismatch(index,code)
        elif domain=='A8':
            excess=sorted(set(row['grantedTools'])-set(row['allowedTools']))
            if excess:mismatch(index,'tools_exceed_policy',tools=excess,agentId=row['agentId'])
            if row['isolationRequired'] and not row['externalContentIsolated']:mismatch(index,'external_content_not_isolated')
            if row['approvalRequired'] and not row['approvalEnforced']:mismatch(index,'approval_boundary_missing')
    outcome='fail' if observations else 'inconclusive' if unknown else 'pass'
    if observations:
        base['findings']=[dict(ruleId=rule['ruleId'],domainId=rule['domainId'],reviewGroup='API_SECURITY',
            category=base['category'],ruleVersion=RULESET_VERSION,schemaVersion='1.1',
            title=rule['title']+'：材料存在不一致',reliability='needs_review',severity='info',
            scope='submitted_materials_only',evidence=observations,
            limitation='仅确认提交材料中的冲突；配置摘要未经运行或源码验证，不能据此确认真实漏洞。')]
    return dict(base,outcome=outcome,reasonCode='material_mismatch' if observations else 'partial_support' if unknown else 'material_consistent',
                evidence=observations,limitations=unknown,checkedMaterials=len(rows)),{}


def register():
    from functools import partial
    return {rule['ruleId']:partial(compare,rule) for rule in STATIC_RULES}
