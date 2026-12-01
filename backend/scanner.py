import asyncio
from copy import deepcopy
import ipaddress
import struct
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.async_api import Error as BrowserError

from .config import VIEWPORTS, TERMINAL, DESIGN_ENTRY_CHECKS
from .axe_review import run_axe, axe_findings
from .chart_summary import chart_summary
from .rules import evaluate, responsive_findings, make_design_finding
from .typography_review import analyze_typography
from .copy_review import analyze_copy
from .finding_manager import build_findings
from .security import normalize_url
from .browser_manager import BrowserManager
from .scan_settings import ScanSettings
from .network_observation import NetworkObservation
from .import_server import ImportDocumentServer
from .html_import import import_dir, KEEP_FILE

SNAPSHOT_JS = Path(__file__).with_name('dom_snapshot.js').read_text(encoding='utf-8')
FULL_SNAPSHOT_JS = Path(__file__).with_name('dom_snapshot_full.js').read_text(encoding='utf-8')
STABILITY_JS = Path(__file__).with_name('page_stability.js').read_text(encoding='utf-8')
SCROLL_JS = Path(__file__).with_name('scroll_observation.js').read_text(encoding='utf-8')
INTERNAL_SCROLL_JS = Path(__file__).with_name('internal_scroll.js').read_text(encoding='utf-8')
OCCLUSION_PROBE_JS = Path(__file__).with_name('occlusion_probe.js').read_text(encoding='utf-8')


def now():
    return datetime.now(timezone.utc).isoformat()


def _elapsed_ms(start):
    """Milliseconds elapsed since a perf_counter() mark, rounded for reports."""
    return round((time.perf_counter() - start) * 1000, 2)


def _container_range(container):
    """Scrollable range of a registered internal container, per axis (px)."""
    horizontal = int(container.get('scrollWidth') or 0) - int(container.get('clientWidth') or 0)
    vertical = int(container.get('scrollHeight') or 0) - int(container.get('clientHeight') or 0)
    return (max(0, horizontal), max(0, vertical))


def _range_grew(container, planned):
    """True when the container's range grew materially after it was planned.

    Lazy content can extend a scroller after the far end was sampled; the caller
    then adds a single middle position, bounded by the same sample/budget caps.
    """
    if not planned:
        return False
    current = _container_range(container)
    return (current[0] >= planned[0] * 1.25 + 8) or (current[1] >= planned[1] * 1.25 + 8)


def _internal_positions(container):
    """Plan internal scroll positions from range/cross-section ratio, not px.

    The container was already observed at its own scroll offset, so that origin
    evidence is reused: only the far end (and a middle point for long ranges) is
    added. A tiny scroller (e.g. 20px inside a 300px box) therefore costs one
    sample instead of three, while long or dual-axis containers still get the
    endpoints plus a middle sample. Dual-axis containers are classified by the
    larger ratio; ``internal_scroll.js`` applies the fraction to both axes.
    """
    range_x = max(0, int(container.get('scrollWidth') or 0) - int(container.get('clientWidth') or 0))
    range_y = max(0, int(container.get('scrollHeight') or 0) - int(container.get('clientHeight') or 0))
    cross_x = max(1, int(container.get('clientWidth') or 0))
    cross_y = max(1, int(container.get('clientHeight') or 0))
    ratio = max(range_x / cross_x if range_x > 0 else 0.0,
                range_y / cross_y if range_y > 0 else 0.0)
    if ratio <= 0:
        return []
    # 起点证据复用：容器被发现时所在的滚动位置已被这份快照覆盖。
    start_covered = (abs(int(container.get('scrollLeft') or 0)) <= 4
                     and abs(int(container.get('scrollTop') or 0)) <= 4)
    if ratio < 0.15:
        return ['end']
    if ratio < 1.0:
        return ([] if start_covered else ['start']) + ['end']
    return (['middle', 'end'] if start_covered else ['start', 'middle', 'end'])


RETIRED_RULE_IDS = {'focus-visibility', 'click-target-size'}


def active_findings(scan):
    """Return the single report/counting view, including for persisted old scans."""
    return [finding for finding in scan.get('managedFindings', scan.get('findings', []))
            if finding.get('ruleId') not in RETIRED_RULE_IDS]


def public_scan(scan):
    # Private runtime keys (internal document URL / token) never leave the process.
    public = {k: v for k, v in scan.items()
              if k not in ('findings', 'rawRuleHits', 'managedFindings') and not k.startswith('_')}
    findings = active_findings(scan)
    public['findingsCount'] = None if scan.get('inputSource') == 'screenshot-upload' else len(findings)
    public['chartSummary'] = chart_summary(scan, findings)
    return public


def make_route_guard(imported, target_url, allow_loopback):
    """Build the per-request read-only/URL-policy guard for one scan.

    Extracted so the security rule is testable without a browser. For imported
    documents only the task-scoped document URL is allowed on loopback; the
    workbench origin and every other internal address stay blocked even when the
    application itself allows loopback.
    """
    async def guard(route):
        try:
            if route.request.method not in ('GET', 'HEAD'):
                raise ValueError('read only')
            requested = route.request.url
            # Inline data:/blob:/about: content never touches the network.
            if requested.startswith(('data:', 'blob:', 'about:')):
                await route.continue_()
                return
            if imported:
                if requested == target_url:
                    await route.continue_()
                    return
                if _is_loopback_url(requested):
                    raise ValueError('import scope')
            normalize_url(requested, allow_loopback)
            await route.continue_()
        except ValueError:
            await route.abort()
    return guard


def _is_loopback_url(url):
    """True for any loopback host (localhost, 127.0.0.0/8, ::1)."""
    try:
        host = urlsplit(url).hostname
    except ValueError:
        return True
    if not host:
        return True
    if host in ('localhost',):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _png_size(head):
    # Read-only header parse: no image library dependency, no pixel decoding.
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n' or head[12:16] != b'IHDR':
        return None
    width, height = struct.unpack('>II', head[16:24])
    return {'width': width, 'height': height}


def png_size(path):
    try:
        with open(path, 'rb') as handle:
            return _png_size(handle.read(24))
    except OSError:
        return None


def merge_viewport_findings(findings):
    """Merge one root cause across viewports without removing primary evidence."""
    rank = {'low': 0, 'medium': 1, 'high': 2}
    merged, index = [], {}
    for finding in findings:
        # Evidence levels are scoped to a viewport. Never lend confirmation from
        # one viewport to a weaker observation at another.
        key = (finding.get('fingerprint'), finding.get('rootCause'), finding.get('reliability'))
        viewport = finding.get('viewport') or {}
        if key not in index:
            finding['affectedViewports'] = [viewport]
            finding.setdefault('evidence', {}).setdefault('perViewport', []).append({
                'viewport': viewport, 'screenshot': finding.get('evidence', {}).get('screenshot'),
                'measured': finding.get('evidence', {}).get('measured'),
                'reliability': finding.get('reliability')})
            index[key] = finding
            merged.append(finding)
            continue
        host = index[key]
        if viewport.get('id') not in {v.get('id') for v in host['affectedViewports']}:
            host['affectedViewports'].append(viewport)
            host['evidence']['perViewport'].append({
                'viewport': viewport, 'screenshot': finding.get('evidence', {}).get('screenshot'),
                'measured': finding.get('evidence', {}).get('measured'),
                'reliability': finding.get('reliability')})
        if rank.get(finding.get('severity'), 0) > rank.get(host.get('severity'), 0):
            host['severity'] = finding['severity']
    return merged


def _record_request_failure(failures, request):
    # Aborts caused by our own read-only guard or by navigation are not resource
    # failures; only real fetch failures should downgrade sampling evidence.
    failure = request.failure or ''
    if 'ERR_ABORTED' in failure or request.method not in ('GET', 'HEAD'):
        return
    failures.append({'url': request.url, 'type': request.resource_type, 'failure': failure})


def _record_http_failure(failures, response):
    if response.status >= 400 and response.request.resource_type in ('image', 'script', 'stylesheet', 'font', 'media'):
        failures.append({'url': response.url, 'type': response.request.resource_type,
                         'status': response.status, 'failure': f'HTTP {response.status}'})


async def accessibility_observation(page):
    """Read-only reduced-motion observation; focus heuristics are intentionally disabled."""
    script = """() => document.getAnimations().filter(a => {
      const t=a.effect && a.effect.getTiming ? a.effect.getTiming() : {};
      return a.playState==='running' && (t.iterations===Infinity || Number(t.duration||0)>=1000);
    }).map(a => {
      const t=a.effect && a.effect.getTiming ? a.effect.getTiming() : {};
      const target=a.effect && a.effect.target;
      const frames=a.effect && a.effect.getKeyframes ? a.effect.getKeyframes() : [];
      const properties=[...new Set(frames.flatMap(f => Object.keys(f)).filter(k =>
        !['offset','easing','composite','computedOffset'].includes(k)))];
      return {target: target ? (target.id ? '#'+target.id : target.tagName.toLowerCase()) : null,
        name:a.animationName||null, duration:Number(t.duration||0), iterations:t.iterations,
        properties:properties.slice(0,12)};
    })"""
    before_details = await page.evaluate(script)
    await page.emulate_media(reduced_motion='reduce')
    await page.wait_for_timeout(120)
    after_details = await page.evaluate(script)
    await page.emulate_media(reduced_motion='no-preference')
    return {'animationsBefore':len(before_details), 'animationsReduced':len(after_details),
            'beforeDetails':before_details, 'afterDetails':after_details,
            'minimumDurationMs':1000}


class ScanManager:
    def __init__(self, repository, allow_loopback=False):
        self.repo = repository
        self.allow_loopback = allow_loopback
        self.tasks = {}
        self.slot = asyncio.Semaphore(1)
        self.settings = ScanSettings.from_env()
        self.browsers = BrowserManager(self.settings, allow_loopback)
        self.imports = ImportDocumentServer()
        # scan_id -> {url, token, origin, document}; never persisted, never public.
        self.import_targets = {}

    async def start(self):
        await self.browsers.start()
        await self.imports.start()

    def create(self, url, viewports, checks, name='', owner_id=None, project_id=None):
        if len(self.tasks) >= 8:
            raise ValueError('任务队列已满，请稍后重试。')
        scan_id = uuid4().hex
        design_checks = set(DESIGN_ENTRY_CHECKS)
        module = 'design' if set(checks).issubset(design_checks) else ('mixed' if set(checks) & design_checks else 'geometry')
        scan = {'id':scan_id, 'name':name.strip() or url.split('/')[2], 'url':url, 'status':'queued',
                'module':module, 'inputSource':'url', 'projectId':project_id,
                'viewports':viewports,'checks':checks,'createdAt':now(),'demo':False,'ownerId':owner_id,
                'findingsCount':0,'fixVerifiedCount':0,'stage':'prepare','progress':0,
                'findings':[],'rawRuleHits':[],'screenshots':[],'coverage':[],'warnings':[]}
        self.repo.save(scan)
        task = asyncio.create_task(self.run(scan))
        self.tasks[scan_id] = task
        task.add_done_callback(lambda _:self.tasks.pop(scan_id,None))
        return public_scan(scan)

    def create_html(self, record, viewports, checks, name='', owner_id=None):
        """Queue a scan for one imported document.

        ``record`` comes from ``html_import.save_import``; the document is served
        by the task-scoped internal origin and the token is revoked when the scan
        reaches a terminal state.
        """
        if len(self.tasks) >= 8:
            raise ValueError('任务队列已满，请稍后重试。')
        scan_id = uuid4().hex
        design_checks = set(DESIGN_ENTRY_CHECKS)
        module = 'design' if set(checks).issubset(design_checks) else ('mixed' if set(checks) & design_checks else 'geometry')
        document = import_dir(self.repo.data, record['importId']) / KEEP_FILE
        published = self.imports.publish(scan_id, document)
        scan = {'id':scan_id, 'name':name.strip() or record['originalFilename'], 'url':'',
                'status':'queued', 'module':module, 'inputSource':'html-upload',
                'importId':record['importId'], 'originalFilename':record['originalFilename'],
                'expiresAt':record.get('expiresAt'), 'retentionDays':record.get('retentionDays'),
                'viewports':viewports, 'checks':checks, 'createdAt':now(), 'demo':False,
                'ownerId':owner_id, 'findingsCount':0, 'fixVerifiedCount':0, 'stage':'prepare',
                'progress':0, 'findings':[], 'rawRuleHits':[], 'screenshots':[], 'coverage':[],
                'warnings':[]}
        self.import_targets[scan_id] = {'url': published['url'], 'token': published['token'],
                                        'origin': published['origin'], 'document': document}
        try:
            self.repo.save(scan)
        except Exception:
            self.imports.revoke(published['token'])
            self.import_targets.pop(scan_id, None)
            raise
        task = asyncio.create_task(self.run(scan))
        self.tasks[scan_id] = task
        task.add_done_callback(lambda _:self.tasks.pop(scan_id,None))
        return public_scan(scan)

    async def cancel(self, scan_id):
        scan = self.repo.get(scan_id)
        if scan['status'] not in TERMINAL:
            task = self.tasks.get(scan_id)
            if task:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
            scan = self.repo.get(scan_id)
            scan.update(status='cancelled',finishedAt=now())
            self.repo.save(scan)
        return public_scan(scan)

    async def close(self):
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        if tasks:
            try:
                async with asyncio.timeout(5):
                    await asyncio.gather(*tasks, return_exceptions=True)
            except TimeoutError:
                # Browser-driver shutdown can stall on Windows. App shutdown must
                # remain bounded; the subprocess is owned by Playwright and exits
                # with its transport.
                pass
        await self.browsers.close()
        await self.imports.stop()

    def update(self, scan, **values):
        scan.update(values)
        timings = scan.get('timings')
        if not isinstance(timings, dict):
            self.repo.save(scan)
            return
        # Persistence is a nested diagnostic; it overlaps the enclosing phase.
        started = time.perf_counter()
        self.repo.save(scan)
        timings['persistMs'] = round(timings.get('persistMs', 0.0) + (time.perf_counter() - started) * 1000, 2)

    async def run(self, scan):
        scan.setdefault('timings', {'strategy': 'current', 'queueMs': None, 'totalMs': None,
                                    'persistMs': 0.0, 'viewports': []})
        scan['timings']['_startTick'] = time.perf_counter()
        started = time.perf_counter()
        terminal_values = None
        try:
            async with self.slot:
                try:
                    created = datetime.fromisoformat(scan['createdAt'])
                    scan['timings']['queueMs'] = round(max(0.0, (datetime.now(timezone.utc) - created).total_seconds() * 1000), 1)
                except (KeyError, TypeError, ValueError):
                    scan['timings']['queueMs'] = None
                scan['timings']['_executionTick'] = time.perf_counter()
                async with asyncio.timeout(90):
                    self.update(scan,status='running',startedAt=now(),progress=5)
                    terminal_values = await self.inspect(scan)
        except asyncio.CancelledError:
            self.update(scan,status='cancelled',finishedAt=now())
        except TimeoutError:
            self.update(scan,status='timeout',failureReason='扫描超过 90 秒总时限；结果只包含此前完成的视口。',finishedAt=now())
        except Exception as exc:
            # Local diagnostics only: full stack goes to data/<id>.error.log, never to the UI.
            try:
                import traceback
                (self.repo.data / (scan['id'] + '.error.log')).write_text(traceback.format_exc(), encoding='utf-8')
            except OSError:
                pass
            # Avoid leaking local paths, browser launch arguments or stack traces to UI.
            detail = '浏览器不可用，请安装 Chromium 或设置 CODEPILOT_BROWSER_CHANNEL=chrome。' if isinstance(exc,BrowserError) else '扫描未完成，请检查目标页面和本地浏览器环境。'
            self.update(scan,status='failed',failureReason=detail,finishedAt=now())
        finally:
            # The internal document credential is task-scoped: revoke it as soon
            # as the scan is terminal, whatever the outcome.
            self.import_targets.pop(scan['id'], None)
            self.imports.revoke_scan(scan['id'])
            scan['timings'].pop('_startTick', None)
            scan['timings']['totalMs'] = round((time.perf_counter() - started) * 1000, 1)
            execution_tick = scan['timings'].pop('_executionTick', None)
            if execution_tick is not None:
                scan['timings']['executionMs'] = _elapsed_ms(execution_tick)
            scan['timings']['durationScope'] = 'totalMs includes semaphore wait; executionMs starts after slot acquisition'
            timings = scan['timings']
            timings.update(timings.get('browserLifecycle', {}))
            # These buckets are disjoint. persistMs and sample stages are nested
            # diagnostics and MUST NOT be added to this partition again.
            buckets = {
                'browserLaunchMs': timings.get('browserLaunchMs'),
                'viewportsMs': round(sum(v.get('viewportMs', 0) for v in timings['viewports']), 2) if timings['viewports'] else None,
                'summaryMs': timings.get('summaryMs'),
                'browserCloseMs': timings.get('browserCloseMs'),
            }
            if 'executionMs' in timings:
                buckets['otherExecutionMs'] = round(timings['executionMs'] - sum(v for v in buckets.values() if v is not None), 2)
                timings['executionBreakdown'] = buckets
            if terminal_values is not None:
                scan.update(terminal_values)
                scan['finishedAt'] = now()
            try:
                self.repo.save(scan)
            except Exception:
                pass

    def _design_review(self, scan, viewport_id, label, design_samples):
        """Run the design reviewers once per viewport on aggregated samples.

        Returns ``(findings, statuses)``. A failure here must never break the
        geometry review: it becomes a warning plus an ``unknown`` status, which
        the report treats as "evidence insufficient", not as "no problem".
        """
        checks = set(scan['checks'])
        want_typography = 'typography-patterns' in checks
        want_copy = 'redundant-copy' in checks
        if not (want_typography or want_copy) or not design_samples:
            return [], {}
        references = [sample for sample in design_samples if sample.get('screenshot')]
        snapshot_ref = {'url': '', 'height': 0}
        last = design_samples[-1]
        screenshot = (references[-1] if references else last).get('screenshot')
        findings, statuses = [], {}
        try:
            if want_typography:
                samples = [{'blocks': s.get('typography') or [], 'collection': s.get('collection') or {},
                            'truncated': s.get('truncated'), 'scrollY': s.get('scrollY')}
                           for s in design_samples]
                result = analyze_typography(samples, viewport_id)
                statuses['typography-patterns'] = result['status']
                for signal in result['signals']:
                    findings.append(make_design_finding(
                        'typography-patterns', scan['id'], snapshot_ref, viewport_id,
                        signal['selectors'][0] if signal['selectors'] else 'html',
                        f'{label}：{signal["summary"]}',
                        signal['summary'],
                        '核对标题层级是否依赖字号/字重之外的线索（缩进、分组、留白）；'
                        '如果多个章节确实共用一套排版，考虑让任务层级在视觉上可区分。',
                        {'signal': signal['kind'], 'measured': signal['measured'],
                         'selectors': signal['selectors'], 'coverage': result['coverage']},
                        screenshot=screenshot,
                        rect=(signal.get('measured') or {}).get('rect')))
            if want_copy:
                samples = [{'blocks': s.get('copyBlocks') or [], 'ctas': s.get('ctaBlocks') or [],
                            'collection': s.get('collection') or {}, 'truncated': s.get('truncated'),
                            'scrollY': s.get('scrollY')}
                           for s in design_samples]
                result = analyze_copy(samples, viewport_id)
                statuses['redundant-copy'] = result['status']
                for signal in result['signals']:
                    findings.append(make_design_finding(
                        'redundant-copy', scan['id'], snapshot_ref, viewport_id,
                        signal['selectors'][0] if signal['selectors'] else 'html',
                        f'{label}：{signal["summary"]}',
                        signal['summary'],
                        '确认这段说明、提示或行动入口是否真的承担了不同任务；'
                        '保留必要的错误反馈、操作后果与可信度说明，合并重复的部分。',
                        {'signal': signal['kind'], 'measured': signal['measured'],
                         'selectors': signal['selectors'], 'evidence': signal.get('evidence'),
                         'coverage': result['coverage']},
                        screenshot=screenshot))
        except Exception as exc:  # 专项失败不阻断传统审查
            for rule_id in (('typography-patterns',) if want_typography else ()) + \
                           (('redundant-copy',) if want_copy else ()):
                statuses[rule_id] = 'unknown'
            scan['warnings'].append(f'{label}：设计专项分析失败（{type(exc).__name__}），'
                                    '相关结论标记为无法判断，不影响布局检查。')
            return [], statuses
        return findings, statuses

    async def inspect(self, scan):
        output = self.repo.data / scan['id']
        output.mkdir(exist_ok=True)
        all_findings, baseline, succeeded = [], [], 0
        seen = set()
        scan.setdefault('rawRuleHits', [])
        imported = scan.get('inputSource') == 'html-upload'
        target_run = self.import_targets.get(scan['id']) or {}
        target_url = target_run.get('url') or scan['url']
        internal_origin = target_run.get('origin', '')
        internal_authority = urlsplit(internal_origin).netloc if internal_origin else ''
        # Imported markup is untrusted: always a dedicated browser process, and
        # only the private document authority is bypassed by its proxy.
        async with self.browsers.lease(target_url, extra_bypass=(internal_authority,) if internal_authority else (),
                                       force_isolated=imported) as (browser, proxy, pw, browser_timings):
            scan['timings']['browserLifecycle'] = browser_timings
            scan['timings'].update(browser_timings)
            blocked_before = proxy.blocked
            try:
                for index, viewport_id in enumerate(scan['viewports']):
                    width,height,label = VIEWPORTS[viewport_id]
                    self.update(scan,stage='viewport',progress=10+int(70*index/len(scan['viewports'])))
                    mobile = viewport_id.startswith('mobile-')
                    device = dict(pw.devices['Pixel 7']) if mobile else {}
                    device.pop('default_browser_type', None)
                    device.update(viewport={'width':width,'height':height},
                                  service_workers='block', accept_downloads=False)
                    # Phase clock for this viewport (benchmark instrumentation only).
                    viewport_clock = time.perf_counter()
                    phase = {'viewport': viewport_id, 'contextMs': None, 'pageMs': None,
                             'navigationMs': None, 'stabilityMs': None, 'samples': [],
                             'viewportMs': None, 'status': 'running', 'failure': None}
                    context = None
                    failed_requests = []
                    http_failures = []
                    try:
                        context = await self.browsers.create_context(browser, **device)
                        phase['contextMs'] = _elapsed_ms(viewport_clock)
                        self.update(scan,stage='context',progress=12+int(70*index/len(scan['viewports'])))
                        guard = make_route_guard(imported, target_url, self.allow_loopback)
                        await context.route('**/*',guard)
                        await context.route_web_socket('**/*', lambda ws:ws.close())
                        self.update(scan,stage='navigation',progress=14+int(70*index/len(scan['viewports'])))
                        page_clock = time.perf_counter()
                        page = await context.new_page()
                        network = NetworkObservation()
                        page.on('request', network.start)
                        page.on('requestfinished', network.finish)
                        page.on('requestfailed', network.finish)
                        await page.expose_function('__codepilotNetworkState', network.state)
                        page.set_default_timeout(8000)
                        await page.add_init_script("window.open = () => null;")
                        await page.add_init_script("""(() => {
                          window.__codepilotLayoutShift = {score:0, sources:[]};
                          try { new PerformanceObserver(list => list.getEntries().forEach(e => {
                            if (!e.hadRecentInput) {
                              window.__codepilotLayoutShift.score += e.value || 0;
                              for (const s of (e.sources || []).slice(0,3)) {
                                const n=s.node; if(n) window.__codepilotLayoutShift.sources.push(n.id ? '#'+n.id : n.tagName.toLowerCase());
                              }
                            }
                          })).observe({type:'layout-shift', buffered:true}); } catch (_) {}
                        })();""")
                        page.on('requestfailed', lambda request: _record_request_failure(failed_requests, request))
                        page.on('response', lambda response: _record_http_failure(http_failures, response))
                        context.on('page', lambda p:asyncio.create_task(p.close()) if p != page else None)
                        phase['pageMs'] = _elapsed_ms(page_clock)
                        navigation_clock = time.perf_counter()
                        response = await page.goto(target_url,wait_until='domcontentloaded',timeout=18000)
                        phase['navigationMs'] = _elapsed_ms(navigation_clock)
                        if response and response.status >= 400:
                            raise ValueError(f'目标 HTTP {response.status}')
                        if response and 'text/html' not in response.headers.get('content-type','').lower() and 'application/xhtml' not in response.headers.get('content-type','').lower():
                            raise ValueError('目标不是 HTML 网页')
                        self.update(scan,stage='stability',progress=17+int(70*index/len(scan['viewports'])))
                        stability_clock = time.perf_counter()
                        readiness = await page.evaluate(STABILITY_JS, {'budget':6000,
                            'minimum':1500 if self.settings.stability_mode == 'legacy' else self.settings.minimum_ms,
                            'mode':self.settings.stability_mode, 'quietMs':self.settings.quiet_ms})
                        phase['stabilityMs'] = _elapsed_ms(stability_clock)
                        await page.add_style_tag(content='html{scroll-behavior:auto!important}')
                        user_agent = await page.evaluate('navigator.userAgent')
                        unknown_rules = set()
                        axe_status = 'unknown'
                        used_positions = set()
                        actual_positions = set()
                        sample_tasks = [{'kind':'root', 'rootIndex':i} for i in range(3)]
                        queued_containers = set()
                        internal_planned = {}
                        lazy_middle = set()
                        internal_started = None
                        phase['internalScrollAttempts'] = []
                        # 设计专项证据按视口累积，采样循环结束后统一分析一次，
                        # 避免每个快照各自分析导致跨章节漏检或重复告警。
                        design_samples = []
                        self.update(scan,stage='layout')
                        for sample, task in enumerate(sample_tasks):
                            internal = task['kind'] == 'internal'
                            if internal:
                                if internal_started is None:
                                    internal_started = time.perf_counter()
                                remaining_ms = self.settings.internal_scroll_budget_ms - _elapsed_ms(internal_started)
                                if remaining_ms <= 0:
                                    attempt = {'viewport':viewport_id, 'sampleId':f'{viewport_id}:{sample}',
                                        'sampled':False, 'coverageStatus':'insufficient', 'skipReason':'internal-scroll-budget-exhausted',
                                        'sampleScope':{'kind':'internal', 'containerId':task['container']['containerId']},
                                        'rules':{rule:'unknown' for rule in statuses}}
                                    scan['coverage'].append(attempt)
                                    phase['internalScrollAttempts'].append(attempt)
                                    continue
                            # Recompute the scroll target from the current document height so
                            # lazily grown pages still get a real bottom sample.
                            doc_height = await page.evaluate('Math.max(document.documentElement.scrollHeight,document.body.scrollHeight)')
                            candidates = [0, min(max(0,(doc_height-height)//2),5000), min(max(0,doc_height-height),10000)]
                            y = task['container']['rootScrollY'] if internal else candidates[task['rootIndex']]
                            if not internal and y in used_positions:
                                continue
                            if not internal:
                                used_positions.add(y)
                            sample_clock = time.perf_counter()
                            sample_phase = {'scrollY': None, 'readyMs': None, 'snapshotMs': None,
                                            'screenshotMs': None, 'rulesMs': None, 'totalMs': None}
                            # window.scrollTo is unreliable on some mobile-emulation
                            # pages; also sync the root scroller and observe the result.
                            scroll_clock = time.perf_counter()
                            if internal:
                                scroll = await page.evaluate(INTERNAL_SCROLL_JS, {'container':task['container'], 'position':task['position']})
                                if scroll['scrollSucceeded']:
                                    observed = await page.evaluate(SCROLL_JS, scroll['actualScrollY'])
                                    scroll['internalScrollContainers'] = observed['internalScrollContainers']
                            else:
                                scroll = await page.evaluate(SCROLL_JS, y)
                                scroll['sampleScope'] = {'kind':'root'}
                            for container in scroll['internalScrollContainers']:
                                ref = container['containerId']
                                if ref in queued_containers:
                                    # Lazy content can extend the range after the far end was
                                    # sampled; add exactly one middle position when it grew.
                                    plan = internal_planned.get(ref) or {}
                                    if ('middle' not in (plan.get('positions') or [])
                                            and ref not in lazy_middle
                                            and _range_grew(container, plan.get('range'))):
                                        lazy_middle.add(ref)
                                        if len(sample_tasks) - 3 < self.settings.internal_scroll_samples:
                                            sample_tasks.append({'kind': 'internal', 'container': container,
                                                                 'position': 'middle'})
                                    continue
                                queued_containers.add(ref)
                                positions = _internal_positions(container)
                                internal_planned[ref] = {'positions': positions,
                                                         'range': _container_range(container)}
                                for position in positions:
                                    if len(sample_tasks) - 3 >= self.settings.internal_scroll_samples:
                                        break
                                    sample_tasks.append({'kind':'internal', 'container':container, 'position':position})
                            sample_phase['scrollMs'] = _elapsed_ms(scroll_clock)
                            sample_phase.update({k: scroll[k] for k in ('requestedScrollY', 'actualScrollY', 'scrollSucceeded', 'failureReason')})
                            scrolled = scroll['actualScrollY']
                            if not scroll['scrollSucceeded']:
                                scan['warnings'].append(f'{label}：无法滚动到 {y}px（当前 {scrolled}px），该采样点可能未覆盖页面底部。')
                            scope = scroll['sampleScope']
                            sample_phase['sampleScope'] = scope
                            if internal:
                                phase['internalScrollAttempts'].append({'sampleId':f'{viewport_id}:{sample}',
                                    'scope':scope, 'scrollSucceeded':scroll['scrollSucceeded'], 'failureReason':scroll['failureReason']})
                            if internal and not scroll['scrollSucceeded']:
                                sample_phase.update(status='skipped-internal-scroll-failed', totalMs=_elapsed_ms(sample_clock))
                                phase['samples'].append(sample_phase)
                                scan['coverage'].append({'viewport':viewport_id, 'sampleId':f'{viewport_id}:{sample}',
                                    'sampled':False, **scroll, 'rules':{rule:'unknown' for rule in statuses}})
                                continue
                            position_key = (scope.get('containerId'), str(scope.get('actual')), round(scrolled),
                                scroll['documentWidth'], scroll['documentHeight'], scroll['mutationVersion'])
                            repeated_position = position_key in actual_positions
                            if sample and repeated_position:
                                sample_phase.update(scrollY=scrolled, readyMs=0, status='skipped-duplicate-position', totalMs=_elapsed_ms(sample_clock))
                                phase['samples'].append(sample_phase)
                                scan['coverage'].append({'viewport':viewport_id, 'sampleId':f'{viewport_id}:{sample}',
                                    'scrollY':scrolled, **scroll, 'sampled':False,
                                    'skipReason':'actual-position-already-sampled',
                                    'rules':{rule:'unknown' for rule in statuses} if scroll['coverageStatus']=='insufficient' else {}})
                                continue
                            actual_positions.add(position_key)
                            if sample and (scroll['moved'] or internal):
                                ready_clock = time.perf_counter()
                                readiness = await page.evaluate(STABILITY_JS, {'budget':max(1, min(3000, int(self.settings.internal_scroll_budget_ms - _elapsed_ms(internal_started)))) if internal else 3000, 'minimum':600,
                                    'mode':self.settings.stability_mode, 'quietMs':self.settings.quiet_ms, 'phase':'scroll'})
                                sample_phase['readyMs'] = _elapsed_ms(ready_clock)
                            if not readiness['stable']:
                                scan['warnings'].append(f'{label}，滚动 {y}px：页面在等待预算内未稳定，结果需复核。')
                            if internal:
                                actual_scope = await page.evaluate("""id => {
                                  const el=window.__codepilotScrollObservation?.containers.get(id);
                                  return el?.isConnected ? {x:el.scrollLeft,y:el.scrollTop,rootY:window.scrollY} : null;
                                }""", scope['containerId'])
                                if actual_scope is None:
                                    scan['coverage'].append({'viewport':viewport_id,'sampleId':f'{viewport_id}:{sample}',
                                        'sampled':False,'sampleScope':scope,'coverageStatus':'insufficient',
                                        'failureReason':'container-detached-during-wait','rules':{rule:'unknown' for rule in statuses}})
                                    sample_phase.update(status='container-detached-during-wait',totalMs=_elapsed_ms(sample_clock))
                                    phase['samples'].append(sample_phase)
                                    continue
                                scope['actual'] = {'x':actual_scope['x'], 'y':actual_scope['y']}
                                scope['actualRootScrollY'] = actual_scope['rootY']
                            snapshot_clock = time.perf_counter()
                            if self.settings.snapshot_mode == 'full':
                                snapshot = await page.evaluate(FULL_SNAPSHOT_JS)
                            else:
                                snapshot = await page.evaluate(SNAPSHOT_JS, {'maxDeepNodes':self.settings.max_deep_nodes,
                                    'designEnabled':bool(set(scan['checks']) & {'template-aesthetic', 'ai-style-signals'}),
                                    # 设计专项采集只在对应用检查项启用时才发生。
                                    'typographyEnabled': 'typography-patterns' in scan['checks'],
                                    'copyEnabled': 'redundant-copy' in scan['checks']})
                            sample_phase['domSnapshotMs'] = _elapsed_ms(snapshot_clock)
                            # Never let the private document URL (which carries the
                            # task token) reach findings, reports or history.
                            if imported:
                                snapshot['url'] = f"import://{scan.get('importId', 'unknown')}"
                            snapshot['sampleScope'] = scope
                            occlusion_candidates = [n for n in snapshot['nodes'] if n.get('coveredBy')]
                            if occlusion_candidates and set(scan['checks']) & {'click-target', 'occlusion'}:
                                probe_clock = time.perf_counter()
                                verifications = await page.evaluate(OCCLUSION_PROBE_JS,
                                    {'selectors':[n['selector'] for n in occlusion_candidates[:40]], 'frames':3})
                                for node in occlusion_candidates:
                                    node['occlusionVerification'] = verifications.get(node['selector'], {'verdict':'not-probed-budget-limit', 'reliability':'suspected'})
                                sample_phase['occlusionProbeMs'] = _elapsed_ms(probe_clock)
                            snapshot['resourceFailures'] = (http_failures + failed_requests)[-100:]
                            if sample == 0 and 'motion-focus' in scan['checks']:
                                snapshot['accessibility'] = await accessibility_observation(page)
                            sample_phase['snapshotMs'] = _elapsed_ms(snapshot_clock)
                            sample_phase['sampling'] = snapshot['sampling']
                            sample_phase['deepCssMs'] = snapshot['sampling'].get('deepCssMs')
                            # Preserve the full lightweight result outside polling
                            # payloads and SQL row rewrites. Original evidence is per sample.
                            if 'lightNodes' in snapshot:
                                archive_clock = time.perf_counter()
                                import json
                                (output / f'{viewport_id}-{sample}-light.json').write_text(
                                    json.dumps({'sampleId':f'{viewport_id}:{sample}', 'sampling':snapshot['sampling'],
                                                'nodes':snapshot['lightNodes']}, ensure_ascii=False), encoding='utf-8')
                                scan.setdefault('samplingArtifacts', []).append({'viewport':viewport_id,
                                    'sampleId':f'{viewport_id}:{sample}', 'filename':f'{viewport_id}-{sample}-light.json'})
                                sample_phase['lightArchiveMs'] = _elapsed_ms(archive_clock)
                            filename = f'{viewport_id}-{sample}.png'
                            screenshot = f'/api/scans/{scan["id"]}/screenshots/{filename}'
                            filepath = output / filename
                            screenshot_clock = time.perf_counter()
                            await page.screenshot(path=str(filepath),timeout=8000)
                            pixels = png_size(filepath)
                            # A visible layout shift between measurement and screenshot makes the
                            # evidence inconsistent; retake the screenshot once and flag it.
                            current = await page.evaluate('id => {const c=window.__codepilotScrollObservation?.containers.get(id); return {w:(document.scrollingElement || document.documentElement).scrollWidth,h:Math.max(document.documentElement.scrollHeight,document.body.scrollHeight),container:c?.isConnected ? {x:c.scrollLeft,y:c.scrollTop} : null}}', scope.get('containerId'))
                            shifted = abs(current['w'] - snapshot['documentWidth']) > 2 or abs(current['h'] - snapshot['documentHeight']) > 2
                            if internal:
                                shifted = shifted or current['container'] is None or any(abs(current['container'][axis] - scope['actual'][axis]) > 2 for axis in ('x','y'))
                            if shifted:
                                await page.screenshot(path=str(filepath),timeout=8000)
                                pixels = png_size(filepath)
                                scan['warnings'].append(f'{label}，滚动 {y}px：截图期间页面布局发生变化，已重采截图；该视口结果需复核。')
                            sample_phase['screenshotMs'] = _elapsed_ms(screenshot_clock)
                            scan['screenshots'].append({'viewport':viewport_id,'url':screenshot,'scrollY':snapshot['scrollY'],
                                'sampleId':f'{viewport_id}:{sample}', 'sampleScope':scope, 'pixels':pixels,'resampled':shifted})
                            design_samples.append({
                                'scrollY': snapshot.get('scrollY', 0),
                                'screenshot': screenshot,
                                'truncated': bool(snapshot.get('truncated')),
                                'typography': snapshot.get('typography') or [],
                                'copyBlocks': snapshot.get('copyBlocks') or [],
                                'ctaBlocks': snapshot.get('ctaBlocks') or [],
                                'collection': snapshot.get('designCollection') or {},
                            })
                            if sample == 0:
                                baseline.append({'viewport':viewport_id,'snapshot':snapshot,'screenshot':screenshot})
                            rule_context = {'stable':readiness['stable'] and not shifted, 'truncated':snapshot['truncated'],
                                       'failedResources':len(failed_requests), 'brokenImages':snapshot.get('brokenImages',0)}
                            rules_clock = time.perf_counter()
                            findings, statuses = evaluate(snapshot,viewport_id,scan['checks'],screenshot,scan['id'],rule_context)
                            if 'axe-accessibility' in scan['checks']:
                                if sample == 0:
                                    axe_clock = time.perf_counter()
                                    try:
                                        axe_result = await run_axe(page)
                                        axe_hits = axe_findings(axe_result, scan['id'], snapshot,
                                                                viewport_id, screenshot, stable=rule_context['stable'])
                                        findings.extend(axe_hits)
                                        axe_status = ('unknown' if axe_result.get('incomplete') or not rule_context['stable']
                                                      else 'confirmed' if axe_hits else 'not-triggered')
                                        scan.setdefault('accessibility', []).append({
                                            'viewport': viewport_id, 'engine': axe_result.get('testEngine'),
                                            'violationRules': len(axe_result.get('violations', [])),
                                            'affectedNodes': len(axe_hits),
                                            'incompleteRules': len(axe_result.get('incomplete', [])),
                                            'incomplete': axe_result.get('incomplete', []),
                                            'status': axe_status,
                                            'scope': 'main-document; first-sample; WCAG 2.1 A/AA',
                                        })
                                        if axe_result.get('incomplete'):
                                            scan['warnings'].append(f'{label}：无障碍检查有 {len(axe_result["incomplete"])} 类结果需要人工复核。')
                                    except Exception:
                                        axe_status = 'unknown'
                                        scan['warnings'].append(f'{label}：无障碍检查未完成，请检查本地 axe-core 文件与浏览器执行环境。')
                                    sample_phase['axeMs'] = _elapsed_ms(axe_clock)
                                statuses['axe-accessibility'] = axe_status
                            if scroll['coverageStatus'] == 'insufficient':
                                statuses = {rule:('unknown' if value == 'not-triggered' else value) for rule, value in statuses.items()}
                            sample_phase['rulesMs'] = _elapsed_ms(rules_clock)
                            for finding in findings:
                                hit = deepcopy(finding)
                                hit['ruleHitId'] = f'{scan["id"]}-H{len(scan["rawRuleHits"]) + 1:06d}'
                                hit['sampleId'] = f'{viewport_id}:{sample}'
                                hit['sampleScope'] = deepcopy(scope)
                                scan['rawRuleHits'].append(hit)
                            for finding in findings:
                                key = (finding['ruleId'],finding['selector'],viewport_id,finding['reliability'])
                                if key not in seen:
                                    all_findings.append(finding)
                                    seen.add(key)
                            for rule_id, status in statuses.items():
                                if status == 'unknown':
                                    unknown_rules.add(rule_id)
                            scan['coverage'].append({'viewport':viewport_id,'scrollY':snapshot['scrollY'],
                                'sampleId':f'{viewport_id}:{sample}', 'sampled':True, **scroll,
                                'sampling':snapshot['sampling'],
                                'scrollX':snapshot.get('scrollX',0),
                                'rootScrollTop':snapshot.get('rootScrollTop'),
                                'bodyScrollTop':snapshot.get('bodyScrollTop'),
                                'visualViewport':snapshot.get('visualViewport'),
                                'elements':len(snapshot['nodes']),'truncated':snapshot['truncated'],'documentHeight':snapshot['documentHeight'],
                                'readiness':readiness,'resampled':shifted,
                                'documentWidth':snapshot['documentWidth'],
                                'screenshotPixels':pixels,
                                'failedRequests':len(failed_requests),
                                'rules':statuses,
                                'environment':{'mobile':mobile,
                                    'deviceScaleFactor':device.get('device_scale_factor',1),
                                    'hasTouch':device.get('has_touch',False),
                                    'userAgent':user_agent,
                                    'viewportMeta':snapshot.get('viewportMeta'),
                                    'requestedWidth':width,'requestedHeight':height,
                                    'innerWidth':snapshot.get('innerWidth'),
                                    'clientWidth':snapshot.get('clientWidth'),
                                    'images':snapshot.get('images'),
                                    'brokenImages':snapshot.get('brokenImages')}})
                            current_findings = active_findings({'findings': all_findings})
                            merge_clock = time.perf_counter()
                            scan['managedFindings'] = build_findings(scan['rawRuleHits'])[:200]
                            sample_phase['mergeMs'] = _elapsed_ms(merge_clock)
                            sample_phase['scrollY'] = snapshot['scrollY']
                            sample_phase['totalMs'] = _elapsed_ms(sample_clock)
                            phase['samples'].append(sample_phase)
                            self.update(scan,findings=current_findings,findingsCount=len(current_findings))
                        if failed_requests:
                            hosts = sorted({urlsplit(item['url']).netloc for item in failed_requests
                                            if urlsplit(item['url']).netloc != internal_authority})
                            shown = ', '.join(hosts[:3]) or '本页内联资源'
                            scan['warnings'].append(f'{label}：{len(failed_requests)} 个资源请求失败（{shown}），相关元素证据不完整，请复核。')
                            if any('ERR_TUNNEL_CONNECTION_FAILED' in item.get('failure', '')
                                   or 'ERR_PROXY_CONNECTION_FAILED' in item.get('failure', '')
                                   for item in failed_requests):
                                scan['warnings'].append(f'{label}：扫描代理连接失败，相关资源无法验证；请检查扫描环境的代理、网络与连接限制后重试，不能据此认定页面图片失效。')

                        # 专项分析：同一视口的所有采样点汇总后只分析一次。
                        design_clock = time.perf_counter()
                        design_findings, design_statuses = self._design_review(
                            scan, viewport_id, label, design_samples)
                        phase['designReviewMs'] = _elapsed_ms(design_clock)
                        for finding in design_findings:
                            key = (finding['type'], finding['selector'], viewport_id)
                            if key not in seen and len(all_findings) < 200:
                                all_findings.append(finding)
                                seen.add(key)
                        if design_statuses:
                            for entry in scan['coverage']:
                                if entry.get('viewport') == viewport_id and entry.get('sampled', True):
                                    entry.setdefault('rules', {}).update(design_statuses)
                                    entry['designAnalysis'] = True

                        if unknown_rules:
                            scan['warnings'].append(f'{label}：规则 {", ".join(sorted(unknown_rules))} 结果为无法判断（页面未稳定/采样截断/资源失败），不代表页面正常。')
                        phase['status'] = 'ok'
                        viewport_coverage = [item for item in scan['coverage'] if item['viewport'] == viewport_id]
                        phase['coverageStatus'] = 'insufficient' if any(item.get('coverageStatus') == 'insufficient' for item in viewport_coverage) else 'sampled-positions-only'
                        if queued_containers:
                            phase['internalScrollMs'] = _elapsed_ms(internal_started) if internal_started is not None else 0
                            phase['internalScrollCoverage'] = {'discoveredContainers':len(queued_containers),
                                'maxAdditionalSamples':self.settings.internal_scroll_samples,
                                'attempts':len(phase['internalScrollAttempts']), 'coverageStatus':'sampled-positions-only',
                                'note':'Start/middle/end are discrete observations; gaps, nested and dynamically added content are not proven covered.'}
                            scan['warnings'].append(f'{label}：内部滚动容器按预算补采，未采样位置、动态增长及嵌套区域仍可能覆盖不足。')
                        succeeded += 1
                    except (BrowserError, ValueError) as exc:
                        reason = str(exc) if isinstance(exc,ValueError) else '页面导航、采样或截图失败/超时。'
                        phase['status'] = 'failed'
                        phase['failure'] = reason
                        scan['warnings'].append(f'{label}：{reason}')
                    finally:
                        close_clock = time.perf_counter()
                        try:
                            if context is not None:
                                await self.browsers.close_context(context)
                        finally:
                            phase['contextCloseMs'] = _elapsed_ms(close_clock) if context is not None else None
                            phase['viewportMs'] = _elapsed_ms(viewport_clock)
                            scan['timings']['viewports'].append(phase)
                summary_clock = time.perf_counter()
                self.update(scan,stage='summary',progress=95)
                for related in responsive_findings(baseline,scan['checks'],scan['id']):
                    hit = deepcopy(related)
                    hit['ruleHitId'] = f'{scan["id"]}-H{len(scan["rawRuleHits"]) + 1:06d}'
                    hit['sampleId'] = 'cross-viewport'
                    scan['rawRuleHits'].append(hit)
                    # Attach responsive evidence to the root-cause finding instead of
                    # counting the same root twice (page overflow or element bounds).
                    page = next((f for f in all_findings
                        if f['ruleId']=='page-horizontal-overflow'
                        and f['viewport']['id']==related['viewport']['id']), None)
                    existing = next((f for f in all_findings
                        if f['type']=='element-out-of-bounds'
                        and f['selector']==related['selector']
                        and f['viewport']['id']==related['viewport']['id']), None)
                    host = page or existing
                    if host is not None:
                        host['relatedEvidence'] = related['evidence']
                    else:
                        all_findings.append(related)
                merge_clock = time.perf_counter()
                all_findings = merge_viewport_findings(active_findings({'findings': all_findings}))
                managed = build_findings(scan['rawRuleHits'])
                scan['managedFindings'] = managed[:200]
                scan['findingManagement'] = {
                    'rawHitCount': len(scan['rawRuleHits']), 'findingCount': len(managed),
                    'displayedCount': min(200, len(managed)), 'displayTruncated': len(managed) > 200,
                    'crossRuleGroups': sum(len(f['symptoms']) > 1 for f in managed),
                    'mergedRuleSymptoms': sum(max(0, len(f['symptoms']) - 1) for f in managed),
                    'scope': 'per-viewport; no root-cause accuracy claim without independent labels',
                }
                scan['timings']['mergeMs'] = _elapsed_ms(merge_clock)
                if len(managed)>200:
                    scan['warnings'].append('用户可见问题超过 200 条，展示已截断；原始规则命中完整保留。')
                if proxy.blocked > blocked_before:
                    scan['warnings'].append(f'安全代理拒绝了 {proxy.blocked - blocked_before} 次连接；部分资源可能未加载。')
                scan['warnings'].append('布局采样：主文档最多三个位置，内部滚动容器按额外采样预算补采；不登录、不点击，布局规则不分析 iframe/Shadow DOM；遮挡与响应式结果为启发式线索。无障碍检查仅检测各视口首个采样状态，不分析 iframe。')
                status = 'completed' if succeeded == len(scan['viewports']) else ('partial' if succeeded else 'failed')
                # Publish the total duration in the same persisted write that turns
                # the scan terminal, so API clients polling for a terminal status
                # always see the completed timing record.
                timings = scan.setdefault('timings', {})
                timings['summaryMs'] = _elapsed_ms(summary_clock)
                timings['totalMs'] = round((time.perf_counter() - timings.pop('_startTick', time.perf_counter())) * 1000, 1)
                return dict(status=status,stage='summary',progress=100,finishedAt=now(),
                    findings=all_findings,findingsCount=min(200,len(managed)),
                    partialReason='部分视口未完成，参见覆盖说明。',
                    failureReason='所有视口均未能完成，请确认页面可访问且为 HTML。' if not succeeded else None)
            finally:
                scan['timings'].update(browser_timings)
