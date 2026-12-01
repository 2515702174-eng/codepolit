import json
import re
from uuid import uuid4
from fastapi import Request, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from .models import ReviewInput
from .adapters import read_contract
from .catalog import catalog


def install(app):
    # Stable errors are confined to this namespace; validation never echoes materials.
    @app.middleware('http')
    async def review_errors(request:Request,call_next):
        if not request.url.path.startswith(('/api/backend-reviews','/api/backend-review-rules')):return await call_next(request)
        request.state.review_request_id=uuid4().hex
        response=await call_next(request)
        if response.status_code>=400:
            chunks=[chunk async for chunk in response.body_iterator]
            try:detail=json.loads(b''.join(chunks)).get('detail','request_failed')
            except (ValueError,TypeError):detail='request_failed'
            code=detail if isinstance(detail,str) and re.fullmatch('[a-z_]+',detail) else 'request_rejected'
            response=JSONResponse(dict(detail=code,errorCode=code,requestId=request.state.review_request_id),status_code=response.status_code)
        response.headers['X-Request-ID']=request.state.review_request_id
        return response

    def repo():return app.state.backend_review_repository
    def owner(request):return request.state.user['id']

    @app.get('/api/backend-review-rules')
    def rules():return catalog()

    @app.post('/api/backend-reviews',status_code=202)
    async def create(request:Request):
        key=request.headers.get('Idempotency-Key','')
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}',key):raise HTTPException(422,'invalid_idempotency_key')
        raw=bytearray()
        async for chunk in request.stream():
            if len(raw)+len(chunk)>repo().settings.max_input_bytes:raise HTTPException(422,'input_too_large')
            raw.extend(chunk)
        try:
            body=ReviewInput.model_validate_json(raw)
            if body.openapi is not None:read_contract(body.openapi)
        except (ValidationError,ValueError,RecursionError):raise HTTPException(422,'invalid_contract_input')
        task=repo().create(body,owner(request),key,request.state.review_request_id)
        app.state.backend_review_manager.wake.set()
        return task

    @app.get('/api/backend-reviews')
    def history(request:Request,projectId:str|None=None,cursor:str|None=Query(None,pattern='^[a-f0-9]{32}$'),limit:int=Query(20,ge=1,le=100),reviewGroup:str|None=Query(None,pattern='^(API_SECURITY|DATA_RELIABILITY)$')):
        if projectId:
            from ..projects import ProjectRepository
            ProjectRepository(app.state.repo).get(projectId,owner(request))
        return repo().history(owner(request),projectId,cursor,limit,reviewGroup)

    @app.get('/api/backend-reviews/{task_id}')
    @app.get('/api/backend-reviews/{task_id}/report')
    def get(task_id:str,request:Request):return repo().get(task_id,owner(request))

    @app.post('/api/backend-reviews/{task_id}/cancel')
    def cancel(task_id:str,request:Request):
        repo().get(task_id,owner(request))
        repo().transition(task_id,('queued','running'),status='cancelled',stage='finished',reasonCode='user_cancelled',isFinal=True)
        return repo().get(task_id,owner(request))
