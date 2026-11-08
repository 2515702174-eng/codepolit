from fastapi.testclient import TestClient
from backend.main import create_app


def test_named_task_delete_removes_persisted_report_and_screenshot(tmp_path):
    from backend.storage import Repository
    sid='b'*32
    shot=f'/api/scans/{sid}/screenshots/desktop-1440-0.png'
    repo=Repository(tmp_path)
    repo.save({'id':sid,'createdAt':'2026-10-22','status':'completed',
               'name':'首页回归','findings':[], 'screenshots':[{'url':shot}]})
    directory=tmp_path/sid
    directory.mkdir()
    (directory/'desktop-1440-0.png').write_bytes(b'example')
    with TestClient(create_app(tmp_path)) as client:
        user=client.post('/api/auth/register',json={'username':'tester','password':'Test1234'},headers={'X-CodePilot':'layout-inspector'}).json()
        saved=repo.get(sid)
        saved['ownerId']=user['id']
        repo.save(saved)
        assert client.get('/api/history').json()['items'][0]['name']=='首页回归'
        assert client.delete(f'/api/scans/{sid}').status_code==403
        assert client.delete(f'/api/scans/{sid}',headers={'X-CodePilot':'layout-inspector'}).status_code==200
        assert client.get(f'/api/scans/{sid}/report').status_code==404
        assert client.get(shot).status_code==404
        assert client.get('/api/history').json()['items']==[]
    assert not directory.exists()
    assert Repository(tmp_path).get(sid) is None


def test_scan_name_validation():
    from backend.main import ScanInput
    from pydantic import ValidationError
    import pytest
    assert ScanInput(url='https://example.com',name='首页回归').name=='首页回归'
    with pytest.raises(ValidationError):
        ScanInput(url='https://example.com',name='x'*121)


def test_input_and_local_request_boundary(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert client.get('/api/health').json()['mode']=='real'
        assert client.get('/api/history').status_code==401
        client.post('/api/auth/register',json={'username':'tester','password':'Test1234'},headers={'X-CodePilot':'layout-inspector'})
        assert client.get('/api/history').json()=={'items':[]}
        assert client.post('/api/scans',json={'url':'http://127.0.0.1'}).status_code==403
        headers={'X-CodePilot':'layout-inspector'}
        assert client.post('/api/scans',headers=headers,json={'url':'http://127.0.0.1'}).status_code==422
        assert client.post('/api/scans',headers=headers,json={'url':'https://example.com','checks':['invented']}).status_code==422
        assert client.post('/api/scans',headers={**headers,'Origin':'https://untrusted.example'},json={'url':'https://example.com'}).status_code==403
        assert client.get('/api/scans/not-a-task/report').status_code==404
        assert client.get('/api/health',headers={'Host':'evil.example'}).status_code==400


def test_interrupted_jobs_are_not_reported_as_success(tmp_path):
    from backend.storage import Repository
    repo=Repository(tmp_path)
    repo.save({'id':'a'*32,'createdAt':'2026-10-21','status':'running'})
    with TestClient(create_app(tmp_path)) as client:
        user=client.post('/api/auth/register',json={'username':'tester','password':'Test1234'},headers={'X-CodePilot':'layout-inspector'}).json()
        saved=repo.get('a'*32)
        saved['ownerId']=user['id']
        repo.save(saved)
        scan=client.get('/api/scans/'+'a'*32).json()
        assert scan['status']=='failed'
        assert '重启' in scan['failureReason']


def test_retired_findings_are_filtered_from_report_and_all_counts(tmp_path):
    from backend.storage import Repository
    sid='c'*32
    owner='placeholder'
    repo=Repository(tmp_path)
    findings=[
        {'id':'old','ruleId':'click-target-size','type':'click-target'},
        {'id':'kept','ruleId':'occlusion','type':'occlusion'},
    ]
    repo.save({'id':sid,'createdAt':'2026-10-26','status':'completed','name':'旧报告',
               'ownerId':owner,'findings':findings,'findingsCount':23,'screenshots':[]})
    with TestClient(create_app(tmp_path)) as client:
        user=client.post('/api/auth/register',json={'username':'counter','password':'Test1234'},
                         headers={'X-CodePilot':'layout-inspector'}).json()
        saved=repo.get(sid); saved['ownerId']=user['id']; repo.save(saved)
        history=client.get('/api/history').json()['items'][0]
        report=client.get(f'/api/scans/{sid}/report').json()
        assert history['findingsCount'] == 1
        assert report['scan']['findingsCount'] == 1
        assert [item['id'] for item in report['findings']] == ['kept']
