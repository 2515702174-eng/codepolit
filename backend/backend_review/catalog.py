RULESET_VERSION = '0.3.0'
DOMAINS = [
    ('A1','接口契约与前后端衔接','API-CONTRACT'),
    ('A2','认证与账号生命周期','AUTHN'),
    ('A3','功能、对象与租户授权','AUTHZ-OBJECT'),
    ('A4','字段权限与数据最小化','AUTHZ-FIELD'),
    ('A5','数据平台与对象存储权限','AUTHZ-OBJECT'),
    ('A6','输入、上传与浏览器信任边界','INPUT'),
    ('A7','支付、回调与第三方集成','OUTBOUND'),
    ('A8','AI/Agent 应用的额外边界','OUTBOUND'),
    ('B1','功能真实性与端到端闭环','RELIABILITY'),
    ('B2','业务规则、状态机与边界','DATA'),
    ('B3','数据模型、约束与迁移','DATA'),
    ('B4','事务、并发、幂等和缓存一致性','DATA'),
    ('B5','异常路径、超时与恢复','RELIABILITY'),
    ('B6','异步任务与资源生命周期','RELIABILITY'),
    ('B7','性能、配额与成本','RESOURCE'),
    ('B8','环境配置与平台可移植性','OPS'),
    ('B9','依赖、构建与供应链','OPS'),
    ('B10','Docker、发布、备份与回滚','OPS'),
    ('B11','可观测性、隐私与运维','OPS'),
    ('B12','变更回归、测试有效性与维护一致性','OPS'),
]
AVAILABLE = 'BE-CONTRACT-READ-001'

STATIC_RULES = [
    dict(ruleId='BE-A1-CALLS-001',domainId='A1',title='前端调用与契约操作对照',materialKey='frontendCalls',description='比较显式提供的请求路径模板、方法与契约；不分析动态拼接或实际请求。'),
    dict(ruleId='BE-A2-AUTH-001',domainId='A2',title='受保护操作的认证声明',materialKey='authPolicies',description='按显式 protected 策略核对 OpenAPI security；不验证登录、会话过期或注销。'),
    dict(ruleId='BE-A3-ACCESS-001',domainId='A3',title='角色、对象与租户策略对照',materialKey='accessPolicies',description='比较预期权限与用户提供的配置摘要；不证明权限代码实际执行。'),
    dict(ruleId='BE-A4-FIELDS-001',domainId='A4',title='请求与响应字段白名单对照',materialKey='fieldPolicies',description='对照直接内联 JSON object schema 顶层字段；不展开引用或推断敏感字段。'),
    dict(ruleId='BE-A5-STORAGE-001',domainId='A5',title='存储可见性与匿名写策略对照',materialKey='storagePolicies',description='比较显式提供的资源策略与配置摘要；不连接存储平台。'),
    dict(ruleId='BE-A6-INPUT-001',domainId='A6',title='输入大小与来源范围对照',materialKey='inputPolicies',description='核对声明的上传大小上限与来源白名单；不执行上传、注入或浏览器请求。'),
    dict(ruleId='BE-A7-CALLBACK-001',domainId='A7',title='回调验签、重放与幂等策略对照',materialKey='callbackPolicies',description='对照业务要求与提供的回调配置摘要；不重放回调、不发起支付。'),
    dict(ruleId='BE-A8-AGENT-001',domainId='A8',title='Agent 工具权限与确认边界对照',materialKey='agentPolicies',description='比较工具授予范围、外部内容隔离与确认策略；不执行模型或工具。'),
]

from .reliability_catalog import RELIABILITY_RULES
ALL_RULES=STATIC_RULES+RELIABILITY_RULES

DOMAIN_UI={
 'A1':('契约与调用','contract'),'A2':('认证与会话','identity'),'A3':('角色与归属','ownership'),
 'A4':('字段与响应','fields'),'A5':('数据与存储','database'),'A6':('输入与来源','inputBoundary'),
 'A7':('支付与回调','callback'),'A8':('AI / Agent','agent'),
 'B1':('功能闭环','workflow'),'B2':('状态与边界','stateMachine'),'B3':('模型与迁移','database'),
 'B4':('事务与一致性','consistency'),'B5':('异常与恢复','recovery'),'B6':('异步与资源','job'),
 'B7':('配额与成本','budget'),'B8':('环境与平台','environment'),'B9':('依赖与构建','supplyChain'),
 'B10':('部署与回滚','deployment'),'B11':('可观测与隐私','observability'),'B12':('变更与回归','regression')}


def catalog():
    from .material_examples import EXAMPLES
    from .reliability_catalog import RELIABILITY_EXAMPLES
    examples={**EXAMPLES,**RELIABILITY_EXAMPLES}
    from .models import Materials
    domains = [dict(domainId=i, title=t, category=c,
                    reviewGroup='API_SECURITY' if i.startswith('A') else 'DATA_RELIABILITY',
                    implementationStatus='available',shortTitle=DOMAIN_UI[i][0],iconName=DOMAIN_UI[i][1],
                    capabilityScope='static_materials_only') for i,t,c in DOMAINS]
    rules = [dict(ruleId=AVAILABLE, title='结构读取与支持范围校验', domainId='A1',
                  category='API-CONTRACT', reviewGroup='API_SECURITY', implementationStatus='available',
                  requiredMaterials=['openapi'], inputModes=['contract'])]
    rules += [dict(**r,materialExample=examples[r['materialKey']],category=next(d['category'] for d in domains if d['domainId']==r['domainId']),
                   iconName=DOMAIN_UI[r['domainId']][1],reviewGroup='API_SECURITY' if r['domainId'].startswith('A') else 'DATA_RELIABILITY',
                   implementationStatus='available',requiredMaterials=(['openapi'] if r['domainId'].startswith('A') or r['domainId']=='B1' else [])+[r['materialKey']],inputModes=['contract']) for r in ALL_RULES]
    categories=[dict(category=c,reviewGroup=g) for g,cs in (
        ('API_SECURITY',['API-CONTRACT','AUTHN','AUTHZ-FUNCTION','AUTHZ-OBJECT','AUTHZ-FIELD','INPUT','CONFIG','OUTBOUND']),
        ('DATA_RELIABILITY',['RESOURCE','DATA','RELIABILITY','OPS'])) for c in cs]
    return dict(rulesetVersion=RULESET_VERSION, categories=categories, domains=domains, rules=rules,materialsSchema=Materials.model_json_schema(),
                modes=[dict(id='contract',implementationStatus='available'),
                       dict(id='runtime',implementationStatus='disabled'),dict(id='source',implementationStatus='disabled')])
