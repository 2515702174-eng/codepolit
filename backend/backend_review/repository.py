import hashlib
import json
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from .catalog import RULESET_VERSION, catalog
from .adapters import read_contract
from .static_rules import contract_snapshot

ACTIVE = ('queued','running')


def now():return datetime.now(timezone.utc).isoformat()


def coverage(results,planned=1):
    counts={k:sum(r['outcome']==v for r in results) for k,v in
            [('passed','pass'),('failed','fail'),('inconclusive','inconclusive'),('notTested','not_tested'),('errors','error')]}
    decided=counts['passed']+counts['failed']
    applicable=len(results)-counts['notTested']
    unknown=max(0,planned-len(results))+counts['notTested']
    return dict(planned=planned,applicable=applicable,**counts,applicabilityUnknown=unknown,
                applicabilityUnknownReason='待执行或缺少材料，适用性尚未确定' if unknown else None,
                ratio=decided/planned if decided else None)


class ReviewRepository:
    def __init__(self,repo,settings):self.repo=repo;self.settings=settings

    def initialize(self):
        with self.repo.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS backend_review_migrations(version INTEGER PRIMARY KEY)')
            db.execute('CREATE TABLE IF NOT EXISTS backend_reviews(id TEXT PRIMARY KEY,owner TEXT NOT NULL,project TEXT NOT NULL,created TEXT NOT NULL,status TEXT NOT NULL,body TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS backend_review_materials(task TEXT PRIMARY KEY,body TEXT NOT NULL,expires TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS backend_review_idempotency(owner TEXT NOT NULL,key TEXT NOT NULL,digest TEXT NOT NULL,task TEXT NOT NULL,PRIMARY KEY(owner,key))')
            db.execute('CREATE TABLE IF NOT EXISTS backend_review_events(id INTEGER PRIMARY KEY,task TEXT NOT NULL,created TEXT NOT NULL,body TEXT NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS backend_reviews_owner ON backend_reviews(owner,id)')
            db.execute('INSERT OR IGNORE INTO backend_review_migrations VALUES(1)')
            rows=db.execute("SELECT id,body FROM backend_reviews WHERE status IN ('queued','running')").fetchall()
            for tid,raw in rows:
                body=json.loads(raw);body.update(status='failed',stage='finished',reasonCode='service_restarted',isFinal=True)
                self._write(db,body)
            db.execute('DELETE FROM backend_review_materials WHERE expires<?',(now(),))

    def _write(self,db,body):
        body['updatedAt']=now()
        db.execute('UPDATE backend_reviews SET status=?,body=? WHERE id=?',(body['status'],json.dumps(body,ensure_ascii=False),body['taskId']))
        event={k:body.get(k) for k in ('taskId','requestId','stage','status','reasonCode')}
        event['outcome']=[result['outcome'] for result in body['results']]
        db.execute('INSERT INTO backend_review_events(task,created,body) VALUES(?,?,?)',(body['taskId'],now(),json.dumps(event)))

    def create(self,body,owner,key,request_id):
        raw=json.dumps(body.model_dump(by_alias=True),sort_keys=True,ensure_ascii=False,separators=(',',':'))
        digest=hashlib.sha256(raw.encode()).hexdigest()
        parsed=read_contract(body.openapi) if body.openapi is not None else dict(referenceCount=0,limitations=['本次只审查提交材料，运行安全尚未验证。','未提供 OpenAPI，接口清单、结构读取和工作流接口对照未执行。'])
        snapshot={'openapi':contract_snapshot(body.openapi) if body.openapi is not None else None, 'materials':body.materials.model_dump(), 'limitations':parsed['limitations'],
                  'referenceCount':parsed['referenceCount']}
        with self.repo.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute('SELECT digest,task FROM backend_review_idempotency WHERE owner=? AND key=?',(owner,key)).fetchone()
            if prior:
                original=json.loads(db.execute('SELECT body FROM backend_reviews WHERE id=?',(prior[1],)).fetchone()[0])
                accepted={digest}
                # Defaulted group/material fields added in 0.3 must not turn an
                # unchanged pre-upgrade retry into a conflicting request. Only
                # apply old canonical forms to tasks created by those versions.
                if original.get('rulesetVersion') in ('0.1.0','0.2.0') and body.review_group=='API_SECURITY':
                    from .catalog import STATIC_RULES
                    a_keys={r['materialKey'] for r in STATIC_RULES}
                    values=body.materials.model_dump()
                    if not any(value for key,value in values.items() if key not in a_keys):
                        legacy=body.model_dump(by_alias=True)
                        legacy.pop('reviewGroup',None)
                        legacy['materials']={key:values[key] for key in a_keys}
                        if original['rulesetVersion']=='0.1.0':
                            if any(legacy['materials'].values()):legacy=None
                            else:legacy.pop('materials')
                        if legacy is not None:
                            accepted.add(hashlib.sha256(json.dumps(legacy,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest())
                if prior[0] not in accepted:raise HTTPException(409,'idempotency_conflict')
                return original
            project=db.execute('SELECT body FROM projects WHERE id=? AND owner=?',(body.project_id,owner)).fetchone()
            if not project:raise HTTPException(404,'project_not_found')
            if json.loads(project[0])['status']!='active':raise HTTPException(409,'project_archived')
            count=db.execute("SELECT count(*) FROM backend_reviews WHERE status IN ('queued','running')").fetchone()[0]
            if count>=self.settings.max_queued_tasks+1:raise HTTPException(429,'queue_full')
            task=dict(taskId=uuid4().hex,projectId=body.project_id,reviewGroup=body.review_group,inputMode='contract',status='queued',stage='queued',
                      createdAt=now(),requestId=request_id,reasonCode=None,isFinal=False,schemaVersion='1.2',
                      rulesetVersion=RULESET_VERSION,fixtureVersion=None,checks=body.checks,results=[],findings=[],
                      operations=[],limitations=['本次只审查提交材料，运行安全尚未验证。'],coverage=coverage([],len(body.checks)),
                      uncoveredDomains=[dict(**d,reason='运行安全未验证；静态结果仅覆盖所选检查与材料') for d in catalog()['domains']])
            db.execute('INSERT INTO backend_reviews VALUES(?,?,?,?,?,?)',(task['taskId'],owner,body.project_id,task['createdAt'],'queued',json.dumps(task)))
            expires=(datetime.now(timezone.utc)+timedelta(days=self.settings.retention_days)).isoformat()
            # Persist only the structural snapshot needed by this reader. Never
            # retain supplied examples, security schemes, server URLs or notes.
            db.execute('INSERT INTO backend_review_materials VALUES(?,?,?)',(task['taskId'],json.dumps(snapshot),expires))
            db.execute('INSERT INTO backend_review_idempotency VALUES(?,?,?,?)',(owner,key,digest,task['taskId']))
            self._write(db,task)
            return task

    def get(self,tid,owner):
        with self.repo.connect() as db:row=db.execute('SELECT body FROM backend_reviews WHERE id=? AND owner=?',(tid,owner)).fetchone()
        if not row:raise HTTPException(404,'task_not_found')
        return json.loads(row[0])

    def transition(self,tid,allowed,**changes):
        with self.repo.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT body,status FROM backend_reviews WHERE id=?',(tid,)).fetchone()
            if not row or row[1] not in allowed:return None
            body=json.loads(row[0]);body.update(changes);self._write(db,body);return body

    def claim(self):
        with self.repo.connect() as db:row=db.execute("SELECT id FROM backend_reviews WHERE status='queued' ORDER BY created,id LIMIT 1").fetchone()
        return self.transition(row[0],('queued',),status='running',stage='reading') if row else None

    def material(self,tid):
        with self.repo.connect() as db:
            db.execute('DELETE FROM backend_review_materials WHERE expires<?',(now(),))
            row=db.execute('SELECT body FROM backend_review_materials WHERE task=?',(tid,)).fetchone()
        return json.loads(row[0]) if row else None

    def history(self,owner,project,cursor,limit,group=None):
        with self.repo.connect() as db:
            boundary=None
            if cursor:
                row=db.execute('SELECT created FROM backend_reviews WHERE id=? AND owner=?',(cursor,owner)).fetchone()
                if not row:raise HTTPException(422,'invalid_cursor')
                boundary=row[0]
            rows=db.execute("SELECT id,body FROM backend_reviews WHERE owner=? AND (? IS NULL OR project=?) AND (? IS NULL OR COALESCE(json_extract(body,'$.reviewGroup'),'API_SECURITY')=?) AND (? IS NULL OR (created,id)<(?,?)) ORDER BY created DESC,id DESC LIMIT ?",
                            (owner,project,project,group,group,boundary,boundary,cursor,limit+1)).fetchall()
        return dict(items=[json.loads(r[1]) for r in rows[:limit]],nextCursor=rows[limit-1][0] if len(rows)>limit else None)
