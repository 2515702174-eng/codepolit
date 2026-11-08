from fastapi.testclient import TestClient
from backend.main import create_app
from backend.storage import Repository

HEADERS={'X-CodePilot':'layout-inspector'}


def test_accounts_sessions_and_private_resources(tmp_path):
    app=create_app(tmp_path)
    with TestClient(app) as client:
        assert client.get('/api/history').status_code==401
        assert client.post('/api/auth/register',headers=HEADERS,json={'username':'ab','password':'Short1'}).status_code==422
        response=client.post('/api/auth/register',headers=HEADERS,json={'username':'alice','password':'Secure123'})
        assert response.status_code==200,response.text
        alice=response.json()
        cookie=client.cookies.get('codepilot_session')
        assert 'httponly' in response.headers['set-cookie'].lower()
        assert 'samesite=strict' in response.headers['set-cookie'].lower()
        sid='c'*32
        shot=f'/api/scans/{sid}/screenshots/desktop-1440-0.png'
        app.state.repo.save(dict(id=sid,name='Private',ownerId=alice['id'],createdAt='2026-10-22',status='completed',findings=[],screenshots=[{'url':shot}]))
        directory=tmp_path/sid
        directory.mkdir()
        (directory/'desktop-1440-0.png').write_bytes(b'png')
        assert len(client.get('/api/history').json()['items'])==1
        assert client.get(shot).status_code==200
        assert client.post('/api/logout',headers=HEADERS).status_code==200
        client.cookies.set('codepilot_session',cookie)
        assert client.get('/api/auth/me').status_code==401
        client.cookies.clear()
        assert client.post('/api/auth/register',headers=HEADERS,json={'username':'bob','password':'Secure456'}).status_code==200
        assert client.get('/api/history').json()=={'items':[]}
        for suffix in ('','/report','/screenshots/desktop-1440-0.png'):
            assert client.get(f'/api/scans/{sid}'+suffix).status_code==404
        assert client.delete(f'/api/scans/{sid}',headers=HEADERS).status_code==404
        assert client.post(f'/api/scans/{sid}/cancel',headers=HEADERS).status_code==404
        assert client.post('/api/auth/login',headers=HEADERS,json={'username':'alice','password':'Wrong123'}).status_code==401
        assert client.post('/api/auth/login',headers=HEADERS,json={'username':'ALICE','password':'Secure123'}).status_code==200
        assert client.get('/api/scans/'+sid+'/report').status_code==200
        with app.state.repo.connect() as db:
            stored=db.execute('SELECT password_hash FROM users WHERE username=?',('alice',)).fetchone()[0]
            assert stored!='Secure123'
            assert db.execute('SELECT token_hash FROM sessions WHERE token_hash=?',(cookie,)).fetchone() is None


def test_auth_rate_limit_and_legacy_records(tmp_path):
    Repository(tmp_path).save(dict(id='d'*32,createdAt='2026',status='completed',findings=[]))
    with TestClient(create_app(tmp_path)) as client:
        assert client.post('/api/auth/register',headers=HEADERS,json={'username':'tester','password':'Secure12'}).status_code==200
        assert client.get('/api/history').json()['items']==[]
        for _ in range(9):
            client.post('/api/auth/login',headers=HEADERS,json={'username':'tester','password':'BadPass1'})
        assert client.post('/api/auth/login',headers=HEADERS,json={'username':'tester','password':'BadPass1'}).status_code==429
