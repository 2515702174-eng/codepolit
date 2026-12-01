import os
import asyncio
import json
import re
from contextlib import asynccontextmanager, suppress
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, ConfigDict, field_validator

from .config import ROOT, DATA, VIEWPORTS, CHECKS, DEFAULT_CHECKS, UPLOAD_LIMITS, HTML_IMPORT
from .scanner import ScanManager, public_scan, active_findings
from .security import normalize_url, resolve_public, UnsafeURL
from .storage import Repository
from . import auth
from .uploads import save_upload
from .html_import import ImportRejected, cleanup_imports, remove_import, save_import
from .multipart import MultipartError, RequestTooLarge, parse_form
from starlette.concurrency import run_in_threadpool



class Credentials(BaseModel):
    username: str = Field(min_length=3,max_length=254)
    password: str = Field(min_length=6,max_length=12)

    @field_validator('password')
    @classmethod
    def password_strength(cls,value):
        if not (re.search(r'[A-Z]',value) and re.search(r'[a-z]',value) and re.search(r'\d',value)):
            raise ValueError('密码需为 6–12 位，且同时包含大写字母、小写字母和数字。')
        return value


class ScanInput(BaseModel):
    projectId: str | None = Field(default=None, max_length=32)
    name: str = Field(default='', max_length=120)
    model_config = ConfigDict(extra='forbid')
    url: str = Field(min_length=1,max_length=2048)
    viewports: list[str] = Field(default_factory=lambda:['desktop-1440','mobile-390'],min_length=1,max_length=5)
    checks: list[str] = Field(default_factory=lambda:list(DEFAULT_CHECKS),min_length=1,max_length=len(CHECKS))

    @field_validator('viewports')
    @classmethod
    def valid_viewports(cls,value):
        if any(v not in VIEWPORTS for v in value) or len(set(value))!=len(value):
            raise ValueError('视口必须为支持的唯一选项。')
        return value

    @field_validator('checks')
    @classmethod
    def valid_checks(cls,value):
        if any(v not in CHECKS for v in value) or len(set(value))!=len(value):
            raise ValueError('检查项必须为支持的唯一选项。')
        return value


def _option_list(raw: str, allowed, limit: int, label: str) -> list[str]:
    """Parse a JSON array or comma-separated multipart field and validate it."""
    raw = (raw or '').strip()
    if not raw:
        return []
    try:
        value = json.loads(raw)
    except ValueError:
        value = [part.strip() for part in raw.split(',') if part.strip()]
    if not isinstance(value, list) or not value or len(value) > limit:
        raise ValueError(f'{label}格式无效。')
    if any(not isinstance(item, str) or item not in allowed for item in value):
        raise ValueError(f'{label}包含不支持的选项。')
    if len(set(value)) != len(value):
        raise ValueError(f'{label}存在重复选项。')
    return value



def create_app(data_dir=DATA, allow_loopback=None):
    allow_loopback = os.environ.get('CODEPILOT_ALLOW_LOOPBACK')=='1' if allow_loopback is None else allow_loopback

    @asynccontextmanager
    async def lifespan(app):
        app.state.repo = Repository(data_dir)
        auth.initialize(app.state.repo)
        from .backend_review.config import Settings
        from .backend_review.repository import ReviewRepository
        from .backend_review.manager import ReviewManager
        app.state.backend_review_repository = ReviewRepository(app.state.repo, Settings.load())
        app.state.backend_review_manager = ReviewManager(app.state.backend_review_repository)
        await app.state.backend_review_manager.start()
        app.state.manager = ScanManager(app.state.repo,allow_loopback)
        # Expired/orphaned imports are cleaned at startup and then periodically.
        app.state.cleanup_task = None
        try:
            await app.state.manager.start()
            try:
                await run_in_threadpool(cleanup_imports, app.state.repo)
            except Exception:
                pass
            app.state.cleanup_task = asyncio.create_task(_periodic_cleanup(app.state.repo))
            yield
        finally:
            if app.state.cleanup_task is not None:
                app.state.cleanup_task.cancel()
                with suppress(asyncio.CancelledError):
                    await app.state.cleanup_task
            await app.state.manager.close()
            await app.state.backend_review_manager.close()

    async def _periodic_cleanup(repo):
        # Keeping the original HTML for the retention window is all the import
        # store needs; cleanup never touches reports, screenshots or other tools.
        while True:
            await asyncio.sleep(3600)
            try:
                await run_in_threadpool(cleanup_imports, repo)
            except Exception:
                continue

    upload_slot = asyncio.Semaphore(1)
    html_slot = asyncio.Semaphore(HTML_IMPORT['maxConcurrent'])
    app = FastAPI(title='CodePilot Layout Inspector',version='0.2.0',lifespan=lifespan,docs_url=None,redoc_url=None)
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','[::1]','testserver'])

    @app.middleware('http')
    async def local_boundary(request:Request,call_next):
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin = request.headers.get('origin')
            expected = f'{request.url.scheme}://{request.headers.get("host","")}'
            if request.headers.get('x-codepilot')!='layout-inspector' or (origin and origin != expected):
                return JSONResponse({'detail':'请从本地工作台发起操作。'},status_code=403)
        request.state.user = auth.authenticate(app.state.repo,request.cookies.get(auth.COOKIE))
        if request.url.path.startswith('/api/') and request.url.path not in (
                '/api/health','/api/auth/login','/api/auth/register') and not request.state.user:
            return JSONResponse({'detail':'请先登录。'},status_code=401)
        response = await call_next(request)
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Cache-Control']='no-store'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        return response

    def get_scan(scan_id, request):
        if not re.fullmatch(r'[a-f0-9]{32}',scan_id):
            raise HTTPException(404,'扫描任务不存在。')
        scan = app.state.repo.get(scan_id)
        if not scan or scan.get('ownerId') != request.state.user['id']:
            raise HTTPException(404,'扫描任务不存在。')
        return scan

    @app.post('/api/auth/{action}')
    def account_action(action:str, body:Credentials, request:Request):
        if action not in ('register','login'):
            raise HTTPException(404)
        identity=body.username.lower().strip()
        if action=='register' and '@' in identity:
            from .user_center import valid_email
            valid_email(identity)
        elif action=='register' and not re.fullmatch(r'[A-Za-z0-9_\u4e00-\u9fa5]{3,32}',identity):
            raise HTTPException(422,'用户名格式无效。')
        token = auth.sign_in(app.state.repo,body.username.lower(),body.password,
                             action=='register',request.client.host)
        response = JSONResponse(auth.authenticate(app.state.repo,token))
        response.set_cookie(auth.COOKIE,token,httponly=True,samesite='strict',
                            secure=request.url.scheme=='https',max_age=auth.TTL,path='/')
        return response

    @app.get('/api/auth/me')
    def me(request:Request):
        return request.state.user

    @app.post('/api/logout')
    def logout(request:Request):
        import hashlib
        token=request.cookies.get(auth.COOKIE,'')
        with app.state.repo.connect() as db:
            db.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))
        response=JSONResponse({'ok':True})
        response.delete_cookie(auth.COOKIE,path='/')
        return response

    @app.get('/api/health')
    def health():
        return {'status':'ok','mode':'real','version':'0.2.0','allowLoopback':allow_loopback}

    @app.post('/api/scans',status_code=202)
    async def create_scan(body:ScanInput, request:Request):
        try:
            url = normalize_url(body.url.strip(),allow_loopback)
            p = urlsplit(url)
            await resolve_public(p.hostname,p.port or (443 if p.scheme=='https' else 80),allow_loopback)
            if body.projectId:
                from .projects import ProjectRepository
                project=ProjectRepository(app.state.repo).get(body.projectId,request.state.user['id'])
                if project['status']!='active': raise HTTPException(409,'归档项目不能创建扫描。')
            return app.state.manager.create(url,body.viewports,body.checks,body.name,request.state.user['id'],body.projectId)
        except UnsafeURL as exc:
            raise HTTPException(422,str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(429,str(exc)) from exc

    @app.get('/api/upload-limits')
    def upload_limits():
        return UPLOAD_LIMITS

    @app.post('/api/screenshot-uploads', status_code=201)
    async def upload(request:Request, filename:str):
        if not filename or len(filename) > 255:
            raise HTTPException(422, '文件名长度无效。')
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > UPLOAD_LIMITS['maxBytes']:
                raise HTTPException(413, '图片大小不能超过 10 MiB。')
            raw.extend(chunk)
        try:
            async with upload_slot:
                scan = await run_in_threadpool(save_upload, app.state.repo, bytes(raw), filename,
                                               request.headers.get('content-type', ''), request.state.user['id'])
            return public_scan(scan)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(500, '图片保存失败，请重试。') from exc

    @app.post('/api/html-scans', status_code=202)
    async def create_html_scan(request:Request):
        """Upload exactly one static HTML document and queue a real review.

        Guards, in order: request source + login (middleware/ownership), content
        type, a hard cap on the number of bytes actually received (Content-Length
        is only an early hint), single-file form shape, then content validation.
        """
        declared = request.headers.get('content-length')
        if declared and declared.isdigit() and int(declared) > HTML_IMPORT['maxRequestBytes']:
            raise HTTPException(413, '上传内容超过 6 MiB 上限。')
        if not request.headers.get('content-type', '').lower().startswith('multipart/form-data'):
            raise HTTPException(422, '请使用 multipart/form-data 上传 HTML 文件。')

        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > HTML_IMPORT['maxRequestBytes']:
                raise HTTPException(413, '上传内容超过 6 MiB 上限。')
            body.extend(chunk)
        try:
            form = parse_form(request.headers.get('content-type', ''), bytes(body),
                              allowed_fields={'name', 'viewports', 'checks'},
                              max_files=HTML_IMPORT['maxFiles'])
        except RequestTooLarge as exc:
            raise HTTPException(413, str(exc)) from exc
        except MultipartError as exc:
            raise HTTPException(422, str(exc)) from exc

        fields = form['fields']
        name = (fields.get('name') or '').strip()
        if len(name) > 120:
            raise HTTPException(422, '任务名称不能超过 120 个字符。')
        try:
            viewports = _option_list(fields.get('viewports'), VIEWPORTS, 5, '视口')
            checks = _option_list(fields.get('checks'), CHECKS, len(CHECKS), '检查项')
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        viewports = viewports or ['desktop-1440', 'mobile-390']
        checks = checks or list(DEFAULT_CHECKS)

        uploaded = form['file']
        if len(uploaded['content']) > HTML_IMPORT['maxBytes']:
            raise HTTPException(413, 'HTML 文件不能超过 5 MiB。')

        async with html_slot:
            try:
                record = await run_in_threadpool(save_import, data_dir, uploaded['content'],
                                                 uploaded['filename'], uploaded['content_type'])
            except ImportRejected as exc:
                raise HTTPException(422, str(exc)) from exc
            except Exception as exc:
                raise HTTPException(500, 'HTML 文件保存失败，请重试。') from exc
            try:
                scan = app.state.manager.create_html(record, viewports, checks, name,
                                                     request.state.user['id'])
            except ValueError as exc:
                await run_in_threadpool(remove_import, data_dir, record['importId'])
                raise HTTPException(429, str(exc)) from exc
            except Exception as exc:
                await run_in_threadpool(remove_import, data_dir, record['importId'])
                raise HTTPException(500, '审查任务创建失败，请重试。') from exc
        return scan

    @app.get('/api/scans/{scan_id}/image')
    def uploaded_image(scan_id:str, request:Request):
        scan = get_scan(scan_id, request)
        path = data_dir / scan_id / 'image.png'
        if scan.get('inputSource') != 'screenshot-upload' or not path.is_file():
            raise HTTPException(404, '图片不存在。')
        return FileResponse(path, media_type='image/png')

    @app.get('/api/scans/{scan_id}')
    def scan_status(scan_id:str, request:Request):
        return public_scan(get_scan(scan_id,request))

    @app.post('/api/scans/{scan_id}/cancel')
    async def cancel_scan(scan_id:str, request:Request):
        scan = get_scan(scan_id,request)
        if scan.get('inputSource') == 'screenshot-upload':
            return public_scan(scan)
        return await app.state.manager.cancel(scan_id)

    @app.get('/api/scans/{scan_id}/report')
    def report(scan_id:str, request:Request):
        scan = get_scan(scan_id,request)
        return {'scan':public_scan(scan),'findings':active_findings(scan),
                'ruleFindings':scan.get('findings', []),
                'rawRuleHits':scan.get('rawRuleHits', [])}

    @app.get('/api/scans/{scan_id}/screenshots/{filename}')
    def screenshot(scan_id:str,filename:str, request:Request):
        scan = get_scan(scan_id,request)
        if not re.fullmatch(r'(desktop-(1440|1280|1024)|mobile-(390|375))-(?:[0-9]|[12][0-9])\.png',filename):
            raise HTTPException(404,'截图不存在。')
        expected = f'/api/scans/{scan_id}/screenshots/{filename}'
        path = data_dir / scan_id / filename
        if expected not in [s['url'] for s in scan.get('screenshots',[])] or not path.is_file():
            raise HTTPException(404,'截图不存在。')
        return FileResponse(path,media_type='image/png')

    @app.get('/api/history')
    def history(request:Request):
        return {'items':[public_scan(s) for s in app.state.repo.history(request.state.user['id'])]}

    @app.get('/api/scans/{scan_id}/samples/{filename}')
    def sampling_artifact(scan_id:str, filename:str, request:Request):
        scan = get_scan(scan_id, request)
        if not re.fullmatch(r'(desktop-(1440|1280|1024)|mobile-(390|375))-(?:[0-9]|[12][0-9])-light\.json', filename):
            raise HTTPException(404, '采样记录不存在。')
        if filename not in {a['filename'] for a in scan.get('samplingArtifacts', [])}:
            raise HTTPException(404, '采样记录不存在。')
        path = data_dir / scan_id / filename
        if not path.is_file():
            raise HTTPException(404, '采样记录不存在。')
        return FileResponse(path, media_type='application/json')

    @app.delete('/api/scans/{scan_id}')
    async def delete_scan(scan_id:str, request:Request):
        scan = get_scan(scan_id,request)
        # Cancel and wait for the scan to stop before removing evidence, so the
        # scanner can never write into a directory being deleted.
        if scan.get('inputSource') != 'screenshot-upload':
            await app.state.manager.cancel(scan_id)
            scan = app.state.repo.get(scan_id) or scan
        import_id = scan.get('importId') if scan.get('inputSource') == 'html-upload' else None
        app.state.repo.delete(scan_id)
        if import_id:
            try:
                await run_in_threadpool(remove_import, data_dir, import_id)
            except (ImportRejected, OSError):
                # The record is gone; a leftover file is removed by the periodic
                # cleanup as an orphan instead of failing the delete request.
                pass
        return {'deleted':scan_id}

    from .projects import install as install_projects
    install_projects(app,allow_loopback)

    from .user_center import install
    install(app, delete_scan)

    from .backend_review.routes import install as install_backend_review
    install_backend_review(app)

    # Keep API routes before the existing frontend mount; no frontend framework change.
    app.mount('/',StaticFiles(directory=ROOT/'frontend',html=True),name='frontend')
    return app


app = create_app()
