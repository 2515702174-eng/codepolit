"""Project persistence and account-owned workspace API."""
import json
import sqlite3
from uuid import uuid4
from datetime import datetime, timezone
from fastapi import HTTPException, Request, Query
from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
from .config import VIEWPORTS
from .security import normalize_url, UnsafeURL
from .scanner import active_findings, public_scan


def now(): return datetime.now(timezone.utc).isoformat()


class ProjectInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    name: str=Field(min_length=1,max_length=80)
    url: str=Field(default='',max_length=2048)
    kind: Literal['website','materials']='website'
    description: str=Field(default='',max_length=1000)
    icon: str=Field(default='',max_length=2)
    technology: str=Field(default='',max_length=120)
    tags: list[str]=Field(default_factory=list,max_length=12)
    viewports: list[str]=Field(default_factory=lambda:['desktop-1440','mobile-390'],min_length=1,max_length=5)
    status: str='active'

    @field_validator('name')
    @classmethod
    def name_nonempty(cls,v):
        if not v.strip(): raise ValueError('项目名称不能为空。')
        return v.strip()

    @field_validator('tags')
    @classmethod
    def valid_tags(cls,v):
        if any(not t.strip() or len(t)>30 for t in v):raise ValueError('标签须为 1–30 字。')
        return list(dict.fromkeys(t.strip() for t in v))

    @field_validator('viewports')
    @classmethod
    def valid_viewports(cls,v):
        if any(i not in VIEWPORTS for i in v) or len(set(v))!=len(v):raise ValueError('视口无效。')
        return v

    @field_validator('status')
    @classmethod
    def valid_status(cls,v):
        if v not in ('active','archived'):raise ValueError('项目状态无效。')
        return v


class ProjectRepository:
    def __init__(self,repo):self.repo=repo

    def get(self,pid,owner):
        with self.repo.connect() as db:row=db.execute('SELECT body FROM projects WHERE id=? AND owner=?',(pid,owner)).fetchone()
        if not row:raise HTTPException(404,'项目不存在。')
        return json.loads(row[0])

    def save(self,body,owner,pid=None):
        previous=self.get(pid,owner) if pid else None
        project=dict(body.model_dump(),id=pid or uuid4().hex,ownerId=owner,createdAt=previous['createdAt'] if previous else now(),updatedAt=now())
        # The unique storage key is internal. A material-only project exposes an
        # empty URL, never a fabricated deployment address.
        db_url=body.url or 'material:'+project['id']
        try:
            with self.repo.connect() as db:
                # A normalized URL is unique per account, including archived projects.
                duplicate=db.execute('SELECT id FROM projects WHERE owner=? AND url=? AND id<>?',(owner,db_url,project['id'])).fetchone()
                if duplicate:raise HTTPException(409,'此网址已有项目，请打开现有项目或修改网址。')
                if previous:
                    changed=db.execute('UPDATE projects SET url=?,body=? WHERE id=? AND owner=?',(db_url,json.dumps(project,ensure_ascii=False),pid,owner)).rowcount
                    if not changed:raise HTTPException(404,'项目不存在。')
                else:db.execute('INSERT INTO projects VALUES(?,?,?,?)',(project['id'],owner,db_url,json.dumps(project,ensure_ascii=False)))
        except sqlite3.IntegrityError:raise HTTPException(409,'此网址已有项目。')
        project.pop('ownerId',None)
        return project

    def scans(self,pid,owner):
        self.get(pid,owner)
        with self.repo.connect() as db:
            rows=db.execute("SELECT body FROM scans WHERE json_extract(body,'$.projectId')=? AND json_extract(body,'$.ownerId')=? ORDER BY created DESC,id DESC",(pid,owner)).fetchall()
        return [json.loads(r[0]) for r in rows]

    def delete(self,pid,owner):
        self.get(pid,owner)
        with self.repo.connect() as db:
            # Keep all evidence/history; detach the project only. Repository.save
            # also sanitizes in-flight scans after a project has been removed.
            db.execute("UPDATE scans SET body=json_set(body,'$.projectId',NULL) WHERE json_extract(body,'$.projectId')=? AND json_extract(body,'$.ownerId')=?",(pid,owner))
            db.execute('DELETE FROM projects WHERE id=? AND owner=?',(pid,owner))


def issues(scans):
    result=[]
    for s in scans:
        for index,f in enumerate(active_findings(s)):
            result.append(dict(id=f.get('id') or str(index),scanId=s['id'],title=f.get('title') or f.get('ruleId') or '未命名问题',severity=f.get('severity','unknown'),type=f.get('type') or f.get('ruleId') or 'unknown',status=f.get('status','open'),createdAt=s['createdAt'],selector=f.get('selector'),viewport=f.get('viewport')))
    return result


def summary(scans):
    found=issues(scans);opened=[f for f in found if f['status'] not in ('resolved','fixed','dismissed')]
    return dict(totalScans=len(scans),openIssues=len(opened),criticalIssues=sum(f['severity']=='critical' for f in opened),resolvedIssues=sum(f['status'] in ('resolved','fixed') for f in found),lastScanAt=scans[0]['createdAt'] if scans else None,lastScanStatus=scans[0]['status'] if scans else None)


def install(app,allow_loopback):
    def repository():return ProjectRepository(app.state.repo)
    def owner(request):return request.state.user['id']
    def validate(body):
        if not body.url.strip() and body.kind=='materials':
            body.url=''
            return body
        try:body.url=normalize_url(body.url.strip(),allow_loopback)
        except UnsafeURL as e:raise HTTPException(422,str(e))
        return body
    def public(p):return {k:v for k,v in p.items() if k!='ownerId'}

    @app.get('/api/projects')
    def list_projects(request:Request,q:str=Query('',max_length=80),status:str=Query('',pattern='^(|active|archived)$'),sort:str=Query('created',pattern='^(created|lastScan)$')):
        r=repository()
        with app.state.repo.connect() as db:rows=db.execute('SELECT body FROM projects WHERE owner=?',(owner(request),)).fetchall()
        all_items=[]
        for row in rows:
            p=public(json.loads(row[0]));p.update(summary(r.scans(p['id'],owner(request))));all_items.append(p)
        stats=dict(totalProjects=len(all_items),activeProjects=sum(p['status']=='active' for p in all_items),totalScans=sum(p['totalScans'] for p in all_items),openIssues=sum(p['openIssues'] for p in all_items))
        items=[p for p in all_items if q.casefold() in p['name'].casefold() and (not status or p['status']==status)]
        items.sort(key=lambda p:(p.get('lastScanAt') or '' if sort=='lastScan' else p['createdAt'],p['id']),reverse=True)
        return dict(items=items,stats=stats)

    @app.post('/api/projects',status_code=201)
    def create(body:ProjectInput,request:Request):return repository().save(validate(body),owner(request))

    @app.get('/api/projects/{pid}')
    def get(pid:str,request:Request):return public(repository().get(pid,owner(request)))

    @app.patch('/api/projects/{pid}')
    def update(pid:str,body:ProjectInput,request:Request):return repository().save(validate(body),owner(request),pid)

    @app.delete('/api/projects/{pid}')
    def delete(pid:str,request:Request):
        repository().delete(pid,owner(request));return {'deleted':pid,'scansPreserved':True}

    @app.get('/api/projects/{pid}/overview')
    def overview(pid:str,request:Request):
        scans=repository().scans(pid,owner(request))
        trend=[]
        for s in reversed(scans):
            if s['status'] not in ('completed','partial'):continue
            found=issues([s]);trend.append(dict(scanId=s['id'],createdAt=s['createdAt'],status=s['status'],total=len(found),**{level:sum(f['severity']==level for f in found) for level in ('critical','high','medium','low')}))
        return dict(project=public(repository().get(pid,owner(request))),stats=summary(scans),trend=trend,recentScans=[public_scan(s) for s in scans[:5]],recentIssues=issues(scans)[:8],issueCounting='每次扫描的 Finding 分别计数；未做跨扫描去重，未检出不代表已解决。')

    @app.get('/api/projects/{pid}/scans')
    def scans(pid:str,request:Request,page:int=Query(1,ge=1),pageSize:int=Query(20,ge=1,le=100),status:str=Query('',pattern='^(|queued|running|completed|failed|cancelled|partial|timeout)$'),sort:str=Query('desc',pattern='^(asc|desc)$')):
        items=repository().scans(pid,owner(request));items=[s for s in items if not status or s['status']==status]
        if sort=='asc':items.reverse()
        start=(page-1)*pageSize
        return dict(items=[public_scan(s) for s in items[start:start+pageSize]],total=len(items),page=page,pageSize=pageSize)

    @app.get('/api/projects/{pid}/issues')
    def project_issues(pid:str,request:Request,page:int=Query(1,ge=1),pageSize:int=Query(20,ge=1,le=100),severity:str=Query('',max_length=30),type:str=Query('',max_length=120),status:str=Query('',max_length=30),sort:str=Query('desc',pattern='^(asc|desc)$')):
        found=issues(repository().scans(pid,owner(request)));types=sorted({f['type'] for f in found});statuses=sorted({f['status'] for f in found})
        filtered=[f for f in found if (not severity or f['severity']==severity) and (not type or f['type']==type) and (not status or f['status']==status)]
        if sort=='asc':filtered.reverse()
        start=(page-1)*pageSize
        return dict(items=filtered[start:start+pageSize],total=len(filtered),page=page,pageSize=pageSize,types=types,statuses=statuses)
