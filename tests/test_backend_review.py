import asyncio
import time
import pytest
from fastapi.testclient import TestClient
from backend.main import create_app
from backend.backend_review.models import ReviewInput
from backend.backend_review.config import Settings
from backend.backend_review.repository import ReviewRepository
from backend.backend_review.manager import ReviewManager
from backend.storage import Repository

H={'X-CodePilot':'layout-inspector','Idempotency-Key':'test-key'}
DOC={'openapi':'3.1.0','info':{'title':'Synthetic','version':'1'},'paths':{'/widgets':{'get':{'responses':{'200':{'description':'ok'}}}}}}


def setup(c,name='alice'):
    assert c.post('/api/auth/register',headers=H,json={'username':name,'password':'Secure123'}).status_code==200
    return c.post('/api/projects',headers=H,json={'name':'Synthetic','url':'https://example.org'}).json()['id']


def wait(c,tid):
    for _ in range(100):
        body=c.get('/api/backend-reviews/'+tid+'/report').json()
        if body['isFinal']:return body
        time.sleep(.01)
    pytest.fail('task did not finish')


def test_api_roundtrip_and_isolation(tmp_path):
    with TestClient(create_app(tmp_path)) as c:
        assert c.get('/api/backend-reviews').status_code==401
        pid=setup(c);body={'projectId':pid,'openapi':DOC}
        first=c.post('/api/backend-reviews',headers=H,json=body)
        assert first.status_code==202,first.text
        tid=first.json()['taskId'];report=wait(c,tid)
        assert report['status']=='completed'
        assert report['findings']==[]
        assert report['operations']==[{'method':'GET','pathTemplate':'/widgets'}]
        assert report['coverage']['passed']==1
        assert len(report['uncoveredDomains'])==20
        assert c.post('/api/backend-reviews',headers=H,json=body).json()['taskId']==tid
        assert c.post('/api/backend-reviews',headers=H,json=dict(body,businessNotes='changed')).status_code==409
        assert c.post('/api/backend-reviews/'+tid+'/cancel',headers=H).json()['status']=='completed'
        assert len(c.get('/api/backend-reviews').json()['items'])==1
        c.post('/api/logout',headers=H);setup(c,'bob')
        for suffix in ('','/report'):
            assert c.get('/api/backend-reviews/'+tid+suffix).status_code==404
        assert c.post('/api/backend-reviews/'+tid+'/cancel',headers=H).status_code==404
        assert c.post('/api/backend-reviews',headers=H,json=body).status_code==404


@pytest.mark.parametrize('change',[
    {'inputMode':'runtime'},{'inputMode':'source'},{'checks':['unavailable']},{'unknown':True},
    {'openapi':{'openapi':'2.0','paths':{}}},{'openapi':{'openapi':'3.1.0','info':{},'paths':[]}},
])
def test_invalid_inputs(tmp_path,change):
    with TestClient(create_app(tmp_path)) as c:
        pid=setup(c)
        r=c.post('/api/backend-reviews',headers=H,json=dict({'projectId':pid,'openapi':DOC},**change))
        assert r.status_code==422
        assert r.json()['requestId'] and r.json()['errorCode']
        assert c.get('/api/backend-reviews').json()['items']==[]


def test_size_and_refs(tmp_path,monkeypatch):
    monkeypatch.setenv('CODEPILOT_BACKEND_REVIEW_MAX_INPUT_BYTES','1024')
    with TestClient(create_app(tmp_path)) as c:
        pid=setup(c)
        assert c.post('/api/backend-reviews',headers=H,json={'projectId':pid,'openapi':DOC,'businessNotes':'x'*1024}).status_code==422
        doc=dict(DOC,components={'schemas':{'Widget':{'$ref':'https://unreachable.invalid/schema'}}})
        r=c.post('/api/backend-reviews',headers=H,json={'projectId':pid,'openapi':doc})
        report=wait(c,r.json()['taskId'])
        assert report['referenceCount']==1
        assert any('$ref' in s for s in report['limitations'])


def fixture_repository(tmp_path):
    repo=Repository(tmp_path)
    with repo.connect() as db:db.execute('INSERT INTO projects VALUES(?,?,?,?)',('p','u','https://example.org','{"status":"active"}'))
    r=ReviewRepository(repo,Settings());r.initialize()
    return r,ReviewInput(projectId='p',openapi=DOC)


def test_cancel_restart_and_terminal_guards(tmp_path):
    r,body=fixture_repository(tmp_path)
    a=r.create(body,'u','a','request');b=r.create(body,'u','b','request')
    r.transition(a['taskId'],('queued',),status='cancelled',isFinal=True)
    assert r.transition(a['taskId'],('running',),status='completed') is None
    r.initialize()
    assert r.get(a['taskId'],'u')['status']=='cancelled'
    assert r.get(b['taskId'],'u')['reasonCode']=='service_restarted'
    assert r.get(b['taskId'],'u')['coverage']['ratio'] is None


def test_concurrent_idempotency_pagination_and_safe_snapshot(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    r,body=fixture_repository(tmp_path)
    body.openapi=dict(DOC,components={'securitySchemes':{'demo':{'type':'apiKey','description':'synthetic-value-not-for-storage'}}})
    with ThreadPoolExecutor(max_workers=4) as pool:
        ids=list(pool.map(lambda _:r.create(body,'u','same','request')['taskId'],range(4)))
    assert len(set(ids))==1
    with r.repo.connect() as db:
        raw=db.execute('SELECT body FROM backend_review_materials').fetchone()[0]
    assert 'synthetic-value-not-for-storage' not in raw
    for index in range(3):r.create(body,'u',str(index),'request')
    first=r.history('u',None,None,2);second=r.history('u',None,first['nextCursor'],2)
    assert len(first['items'])==len(second['items'])==2
    assert len({t['taskId'] for t in first['items']+second['items']})==4
    running=r.claim()
    assert running['status']=='running'
    r.transition(running['taskId'],('running',),status='cancelled',isFinal=True)
    assert r.transition(running['taskId'],('running',),status='completed') is None


def test_worker_error_and_missing_material(tmp_path,monkeypatch):
    import backend.backend_review.manager as module
    async def scenario():
        r,body=fixture_repository(tmp_path);m=ReviewManager(r);await m.start()
        try:
            task=r.create(body,'u','missing','request')
            with r.repo.connect() as db:db.execute('DELETE FROM backend_review_materials WHERE task=?',(task['taskId'],))
            m.wake.set()
            for _ in range(100):
                await asyncio.sleep(.01)
                if r.get(task['taskId'],'u')['isFinal']:break
            assert r.get(task['taskId'],'u')['results'][0]['outcome']=='not_tested'
            def broken(*args):raise RuntimeError('synthetic')
            monkeypatch.setitem(module.RUNNERS,'BE-CONTRACT-READ-001',broken)
            task=r.create(body,'u','error','request');m.wake.set()
            for _ in range(100):
                await asyncio.sleep(.01)
                if r.get(task['taskId'],'u')['isFinal']:break
            assert r.get(task['taskId'],'u')['coverage']['errors']==1
        finally:await m.close()
    asyncio.run(scenario())
