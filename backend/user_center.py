"""Account-owned settings. No credentials are accepted or serialized."""
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
import time
import os
from datetime import datetime, timezone
from io import BytesIO
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, ConfigDict
from . import auth


def valid_email(value):
    if len(value)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', value):
        raise HTTPException(422, '邮箱格式无效。')
    return value.lower()


class Profile(BaseModel):
    model_config=ConfigDict(extra='forbid')
    nickname: str=Field(default='',max_length=50)
    bio: str=Field(default='',max_length=500)


class Sensitive(BaseModel):
    currentPassword: str=Field(max_length=128)
    email: str | None=None
    newPassword: str | None=None
    confirmPassword: str | None=None


class Preferences(BaseModel):
    model_config=ConfigDict(extra='forbid')
    provider: str='openai'
    model: str=Field(default='',max_length=100)
    temperature: float=Field(default=0.2,ge=0,le=2)
    maxTokens: int=Field(default=128,ge=16,le=1024)
    purpose: str='explanation'


def initialize(repo):
    with repo.connect() as db:
        db.execute('CREATE TABLE IF NOT EXISTS account_settings(user_id TEXT PRIMARY KEY, body TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS avatars(user_id TEXT PRIMARY KEY, body BLOB)')
        db.execute('CREATE TABLE IF NOT EXISTS ai_attempts(user_id TEXT, created INTEGER)')


def install(app, delete_scan):
    def repo():
        r=app.state.repo
        initialize(r)
        return r

    def uid(request): return request.state.user['id']
    def digest(request): return hashlib.sha256(request.cookies.get(auth.COOKIE,'').encode()).hexdigest()
    def verify(request, password):
        now=int(time.time())
        with repo().connect() as db:
            db.execute('DELETE FROM auth_attempts WHERE created<?',(now-60,))
            address='sensitive:'+uid(request)
            if db.execute('SELECT count(*) FROM auth_attempts WHERE address=?',(address,)).fetchone()[0]>=10: raise HTTPException(429,'操作过于频繁，请稍后重试。')
            db.execute('INSERT INTO auth_attempts VALUES(?,?)',(address,now))
            row=db.execute('SELECT salt,password_hash FROM users WHERE id=?',(uid(request),)).fetchone()
        if not hmac.compare_digest(auth.password_hash(password,row[0]),row[1]):
            raise HTTPException(401,'当前密码错误。')

    @app.get('/api/account/profile')
    def profile(request:Request):
        with repo().connect() as db:
            row=db.execute('SELECT username,email,nickname,bio FROM users WHERE id=?',(uid(request),)).fetchone()
            avatar=db.execute('SELECT 1 FROM avatars WHERE user_id=?',(uid(request),)).fetchone()
        return dict(username=row[0],email=row[1],nickname=row[2] or '',bio=row[3] or '',emailVerified=False,hasAvatar=bool(avatar))

    @app.put('/api/account/profile')
    def save_profile(body:Profile,request:Request):
        with repo().connect() as db:
            db.execute('UPDATE users SET nickname=?,bio=? WHERE id=?',(body.nickname.strip(),body.bio.strip(),uid(request)))
        return profile(request)

    @app.put('/api/account/email')
    def email(body:Sensitive,request:Request):
        verify(request,body.currentPassword)
        value=valid_email(body.email or '')
        try:
            with repo().connect() as db:
                if db.execute('SELECT 1 FROM users WHERE (email=? OR username=?) AND id<>?',(value,value,uid(request))).fetchone():
                    raise HTTPException(409,'邮箱已被使用。')
                db.execute('UPDATE users SET email=? WHERE id=?',(value,uid(request)))
        except sqlite3.IntegrityError: raise HTTPException(409,'邮箱已被使用。')
        return profile(request)

    @app.put('/api/account/password')
    def password(body:Sensitive,request:Request):
        verify(request,body.currentPassword)
        value=body.newPassword or ''
        if value!=body.confirmPassword or not 6<=len(value)<=12 or not all(re.search(p,value) for p in ('[A-Z]','[a-z]','[0-9]')):
            raise HTTPException(422,'新密码须为 6–12 位，包含大小写字母与数字，两次输入一致。')
        token=secrets.token_urlsafe(32); salt=secrets.token_hex(16); now=int(time.time())
        with repo().connect() as db:
            db.execute('UPDATE users SET salt=?,password_hash=? WHERE id=?',(salt,auth.password_hash(value,salt),uid(request)))
            db.execute('DELETE FROM sessions WHERE user_id=?',(uid(request),))
            db.execute('INSERT INTO sessions(token_hash,user_id,expires,id,created,last_active) VALUES(?,?,?,?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),uid(request),now+auth.TTL,secrets.token_hex(16),now,now))
        response=JSONResponse({'ok':True})
        response.set_cookie(auth.COOKIE,token,httponly=True,samesite='strict',secure=request.url.scheme=='https',max_age=auth.TTL,path='/')
        return response

    @app.get('/api/account/sessions')
    def sessions(request:Request):
        with repo().connect() as db:
            rows=db.execute('SELECT id,created,last_active,token_hash FROM sessions WHERE user_id=? AND expires>?',(uid(request),int(time.time()))).fetchall()
        return {'items':[dict(id=r[0],created=r[1],lastActive=r[2],current=r[3]==digest(request),device='未知') for r in rows]}

    @app.delete('/api/account/sessions/{session_id}')
    def revoke(session_id:str,request:Request):
        with repo().connect() as db:
            db.execute('DELETE FROM sessions WHERE user_id=? AND token_hash<>? AND (id=? OR ?=\'others\')',(uid(request),digest(request),session_id,session_id))
        return {'ok':True}

    @app.put('/api/account/avatar')
    async def avatar_upload(request:Request):
        from PIL import Image, UnidentifiedImageError
        raw=bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw)>2*1024*1024: raise HTTPException(413,'头像不得超过 2 MiB。')
        try:
            im=Image.open(BytesIO(raw))
            if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>16_000_000: raise ValueError()
            im.load(); im.thumbnail((256,256)); out=BytesIO(); im.convert('RGB').save(out,format='PNG')
        except (ValueError,OSError,UnidentifiedImageError,Image.DecompressionBombError):
            raise HTTPException(422,'请上传有效的 PNG、JPEG 或 WebP 图片，最多 1600 万像素。')
        with repo().connect() as db: db.execute('INSERT OR REPLACE INTO avatars VALUES(?,?)',(uid(request),out.getvalue()))
        return {'ok':True}

    @app.get('/api/account/avatar')
    def avatar(request:Request):
        with repo().connect() as db: row=db.execute('SELECT body FROM avatars WHERE user_id=?',(uid(request),)).fetchone()
        if not row: raise HTTPException(404,'未上传头像。')
        return Response(row[0],media_type='image/png')

    @app.get('/api/account/usage')
    def usage(request:Request):
        with repo().connect() as db: rows=db.execute('SELECT created,status FROM usage_ledger WHERE owner=?',(uid(request),)).fetchall()
        month=datetime.now(timezone.utc).strftime('%Y-%m')
        return dict(total=len(rows),month=sum(r[0].startswith(month) for r in rows),success=sum(r[1]=='completed' for r in rows),failed=sum(r[1] in ('failed','timeout') for r in rows),cancelled=sum(r[1]=='cancelled' for r in rows),partial=sum(r[1]=='partial' for r in rows),active=sum(r[1] in ('queued','running') for r in rows))

    @app.get('/api/account/notifications')
    def notifications(request:Request):
        with repo().connect() as db:
            rows=db.execute('SELECT id,status,created,is_read FROM notifications WHERE owner=? ORDER BY created DESC',(uid(request),)).fetchall()
        return {'items':[dict(id=r[0],status=r[1],created=r[2],read=bool(r[3])) for r in rows],'unread':sum(not r[3] for r in rows)}

    @app.put('/api/account/notifications/{notification_id}')
    def read(notification_id:str,request:Request):
        with repo().connect() as db: db.execute('UPDATE notifications SET is_read=1 WHERE owner=? AND (id=? OR ?=\'all\')',(uid(request),notification_id,notification_id))
        return {'ok':True}

    def catalog():
        model=os.getenv('CODEPILOT_AI_MODEL','')
        return dict(providers=[dict(id='openai',name='OpenAI',configured=bool(os.getenv('CODEPILOT_AI_API_KEY')),models=[dict(id=model,text=None,vision=None,tools=None)] if model else [])],defaults=Preferences(model=model).model_dump(),integrated=False)

    @app.get('/api/account/ai/catalog')
    def ai_catalog(): return catalog()

    @app.get('/api/account/ai')
    def ai_get(request:Request):
        with repo().connect() as db: row=db.execute('SELECT body FROM account_settings WHERE user_id=?',(uid(request),)).fetchone()
        return json.loads(row[0]) if row else catalog()['defaults']

    def validate(body):
        if body.provider!='openai' or body.model!=os.getenv('CODEPILOT_AI_MODEL','') or body.purpose not in ('explanation','visual','repair'):
            raise HTTPException(422,'请选择部署端目录中的服务、模型和用途。')

    @app.put('/api/account/ai')
    def ai_save(body:Preferences,request:Request):
        validate(body)
        with repo().connect() as db: db.execute('INSERT OR REPLACE INTO account_settings VALUES(?,?)',(uid(request),body.model_dump_json()))
        return body

    @app.post('/api/account/ai/test')
    async def ai_test(body:Preferences,request:Request):
        import httpx
        import asyncio
        validate(body); now=int(time.time())
        with repo().connect() as db:
            db.execute('DELETE FROM ai_attempts WHERE created<?',(now-60,))
            if db.execute('SELECT count(*) FROM ai_attempts WHERE user_id=?',(uid(request),)).fetchone()[0]>=3: raise HTTPException(429,'每分钟最多测试 3 次。')
            db.execute('INSERT INTO ai_attempts VALUES(?,?)',(uid(request),now))
        key=os.getenv('CODEPILOT_AI_API_KEY')
        if not key or not body.model: raise HTTPException(503,'部署端尚未配置服务凭据或模型。')
        try:
            async with asyncio.timeout(10):
                async with httpx.AsyncClient(timeout=8,follow_redirects=False,trust_env=False) as client:
                    result=await client.post('https://api.openai.com/v1/chat/completions',headers={'Authorization':'Bearer '+key},json={'model':body.model,'messages':[{'role':'user','content':'Reply OK'}],'max_completion_tokens':16})
                    if result.status_code!=200: raise HTTPException(502,'模型服务拒绝连接测试。')
                    payload=result.json()
                    if not payload.get('choices'): raise HTTPException(502,'模型响应格式无效。')
        except (TimeoutError,httpx.TimeoutException): raise HTTPException(504,'连接测试超时。')
        except (httpx.HTTPError,ValueError): raise HTTPException(502,'连接测试失败。')
        return {'connected':True,'capabilitiesVerified':False}

    @app.get('/api/account/data')
    def data(request:Request):
        with repo().connect() as db: rows=db.execute("SELECT id,created,json_extract(body,'$.name'),json_extract(body,'$.status') FROM scans WHERE json_extract(body,'$.ownerId')=? ORDER BY created DESC",(uid(request),)).fetchall()
        return {'items':[dict(id=r[0],created=r[1],name=r[2],status=r[3]) for r in rows]}

    @app.post('/api/account/data/delete')
    async def batch_delete(request:Request):
        body=await request.json(); ids=body.get('ids',[])
        if not isinstance(ids,list) or len(ids)>500 or not all(isinstance(i,str) for i in ids): raise HTTPException(422,'最多选择 500 条记录。')
        # Validate ownership of the whole batch before deleting anything.
        for sid in ids:
            scan=repo().get(sid)
            if not scan or scan.get('ownerId')!=uid(request): raise HTTPException(404,'记录不存在。')
        for sid in dict.fromkeys(ids): await delete_scan(sid,request)
        return {'deleted':len(set(ids))}
