from fastapi.testclient import TestClient
from backend.main import create_app
from backend.storage import Repository
from backend.projects import ProjectRepository
H={'X-CodePilot':'layout-inspector'}

def login(c,name):
    r=c.post('/api/auth/register',headers=H,json={'username':name,'password':'Secure123'});assert r.status_code==200;return r.json()

def create(c,name='Website',url='https://example.org/'):
    r=c.post('/api/projects',headers=H,json={'name':name,'url':url});assert r.status_code==201,r.text;return r.json()

def test_project_crud_filters_and_ownership(tmp_path):
    app=create_app(tmp_path)
    with TestClient(app) as c:
        assert c.get('/api/projects').status_code==401
        a=login(c,'alice');p=create(c);pid=p['id']
        assert c.get('/api/projects').json()['stats']==dict(totalProjects=1,activeProjects=1,totalScans=0,openIssues=0)
        assert c.post('/api/projects',headers=H,json={'name':'Duplicate','url':'https://example.org'}).status_code==409
        for url in ('javascript:alert(1)','https://user:pass@example.org','http://127.0.0.1','http://10.0.0.1','https://example.org:bad'):
            assert c.post('/api/projects',headers=H,json={'name':'bad','url':url}).status_code==422
        assert c.post('/api/projects',headers=H,json={'name':' ','url':'https://other.org'}).status_code==422
        body={k:p[k] for k in ('name','url','description','technology','tags','viewports','icon','status')};body.update(name='Renamed',status='archived')
        assert c.patch('/api/projects/'+pid,headers=H,json=body).status_code==200
        assert c.get('/api/projects?q=renamed&status=archived').json()['items'][0]['id']==pid
        assert c.get('/api/projects?q=missing').json()['items']==[]
        c.cookies.clear();login(c,'bob')
        for suffix in ('','/overview','/scans','/issues'):
            assert c.get('/api/projects/'+pid+suffix).status_code==404
        assert c.patch('/api/projects/'+pid,headers=H,json=body).status_code==404
        assert c.delete('/api/projects/'+pid,headers=H).status_code==404
        create(c,'Same website permitted for another owner')
        assert c.get('/api/projects/not-found').status_code==404

def test_project_scans_issues_pagination_delete_and_legacy(tmp_path,monkeypatch):
    app=create_app(tmp_path)
    with TestClient(app) as c:
        a=login(c,'alice');p=create(c);pid=p['id'];repo=app.state.repo
        repo.save(dict(id='e'*32,ownerId=a['id'],createdAt='2026-11-01',status='completed',findings=[]))
        for i in range(105):
            repo.save(dict(id=f'{i:032x}',projectId=pid,ownerId=a['id'],name='run',url=p['url'],createdAt=f'2026-11-{i%28+1:02d}',status='completed',findings=[dict(id='F-'+str(i),title='Overflow',type='layout-overflow',severity='critical' if i==0 else 'high',status='open')]))
        overview=c.get('/api/projects/'+pid+'/overview').json()
        assert overview['stats']['totalScans']==105
        assert overview['stats']['openIssues']==105 and overview['stats']['criticalIssues']==1
        assert len(overview['trend'])==105
        r=c.get('/api/projects/'+pid+'/scans?page=6').json();assert r['total']==105 and len(r['items'])==5
        assert c.get('/api/projects/'+pid+'/issues?severity=critical').json()['total']==1
        assert c.get('/api/projects/'+pid+'/issues?page=6').json()['total']==105
        assert c.get('/api/projects/'+pid+'/scans?page=0').status_code==422
        assert c.delete('/api/projects/'+pid,headers=H).json()['scansPreserved']
        assert repo.get(f'{0:032x}')['projectId'] is None
        stale=dict(id='f'*32,ownerId=a['id'],projectId=pid,createdAt='2026',status='completed',findings=[]);repo.save(stale)
        assert repo.get('f'*32)['projectId'] is None
        assert c.get('/api/account/usage').json()['total']==107
        Repository(tmp_path);Repository(tmp_path)
        assert repo.get('e'*32) and c.get('/api/projects').json()['items']==[]

def test_project_scan_calls_existing_manager_and_checks_owner(tmp_path,monkeypatch):
    app=create_app(tmp_path)
    async def resolve(*args):return ['93.184.216.34']
    monkeypatch.setattr('backend.main.resolve_public',resolve)
    with TestClient(app) as c:
        a=login(c,'alice');p=create(c)
        calls=[]
        def create_scan(url,viewports,checks,name,owner,project):
            calls.append(project)
            scan=dict(id='a'*32,url=url,viewports=viewports,checks=checks,name=name,ownerId=owner,projectId=project,createdAt='2026-11-09',status='queued',findings=[])
            app.state.repo.save(scan);return scan
        monkeypatch.setattr(app.state.manager,'create',create_scan)
        payload=dict(projectId=p['id'],url=p['url'])
        assert c.post('/api/scans',headers=H,json=payload).status_code==202
        assert calls==[p['id']]
        c.cookies.clear();login(c,'bob')
        assert c.post('/api/scans',headers=H,json=payload).status_code==404
        assert calls==[p['id']]
