"""Positive/negative/unsupported cases for each concrete static rule."""
from copy import deepcopy
import time
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.backend_review.models import ReviewInput
from backend.backend_review.static_rules import contract_snapshot
from backend.backend_review.registry import RUNNERS
from backend.backend_review.catalog import STATIC_RULES, AVAILABLE, catalog
from backend.backend_review.material_examples import EXAMPLES

DOC={'openapi':'3.1.0','info':{'title':'Synthetic','version':'1'},'components':{'securitySchemes':{'session':{'type':'http','scheme':'bearer'}}},
     'security':[{'session':[]}], 'paths':{'/widgets':{'get':{'responses':{'200':{'content':{'application/json':{'schema':{'type':'object','properties':{'id':{'type':'string'},'name':{'type':'string'}}}}}}}}},'/callbacks/payment':{'post':{}}}}


def run(index,rows=None,doc=None):
    rule=STATIC_RULES[index]
    material={'openapi':contract_snapshot(deepcopy(doc or DOC)),'referenceCount':0,'materials':{rule['materialKey']:deepcopy(EXAMPLES[rule['materialKey']] if rows is None else rows)}}
    return RUNNERS[rule['ruleId']](material,lambda:None)[0]


@pytest.mark.parametrize('index',range(8))
def test_material_positive_and_missing(index):
    assert run(index)['outcome']=='pass'
    assert run(index,[])['outcome']=='not_tested'
    assert not run(index,[])['findings']


@pytest.mark.parametrize('index,change',[
    (0,{'method':'DELETE'}),(1,{'protected':True}),(2,{'configuredRoles':['admin']}),
    (3,{'allowedFields':['id']}),(4,{'configuredVisibility':'public'}),
    (5,{'configuredMaxBytes':None}),(6,{'signatureVerified':False}),(7,{'grantedTools':['delete_all']}),
])
def test_explicit_mismatch(index,change):
    row=dict(EXAMPLES[STATIC_RULES[index]['materialKey']][0],**change)
    doc=deepcopy(DOC)
    if index==1:doc['security']=[]
    result=run(index,[row],doc)
    assert result['outcome']=='fail'
    assert result['findings'][0]['reliability']=='needs_review'
    assert result['findings'][0]['scope']=='submitted_materials_only'
    assert result['evidence']


def test_auth_inheritance_optional_and_invalid_scheme():
    doc=deepcopy(DOC);doc['paths']['/widgets']['get']['security']=[]
    assert run(1,doc=doc)['outcome']=='fail'
    doc['paths']['/widgets']['get']['security']=[{}, {'session':[]}]
    assert run(1,doc=doc)['outcome']=='fail'
    doc['paths']['/widgets']['get']['security']=[{'missing':[]}]
    assert run(1,doc=doc)['outcome']=='inconclusive'
    doc['paths']['/widgets']['get']['security']={'malformed':True}
    assert run(1,doc=doc)['outcome']=='inconclusive'


def test_field_ref_unknown_and_directional_fields():
    doc=deepcopy(DOC);schema=doc['paths']['/widgets']['get']['responses']['200']['content']['application/json']['schema']
    schema['properties']['internal']={'type':'string','writeOnly':True}
    assert run(3,doc=doc)['outcome']=='pass'
    schema['properties']['internal'].pop('writeOnly')
    assert run(3,doc=doc)['outcome']=='fail'
    schema['$ref']='https://unreachable.invalid/schema'
    assert run(3,doc=doc)['outcome']=='inconclusive'


@pytest.mark.parametrize('index', [1,2,3,5,6])
def test_missing_operation_not_assumed_safe(index):
    rows=deepcopy(EXAMPLES[STATIC_RULES[index]['materialKey']]);rows[0]['path']='/unknown'
    assert run(index,rows)['outcome']=='inconclusive'


def test_agent_callback_and_tenant_each_boundary():
    for index,field in [(2,'ownershipEnforced'),(6,'replayProtectionEnabled'),(6,'idempotencyEnabled'),(7,'externalContentIsolated'),(7,'approvalEnforced')]:
        row=dict(EXAMPLES[STATIC_RULES[index]['materialKey']][0]);row[field]=False
        assert run(index,[row])['outcome']=='fail'
    row=dict(EXAMPLES['accessPolicies'][0],tenantRequired=True,tenantEnforced=False)
    assert run(2,[row])['outcome']=='fail'


def test_strict_materials_and_duplicate_selection():
    for materials in ({'agentPolicies':[dict(EXAMPLES['agentPolicies'][0],token='synthetic')]},
                      {'authPolicies':[{'method':'GET','path':'/widgets','protected':'false'}]},
                      {'frontendCalls':[{'method':'GET','path':'/widgets?token=synthetic'}]}):
        with pytest.raises(ValueError):ReviewInput(projectId='p',openapi=DOC,materials=materials)
    with pytest.raises(ValueError):ReviewInput(projectId='p',openapi=DOC,checks=[AVAILABLE,AVAILABLE])


def test_full_api_all_modules_and_projection(tmp_path):
    headers={'X-CodePilot':'layout-inspector','Idempotency-Key':'all-modules'}
    with TestClient(create_app(tmp_path)) as c:
        c.post('/api/auth/register',headers=headers,json={'username':'staticreview','password':'Secure123'})
        pid=c.post('/api/projects',headers=headers,json={'name':'Synthetic','url':'https://example.org'}).json()['id']
        rules=[AVAILABLE]+[r['ruleId'] for r in STATIC_RULES]
        response=c.post('/api/backend-reviews',headers=headers,json={'projectId':pid,'openapi':DOC,'checks':rules,'materials':EXAMPLES})
        assert response.status_code==202,response.text
        tid=response.json()['taskId']
        for _ in range(200):
            task=c.get('/api/backend-reviews/'+tid).json()
            if task['isFinal']:break
            time.sleep(.01)
        assert task['status']=='completed',task
        assert len(task['results'])==task['coverage']['planned']==task['coverage']['passed']==9
        assert task['findings']==[]
        from backend.backend_review.repository import ReviewRepository
        raw=c.app.state.backend_review_repository.material(tid)
        assert 'securitySchemes' not in raw['openapi'].get('components',{})
        assert raw['openapi']['security']==[{'session':[]}]
        assert len(c.get('/api/backend-review-rules').json()['materialsSchema']['properties'])==20


def test_mixed_checks_missing_does_not_inflate_coverage(tmp_path):
    from backend.backend_review.repository import coverage
    result=coverage([{'outcome':'pass'},{'outcome':'not_tested'}],2)
    assert result['ratio']==.5 and result['notTested']==1 and result['applicabilityUnknown']==1
    assert coverage([{'outcome':'not_tested'}],1)['ratio'] is None


@pytest.mark.parametrize('timed_out',[False,True])
def test_multi_rule_error_budget_and_progress(tmp_path,monkeypatch,timed_out):
    import asyncio
    from test_backend_review import fixture_repository
    from backend.backend_review.manager import ReviewManager
    async def scenario():
        repo,body=fixture_repository(tmp_path)
        ids=[AVAILABLE,STATIC_RULES[0]['ruleId'],STATIC_RULES[1]['ruleId']]
        body.checks=ids
        def good(material,checkpoint):return {'ruleId':AVAILABLE,'outcome':'pass','reasonCode':'synthetic'},{}
        def broken(material,checkpoint):raise TimeoutError() if timed_out else RuntimeError('synthetic')
        monkeypatch.setitem(RUNNERS,ids[0],good)
        monkeypatch.setitem(RUNNERS,ids[1],broken)
        monkeypatch.setitem(RUNNERS,ids[2],lambda m,c:({'ruleId':ids[2],'outcome':'pass','reasonCode':'synthetic'},{}))
        manager=ReviewManager(repo);await manager.start()
        try:
            task=repo.create(body,'u','multi','request');manager.wake.set()
            for _ in range(100):
                await asyncio.sleep(.01)
                report=repo.get(task['taskId'],'u')
                if report['isFinal']:break
            assert report['status']==('timeout' if timed_out else 'partial')
            assert report['coverage']['planned']==3
            assert [r['outcome'] for r in report['results']]==['pass','error','not_tested' if timed_out else 'pass']
        finally:await manager.close()
    asyncio.run(scenario())


def test_cancel_running_keeps_completed_check(tmp_path,monkeypatch):
    import asyncio
    import threading
    from test_backend_review import fixture_repository
    from backend.backend_review.manager import ReviewManager
    async def scenario():
        repo,body=fixture_repository(tmp_path)
        ids=[AVAILABLE,STATIC_RULES[0]['ruleId'],STATIC_RULES[1]['ruleId']];body.checks=ids
        started=threading.Event();release=threading.Event();ran_last=[]
        def slow(material,checkpoint):
            started.set();assert release.wait(5)
            return {'ruleId':ids[1],'outcome':'pass','reasonCode':'synthetic'},{}
        monkeypatch.setitem(RUNNERS,ids[1],slow)
        monkeypatch.setitem(RUNNERS,ids[2],lambda m,c:ran_last.append(True))
        manager=ReviewManager(repo);await manager.start()
        try:
            task=repo.create(body,'u','cancel','request');manager.wake.set()
            for _ in range(100):
                await asyncio.sleep(.01)
                if started.is_set():break
            assert started.is_set()
            repo.transition(task['taskId'],('running',),status='cancelled',isFinal=True)
            release.set();await asyncio.sleep(.1)
            report=repo.get(task['taskId'],'u')
            assert report['status']=='cancelled'
            assert len(report['results'])==1 and report['results'][0]['outcome']=='pass'
            assert not ran_last
        finally:release.set();await manager.close()
    asyncio.run(scenario())
