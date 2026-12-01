from copy import deepcopy
import time
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.backend_review.catalog import AVAILABLE, STATIC_RULES, catalog
from backend.backend_review.reliability_catalog import RELIABILITY_RULES, RELIABILITY_EXAMPLES
from backend.backend_review.models import ReviewInput
from backend.backend_review.registry import RUNNERS
from backend.backend_review.static_rules import contract_snapshot
from test_backend_review import DOC, H, setup


def run(index,changes=None,doc=None):
    rule=RELIABILITY_RULES[index];rows=deepcopy(RELIABILITY_EXAMPLES[rule['materialKey']])
    if changes:rows[0].update(changes)
    material={'openapi':contract_snapshot(doc or DOC),'referenceCount':0,'materials':{rule['materialKey']:rows}}
    return RUNNERS[rule['ruleId']](material,lambda:None)[0]


@pytest.mark.parametrize('index',range(12))
def test_each_reliability_rule_positive_and_missing(index):
    assert run(index)['outcome']=='pass'
    rule=RELIABILITY_RULES[index]
    result,_=RUNNERS[rule['ruleId']]({'openapi':{},'materials':{}},lambda:None)
    assert result['outcome']=='not_tested' and result['missingMaterials']==[rule['materialKey']]


@pytest.mark.parametrize('index,changes,reason',[
    (0,{'operations':[{'method':'DELETE','path':'/missing'}]},'workflow_operation_missing'),
    (1,{'transitions':[]},'required_transition_missing'),
    (2,{'declaredConstraints':[]},'model_constraints_missing'),
    (3,{'declaredGuarantees':[]},'consistency_guarantees_missing'),
    (4,{'configuredTimeoutMs':None},'timeout_exceeds_budget'),
    (5,{'cleanupConfigured':False},'job_cleanup_missing'),
    (6,{'configuredCostCapMicros':None},'cost_cap_exceeds_budget'),
    (7,{'declaredVariables':[]},'environment_variable_names_missing'),
    (8,{'lockfileProvided':False},'lockfile_not_declared'),
    (9,{'rollbackConfigured':False},'rollback_missing'),
    (10,{'configuredLogFields':['authorization']},'forbidden_fields_in_logging_config'),
    (11,{'regressionAreas':[]},'affected_areas_without_regression'),
])
def test_each_reliability_rule_negative(index,changes,reason):
    result=run(index,changes)
    assert result['outcome']=='fail'
    assert reason in {e['reasonCode'] for e in result['evidence']}
    assert result['findings'][0]['reviewGroup']=='DATA_RELIABILITY'
    assert result['findings'][0]['reliability']=='needs_review'
    assert result['findings'][0]['scope']=='submitted_materials_only'


@pytest.mark.parametrize('changes,reason',[
    ({'initialState':'missing'},'initial_state_undefined'),
    ({'terminalStates':['missing']},'terminal_state_undefined'),
    ({'transitions':[{'fromState':'new','toState':'missing'}]},'transition_state_undefined'),
    ({'states':['new','paid','done','new']},'duplicate_states'),
    ({'transitions':[{'fromState':'new','toState':'paid'}]},'terminal_state_unreachable'),
])
def test_state_machine_boundaries(changes,reason):
    assert reason in {e['reasonCode'] for e in run(1,changes)['evidence']}


def test_safe_cycles_and_retry_scopes():
    transitions=deepcopy(RELIABILITY_EXAMPLES['stateMachines'][0]['transitions'])+[{'fromState':'paid','toState':'new'}]
    assert run(1,{'transitions':transitions})['outcome']=='pass'
    assert run(4,{'writes':True,'idempotent':False,'retryScope':'before_send'})['outcome']=='pass'
    assert run(4,{'writes':True,'idempotent':False,'retryScope':'any_failure'})['outcome']=='fail'
    assert run(4,{'retryScope':'never','configuredRetries':0})['outcome']=='pass'
    assert run(5,{'restartPolicy':'replay','idempotent':True})['outcome']=='pass'
    assert run(5,{'restartPolicy':'replay','idempotent':False})['outcome']=='fail'


def test_workflow_unresolved_refs_are_unknown():
    rule=RELIABILITY_RULES[0]
    result,_=RUNNERS[rule['ruleId']]({'openapi':{'paths':{}},'referenceCount':1,'materials':{'workflows':RELIABILITY_EXAMPLES['workflows']}},lambda:None)
    assert result['outcome']=='inconclusive'
    assert result['findings']==[]


def test_group_validation_and_environment_names_only():
    ids=[r['ruleId'] for r in RELIABILITY_RULES]
    assert ReviewInput(projectId='p',openapi=DOC,checks=ids).review_group=='DATA_RELIABILITY'
    for checks,group in [([ids[0]],'API_SECURITY'),([ids[0],STATIC_RULES[0]['ruleId']],None)]:
        with pytest.raises(ValueError):ReviewInput(projectId='p',openapi=DOC,checks=checks,reviewGroup=group)
    materials=deepcopy(RELIABILITY_EXAMPLES);materials['environmentPolicies'][0]['declaredVariables']=['APP_DATA_DIR=/private/value']
    with pytest.raises(ValueError):ReviewInput(projectId='p',openapi=DOC,materials=materials)
    materials=deepcopy(RELIABILITY_EXAMPLES);materials['environmentPolicies'][0]['values']={'demo':'synthetic'}
    with pytest.raises(ValueError):ReviewInput(projectId='p',openapi=DOC,materials=materials)
    assert len(catalog()['rules'])==21


def test_reliability_full_api_group_history_and_ownership(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        pid=setup(c)
        body={'projectId':pid,'openapi':DOC,'reviewGroup':'DATA_RELIABILITY','checks':[AVAILABLE]+[r['ruleId'] for r in RELIABILITY_RULES],'materials':RELIABILITY_EXAMPLES}
        response=c.post('/api/backend-reviews',headers=H,json=body);assert response.status_code==202,response.text
        tid=response.json()['taskId']
        for _ in range(200):
            report=c.get('/api/backend-reviews/'+tid+'/report').json()
            if report['isFinal']:break
            time.sleep(.01)
        assert report['status']=='completed',report
        assert report['coverage']['passed']==report['coverage']['planned']==13
        assert report['reviewGroup']=='DATA_RELIABILITY'
        assert len(c.get('/api/backend-reviews?reviewGroup=DATA_RELIABILITY').json()['items'])==1
        assert c.get('/api/backend-reviews?reviewGroup=API_SECURITY').json()['items']==[]
        assert c.get('/api/backend-reviews?reviewGroup=bad').status_code==422
        assert c.post('/api/backend-reviews',headers=H,json=body).json()['taskId']==tid
        c.post('/api/logout',headers=H);setup(c,'otheruser')
        assert c.get('/api/backend-reviews?reviewGroup=DATA_RELIABILITY').json()['items']==[]
        assert c.get('/api/backend-reviews/'+tid).status_code==404
        assert c.post('/api/backend-reviews/'+tid+'/cancel',headers=H).status_code==404


@pytest.mark.parametrize('index,changes,reason',[
 (2,{'migrationProvided':False},'migration_not_declared'),
 (4,{'configuredRetries':3},'retries_exceed_budget'),
 (5,{'configuredAttempts':4},'job_attempts_exceed_budget'),
 (5,{'cancellationSupported':False},'job_cancellation_missing'),
 (6,{'configuredMaxUnits':None},'resource_quota_exceeds_budget'),
 (7,{'configuredPlatforms':[]},'platform_support_missing'),
 (8,{'integrityCheckConfigured':False},'integrity_check_missing'),
 (9,{'runAsRoot':True},'root_execution_conflicts_policy'),
 (9,{'persistenceConfigured':False},'persistence_missing'),
 (9,{'backupConfigured':False},'backup_missing'),
 (10,{'configuredEventFields':[]},'audit_event_fields_missing'),
 (10,{'configuredRetentionDays':None},'log_retention_exceeds_limit'),
 (11,{'configuredTestKinds':[]},'required_test_kinds_missing'),
])
def test_remaining_reliability_boundaries(index,changes,reason):
    assert reason in {e['reasonCode'] for e in run(index,changes)['evidence']}


def test_material_projects_and_policy_only_tasks(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        setup(c)
        ids=[]
        for name in ('Local backend','Another backend'):
            response=c.post('/api/projects',headers=H,json={'name':name,'kind':'materials'})
            assert response.status_code==201,response.text
            assert response.json()['url']==''
            ids.append(response.json()['id'])
        assert len(set(ids))==2
        assert c.post('/api/projects',headers=H,json={'name':'Missing URL'}).status_code==422
        response=c.post('/api/backend-reviews',headers=H,json={'projectId':ids[0],'reviewGroup':'DATA_RELIABILITY','checks':[AVAILABLE]+[r['ruleId'] for r in RELIABILITY_RULES],'materials':RELIABILITY_EXAMPLES})
        assert response.status_code==202,response.text
        tid=response.json()['taskId']
        for _ in range(100):
            report=c.get('/api/backend-reviews/'+tid+'/report').json()
            if report['isFinal']:break
            time.sleep(.01)
        assert report['status']=='partial' and report['operations']==[]
        assert report['coverage']['passed']==11 and report['coverage']['notTested']==2
        assert report['coverage']['ratio']==11/13
        assert {r['ruleId'] for r in report['results'] if r['outcome']=='not_tested'}=={AVAILABLE,RELIABILITY_RULES[0]['ruleId']}
        # A policy-only request without its explicitly selected contract reader
        # really completes; no synthetic OpenAPI document is generated.
        response=c.post('/api/backend-reviews',headers={**H,'Idempotency-Key':'policy-only'},json={'projectId':ids[0],'checks':[RELIABILITY_RULES[1]['ruleId']],'materials':{'stateMachines':RELIABILITY_EXAMPLES['stateMachines']}})
        assert response.status_code==202,response.text
        tid=response.json()['taskId']
        for _ in range(100):
            report=c.get('/api/backend-reviews/'+tid).json()
            if report['isFinal']:break
            time.sleep(.01)
        assert report['status']=='completed' and report['coverage']['passed']==1


@pytest.mark.parametrize('version',['0.1.0','0.2.0'])
def test_pre_upgrade_idempotency_retry_remains_stable(tmp_path,version):
    import hashlib
    import json
    from test_backend_review import fixture_repository
    repo,body=fixture_repository(tmp_path)
    original=repo.create(body,'u','legacy','request')
    raw=body.model_dump(by_alias=True);raw.pop('reviewGroup')
    raw['materials']={r['materialKey']:[] for r in STATIC_RULES}
    if version=='0.1.0':raw.pop('materials')
    digest=hashlib.sha256(json.dumps(raw,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    original['rulesetVersion']=version
    with repo.repo.connect() as db:
        db.execute('UPDATE backend_review_idempotency SET digest=? WHERE task=?',(digest,original['taskId']))
        db.execute('UPDATE backend_reviews SET body=? WHERE id=?',(json.dumps(original),original['taskId']))
    assert repo.create(body,'u','legacy','retry')['taskId']==original['taskId']
    body.business_notes='changed'
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as exc:repo.create(body,'u','legacy','retry')
    assert exc.value.status_code==409
