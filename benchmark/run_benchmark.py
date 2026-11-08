"""Entry point for the CodePilot web-layout benchmark.

What it does in one run:
1. cleans only benchmark/tmp (test-only temp area), never results/ or app data;
2. starts the local fixture server (127.0.0.1) and the real CodePilot app with a
   brand-new database, then authenticates through the normal API;
3. for every case × repeat: validates the fixture premises in a fresh browser
   context (independent of the detector), submits one scan through the product
   API for all requested viewports, waits for the terminal state and archives
   evidence;
4. scores the results, writes events.jsonl / results.json / summary.json /
   report.md / review-checklist.md and returns a meaningful exit code.

Everything is filed under a unique run_id; archived results are never deleted by
this script.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sys
import threading
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

BENCHMARK = Path(__file__).resolve().parent
PROJECT = BENCHMARK.parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(BENCHMARK))

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

import scoring  # noqa: E402
import server as fixture_server  # noqa: E402
from validate import FixtureValidator, apply_load_condition  # noqa: E402
from backend.config import VIEWPORTS  # noqa: E402
from backend.main import create_app  # noqa: E402

TMP_MARKER = '.benchmark-tmp'
TERMINAL = {'completed', 'partial', 'failed', 'timeout', 'cancelled'}

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_INVALID_FIXTURE = 2
EXIT_SCAN_FAILURE = 3
EXIT_ENVIRONMENT = 4
EXIT_CANCELLED = 130


# --------------------------------------------------------------------------- #
# run bookkeeping
# --------------------------------------------------------------------------- #
def utc_now():
    return datetime.now(timezone.utc).isoformat()


def new_run_id():
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    return f'{stamp}-{os.urandom(3).hex()}'


class EventLog:
    """Append-only JSONL event log. Never contains credentials or session tokens."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write(self, run_id, phase, status='ok', case_id=None, viewport=None, repeat=None,
              duration_ms=None, error=None, detail=None):
        entry = {
            'ts': utc_now(),
            'runId': run_id,
            'caseId': case_id,
            'viewport': viewport,
            'repeat': repeat,
            'phase': phase,
            'durationMs': duration_ms,
            'status': status,
        }
        if error:
            entry['error'] = str(error)[:2000]
        if detail is not None:
            entry['detail'] = detail
        with self._lock:
            with self.path.open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + '\n')


class Paths:
    def __init__(self, run_id, results_root: Path, tmp_root: Path):
        self.run_id = run_id
        self.results_root = results_root.resolve()
        self.tmp_root = tmp_root.resolve()
        self.run_dir = self.results_root / run_id
        self.evidence = self.run_dir / 'evidence'
        self.tmp_run = self.tmp_root / run_id
        self.data = self.tmp_run / 'data'
        self.browser_state = self.tmp_run / 'browser-state'
        self.scan_output = self.tmp_run / 'scan-output'

    def create(self):
        for path in (self.run_dir, self.evidence, self.data, self.browser_state, self.scan_output):
            path.mkdir(parents=True, exist_ok=True)
        (self.tmp_run / TMP_MARKER).write_text(self.run_id, encoding='utf-8')


def _is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    is_junction = getattr(os.path, 'isjunction', None)
    try:
        return bool(is_junction and is_junction(path))
    except OSError:
        return True


def safe_remove_test_temp(tmp_root: Path, keep_run_id: str | None = None, events=None, run_id=None):
    """Delete only previous benchmark temp directories.

    Safety rules (Windows-native):
    - the target must be a direct child of the benchmark temp root;
    - a directory link (symlink or junction) is never followed or deleted;
    - only directories that carry our own marker file are removed, so a stray
      user directory is never matched or deleted;
    - archived runs (results/) and the application data dir are untouched.
    """
    tmp_root = tmp_root.resolve()
    if not tmp_root.exists():
        return {'removed': [], 'skipped': []}
    removed, skipped = [], []
    for child in sorted(tmp_root.iterdir()):
        name = child.name
        if keep_run_id and name == keep_run_id:
            continue
        if _is_link(child):
            skipped.append({'path': str(child), 'reason': '目录链接，拒绝删除'})
            continue
        if not child.is_dir():
            skipped.append({'path': str(child), 'reason': '不是目录'})
            continue
        if child.resolve().parent != tmp_root:
            skipped.append({'path': str(child), 'reason': '不在测试临时根目录下'})
            continue
        if not (child / TMP_MARKER).is_file():
            skipped.append({'path': str(child), 'reason': '缺少测试临时标记文件'})
            continue
        shutil.rmtree(child)
        removed.append(str(child))
        if events:
            events.write(run_id, 'cleanup_tmp', detail={'removed': str(child)})
    return {'removed': removed, 'skipped': skipped}


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


# --------------------------------------------------------------------------- #
# app + fixture service
# --------------------------------------------------------------------------- #
class AppServer:
    def __init__(self, data_dir: Path):
        self.port = free_port()
        self.base_url = f'http://127.0.0.1:{self.port}'
        self.config = uvicorn.Config(create_app(data_dir, allow_loopback=True),
                                     host='127.0.0.1', port=self.port, log_level='error')
        self.server = uvicorn.Server(self.config)
        self.thread = None

    def start(self, timeout=30):
        self.thread = threading.Thread(target=self.server.run, name='benchmark-app', daemon=True)
        self.thread.start()
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.server.started:
                return True
            time.sleep(0.1)
        return False

    def stop(self, timeout=15):
        self.server.should_exit = True
        if self.thread:
            self.thread.join(timeout=timeout)


def start_fixture_server(log_path: Path):
    server, thread, base_url = fixture_server.serve_in_thread(port=0, log_path=log_path)
    return server, thread, base_url


# --------------------------------------------------------------------------- #
# scan via the real product API
# --------------------------------------------------------------------------- #
class Client:
    def __init__(self, base_url):
        self.base_url = base_url
        self.http = httpx.Client(base_url=base_url, timeout=60.0,
                                 headers={'X-CodePilot': 'layout-inspector'})

    def close(self):
        self.http.close()

    def register(self, username, password):
        response = self.http.post('/api/auth/register',
                                  json={'username': username, 'password': password})
        response.raise_for_status()
        return response.json()

    def submit(self, url, viewports, checks, name):
        response = self.http.post('/api/scans',
                                  json={'url': url, 'viewports': viewports, 'checks': checks, 'name': name})
        response.raise_for_status()
        return response.json()

    def wait(self, scan_id, timeout):
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            last = self.http.get(f'/api/scans/{scan_id}').json()
            if last['status'] in TERMINAL:
                return last
            time.sleep(0.3)
        return last

    def report(self, scan_id):
        return self.http.get(f'/api/scans/{scan_id}/report').json()


# --------------------------------------------------------------------------- #
# fixture validation
# --------------------------------------------------------------------------- #
def context_kwargs(pw, viewport_id, width, height):
    mobile = viewport_id.startswith('mobile-')
    device = dict(pw.devices['Pixel 7']) if mobile else {}
    device.pop('default_browser_type', None)
    device.update(viewport={'width': width, 'height': height},
                  service_workers='block', accept_downloads=False)
    return device


def validate_fixture(browser, pw, url, case, viewport_id, request_log, evidence_dir,
                     timeouts, events=None, run_id=None, repeat=None):
    width, height, _label = VIEWPORTS[viewport_id]
    entry = scoring.case_entry(case, viewport_id)
    condition = entry.get('loadCondition') or {}
    outcome = {'ok': False, 'checks': [], 'failures': [], 'error': None,
               'viewport': viewport_id, 'caseId': case['case_id'], 'url': url}
    context = None
    try:
        context = browser.new_context(**context_kwargs(pw, viewport_id, width, height))
        page = context.new_page()
        page.set_default_timeout(8000)
        apply_load_condition(page, url, condition, timeouts)
        validator = FixtureValidator(page, request_log=request_log)
        result = validator.run(entry.get('fixtureChecks') or [])
        outcome.update(result)
        outcome['environment'] = page.evaluate(
            """() => ({innerWidth: window.innerWidth, clientWidth: document.documentElement.clientWidth,
                       scrollbarGap:window.innerWidth-document.documentElement.clientWidth,
                       scrollbarGutter:getComputedStyle(document.documentElement).scrollbarGutter,
                       verticalRange:(document.scrollingElement || document.documentElement).scrollHeight-document.documentElement.clientHeight,
                       innerHeight: window.innerHeight, dpr: window.devicePixelRatio,
                       hasTouch: navigator.maxTouchPoints > 0,
                       readyState: document.readyState,
                       readyAttribute: document.documentElement.getAttribute('data-fixture-ready')})""")
        try:
            shot = evidence_dir / f'validation-{viewport_id}.png'
            page.screenshot(path=str(shot), full_page=False)
            outcome['screenshot'] = str(shot.relative_to(evidence_dir.parent.parent))
        except Exception as exc:  # evidence only
            outcome['screenshotError'] = str(exc)[:300]
    except Exception as exc:
        outcome['error'] = f'{type(exc).__name__}: {exc}'
        if events:
            events.write(run_id, 'fixture_validation', status='error', case_id=case['case_id'],
                         viewport=viewport_id, repeat=repeat, error=outcome['error'])
    finally:
        if context:
            try:
                context.close()
            except Exception:
                pass
    return outcome


# --------------------------------------------------------------------------- #
# evidence
# --------------------------------------------------------------------------- #
def archive_evidence(paths: Paths, case, repeat, report, viewports):
    """Copy the scan's screenshots and the full report into the permanent archive."""
    target = paths.evidence / case['case_id'] / f'r{repeat}'
    target.mkdir(parents=True, exist_ok=True)
    scan = report.get('scan') or report
    copied = []
    scan_dir = paths.data / scan['id']
    for shot in scan.get('screenshots') or []:
        if shot.get('viewport') not in viewports:
            continue
        name = Path(str(shot.get('url', ''))).name
        source = scan_dir / name
        if not source.is_file():
            continue
        destination = target / name
        try:
            shutil.copy2(source, destination)
            copied.append(str(destination.relative_to(paths.run_dir)))
        except OSError:
            continue
    (target / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    for artifact in scan.get('samplingArtifacts', []):
        name = artifact['filename']
        # Producer-owned filename, constrained again before reading local files.
        import re
        if not re.fullmatch(r'(desktop-(1440|1280|1024)|mobile-(390|375))-(?:[0-9]|[12][0-9])-light\.json', name):
            continue
        source = scan_dir / name
        if source.is_file():
            shutil.copy2(source, target / name)
            copied.append(str((target / name).relative_to(paths.run_dir)))
    return copied


def write_evidence_for_failures(paths: Paths, records, run_id):
    copy = []
    for record in records:
        if record['scanFailed'] or not record['fixtureValid']:
            copy.append({'caseId': record['case_id'], 'viewport': record['viewport'],
                         'repeat': record['repeat'], 'scanStatus': record['scanStatus'],
                         'fixtureValid': record['fixtureValid'], 'warnings': record['warnings'][:6]})
    if copy:
        (paths.run_dir / 'failures.json').write_text(json.dumps(copy, ensure_ascii=False, indent=1), encoding='utf-8')
    return copy


# --------------------------------------------------------------------------- #
# review checklist
# --------------------------------------------------------------------------- #
def render_review_checklist(manifest, records):
    by_case = {}
    for record in records:
        by_case.setdefault(record['case_id'], []).append(record)
    lines = ['# 首次人工复核清单', '',
             '本清单由执行脚本自动生成：**自动验证**部分是脚本实际测得的几何事实（每个案例×视口在扫描前独立校验，',
             '重复多次时取最差结果并标注一致性），**待人工确认**部分是设计意图判断；脚本无法替代人工，',
             '也不宣称人工复核已经完成。', '']
    lines.append('## 一、自动验证的事实（案例 × 视口）')
    lines.append('')
    lines.append('| 案例 | 视口 | 前提检查 | 前提结论一致 | 关键实测值 | 结论 |')
    lines.append('| --- | --- | --- | --- | --- | --- |')
    for case in sorted(manifest['cases'], key=lambda c: c['order']):
        case_records = by_case.get(case['case_id']) or []
        if not case_records:
            lines.append(f"| {case['case_id']} | — | 未执行 | — | — | 未执行 |")
            continue
        viewport_ids = []
        for record in case_records:
            if record['viewport'] not in viewport_ids:
                viewport_ids.append(record['viewport'])
        for viewport_id in viewport_ids:
            items = [record for record in case_records if record['viewport'] == viewport_id]
            fixtures = [record['fixture'] for record in items]
            total = max((len(item.get('checks') or []) for item in fixtures), default=0)
            passed = min((sum(1 for check in (item.get('checks') or []) if check.get('ok')) for item in fixtures),
                         default=0)
            highlights = []
            for item in fixtures[:1]:
                for check in item.get('checks') or []:
                    if check.get('id') in ('page-overflow', 'no-page-overflow', 'button-clipped',
                                           'vertical-clip', 'covered', 'font-delayed', 'image-delayed',
                                           'font-loaded-late', 'image-loaded-late', 'total-elements',
                                           'beyond-index', 'reflow-happened', 'mounted', 'appended',
                                           'animation-ran', 'keeps-changing', 'clip-present',
                                           'carousel-clips', 'container-scrolls', 'drawer-offscreen',
                                           'no-clamp', 'unclamped-exceeds'):
                        highlights.append(f"{check.get('id')}={json.dumps(check.get('actual'), ensure_ascii=False)[:70]}")
            conclusions = {json.dumps({str(check.get('id')): bool(check.get('ok'))
                                       for check in (item.get('checks') or [])}, sort_keys=True)
                           for item in fixtures}
            identical = len(conclusions) == 1
            lines.append(f"| {case['case_id']} | {viewport_id} | {passed}/{total} | "
                         f"{'是' if identical else '否'} | {'; '.join(highlights[:3]) or '—'} | "
                         f"{'有效' if all(item.get('ok') for item in fixtures) else 'invalid_fixture'} |")
    lines.append('')
    lines.append('## 二、待人工确认的设计意图')
    lines.append('')
    for case in sorted(manifest['cases'], key=lambda c: c['order']):
        lines.append(f"### {case['case_id']} · {case['title']}")
        lines.append('')
        lines.append(f"- 场景类别：`{case['category']}`；机制：{case.get('mechanism', '—')}")
        lines.append(f"- 标注说明：{case.get('manifestNotes', '—')}")
        lines.append(f"- **待人工确认**：{case.get('manualReview', '—')}")
        clues = sorted({clue.get('reason') for entry in (case.get('viewports') or {}).values()
                        for clue in (entry.get('allowedClues') or []) if clue.get('reason')})
        if clues:
            lines.append('- 允许线索的人工依据：')
            for clue in clues:
                lines.append(f"  - {clue}")
        lines.append('')
    lines.append('## 三、复核状态')
    lines.append('')
    lines.append('- [ ] 人工复核尚未执行（本清单只完成了自动前提验证，不得宣称人工复核完成）')
    lines.append('- [ ] 逐案例确认上表的实测值与 `evidence/<case_id>/r<repeat>/` 中的截图一致')
    lines.append('- [ ] 对每条 allowed_clues 判断是否为产品预期的合法状态')
    return '\n'.join(lines)


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='CodePilot 网页审查基准测试执行入口')
    parser.add_argument('--cases', default='all', help="案例列表，逗号分隔；默认 all")
    parser.add_argument('--viewports', default='desktop-1440,mobile-390')
    parser.add_argument('--repeat', type=int, default=3, help='重复次数：日常回归 3，正式评估 10')
    parser.add_argument('--strategy', default='current')
    parser.add_argument('--browser-mode', choices=['auto', 'shared', 'isolated'], default=None)
    parser.add_argument('--snapshot-mode', choices=['full', 'tiered'], default=None)
    parser.add_argument('--stability-mode', choices=['legacy', 'adaptive'], default=None)
    parser.add_argument('--compare-to', default=None, help='只读旧 run_id 目录，在新归档输出共同案例对比')
    parser.add_argument('--manifest', default=str(BENCHMARK / 'cases' / 'cases.json'))
    parser.add_argument('--results', default=str(BENCHMARK / 'results'))
    parser.add_argument('--tmp', default=str(BENCHMARK / 'tmp'))
    parser.add_argument('--label', default='')
    parser.add_argument('--case-timeout', type=float, default=150.0)
    parser.add_argument('--validation-timeout', type=float, default=30.0)
    parser.add_argument('--keep-tmp', action='store_true', help='保留本轮临时目录（默认保留，仅供调试）')
    parser.add_argument('--no-cleanup', action='store_true', help='跳过上一轮临时数据清理')
    parser.add_argument('--single-case', default=None, help='只跑一个案例（等价于 --cases）')
    parser.add_argument('--validate-only', action='store_true',
                        help='只执行样例有效性检查（不提交扫描），用于快速确认夹具前提')
    parser.add_argument('--rescore', default=None,
                        help='不重新扫描，仅用已有 results.json 重新生成 summary/report/review-checklist')
    parser.add_argument('--fail-on', choices=['mismatch', 'fixture', 'silent'], default='mismatch',
                        help='mismatch（默认）任何不一致都返回非零；fixture 只对 invalid_fixture/扫描失败返回非零；silent 仅环境错误返回非零')
    return parser.parse_args(argv)


def rescore(run_dir: Path, manifest, args, events=None, run_id=None):
    """Rebuild derived artifacts from an archived results.json (no browser needed)."""
    run_dir = run_dir.resolve()
    payload = json.loads((run_dir / 'results.json').read_text(encoding='utf-8'))
    records = payload['records']
    run_meta = payload['run']
    run_meta.setdefault('rescoreAt', utc_now())
    run_meta['strategy'] = args.strategy
    summary = scoring.summarize(records, manifest, run_meta)
    summary['run']['complete'] = (
        summary['metrics']['invalidFixtureRecords'] == 0
        and summary['metrics']['scanFailedRecords'] == 0)
    (run_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')
    (run_dir / 'report.md').write_text(scoring.render_markdown(summary, records, manifest), encoding='utf-8')
    (run_dir / 'review-checklist.md').write_text(
        render_review_checklist(manifest, records), encoding='utf-8')
    metrics = summary['metrics']
    print(f'rescore     : {run_dir}')
    print(f'records     : {len(records)} (invalid_fixture={metrics["invalidFixtureRecords"]}, '
          f'scan_failed={metrics["scanFailedRecords"]})')
    print(f'confirmed   : TP={metrics["confirmedOnly"]["tp"]} FP={metrics["confirmedOnly"]["fp"]} '
          f'FN={metrics["confirmedOnly"]["fn"]}')
    print(f'clue-level  : TP={metrics["clueLevel"]["tp"]} FP={metrics["clueLevel"]["fp"]} '
          f'FN={metrics["clueLevel"]["fn"]}')
    print(f'boundary    : {metrics["boundaryExpression"]["passed"]}/{metrics["boundaryExpression"]["samples"]}')
    return summary


def main(argv=None):
    args = parse_args(argv)
    for value, key in ((args.browser_mode, 'CODEPILOT_BROWSER_MODE'),
                       (args.snapshot_mode, 'CODEPILOT_SNAPSHOT_MODE'),
                       (args.stability_mode, 'CODEPILOT_STABILITY_MODE')):
        if value is not None:
            os.environ[key] = value
    if args.single_case:
        args.cases = args.single_case
    manifest = scoring.load_manifest(args.manifest)
    if args.rescore:
        rescore(Path(args.rescore), manifest, args)
        return EXIT_OK
    selected = None if args.cases.strip().lower() == 'all' else [item.strip() for item in args.cases.split(',') if item.strip()]
    cases = scoring.iter_cases(manifest, selected)
    if selected:
        missing = [item for item in selected if item not in {case['case_id'] for case in cases}]
        if missing:
            print(f'manifest 中不存在这些案例：{missing}', file=sys.stderr)
            return EXIT_ENVIRONMENT
    if args.repeat < 1:
        print('--repeat 必须 >= 1', file=sys.stderr)
        return EXIT_ENVIRONMENT
    viewports = [item.strip() for item in args.viewports.split(',') if item.strip()]
    unknown_viewports = [item for item in viewports if item not in VIEWPORTS]
    if unknown_viewports:
        print(f'不支持的视口：{unknown_viewports}', file=sys.stderr)
        return EXIT_ENVIRONMENT
    checks = list(manifest['checks'])

    run_id = new_run_id()
    paths = Paths(run_id, Path(args.results), Path(args.tmp))
    events = EventLog(paths.run_dir / 'events.jsonl')
    paths.create()

    started = utc_now()
    run_meta = {
        'runId': run_id,
        'label': args.label,
        'startedAt': started,
        'strategy': args.strategy,
        'tuning':{key:os.environ.get(key, default) for key, default in (
            ('CODEPILOT_BROWSER_MODE','auto'), ('CODEPILOT_SNAPSHOT_MODE','tiered'), ('CODEPILOT_STABILITY_MODE','adaptive'))},
        'viewports': viewports,
        'repeat': args.repeat,
        'checks': checks,
        'cases': [case['case_id'] for case in cases],
        'python': sys.version.split()[0],
        'platform': sys.platform,
        'tempDir': str(paths.tmp_run),
        'archiveDir': str(paths.run_dir),
    }
    events.write(run_id, 'run_start', detail=run_meta)

    cleanup = None
    if not args.no_cleanup:
        cleanup = safe_remove_test_temp(paths.tmp_root, keep_run_id=run_id, events=events, run_id=run_id)

    records = []
    fixture_state = {'server': None, 'thread': None, 'base_url': None}
    app_state = {'server': None}
    client = None
    playwright = None
    browser = None
    exit_code = EXIT_OK
    preflight = {}
    try:
        # --- preflight -----------------------------------------------------
        try:
            fixture_state['server'], fixture_state['thread'], fixture_state['base_url'] = start_fixture_server(
                paths.tmp_run / 'fixture-requests.jsonl')
            app_state['server'] = AppServer(paths.data)
            if not app_state['server'].start():
                raise RuntimeError('应用服务未能在 30s 内启动')
            client = Client(app_state['server'].base_url)
            health = client.http.get('/api/health').json()
            credentials = {'username': 'bench_runner', 'password': 'Bench' + os.urandom(4).hex().upper()[:6] + '9'}
            client.register(credentials['username'], credentials['password'])
            playwright = sync_playwright().start()
            channel = None
            if not Path(playwright.chromium.executable_path).exists():
                channel = 'chrome' if Path('C:/Program Files/Google/Chrome/Application/chrome.exe').exists() else None
            browser = playwright.chromium.launch(headless=True, channel=channel, chromium_sandbox=True)
            preflight = {
                'ok': True,
                'appBaseUrl': app_state['server'].base_url,
                'fixtureBaseUrl': fixture_state['base_url'],
                'allowLoopback': health.get('allowLoopback'),
                'browserChannel': channel or 'bundled-chromium',
                'browserVersion': browser.version,
            }
            run_meta.update({'appBaseUrl': preflight['appBaseUrl'],
                             'fixtureBaseUrl': preflight['fixtureBaseUrl'],
                             'browser': preflight['browserChannel'],
                             'browserVersion': preflight['browserVersion']})
            events.write(run_id, 'preflight', detail=preflight)
        except Exception as exc:
            preflight = {'ok': False, 'error': f'{type(exc).__name__}: {exc}'}
            events.write(run_id, 'preflight', status='error', error=preflight['error'])
            print(f'环境不可用，基准测试未执行：{preflight["error"]}', file=sys.stderr)
            exit_code = EXIT_ENVIRONMENT
            raise SystemExit(exit_code)

        # --- validate-only: fixture premises ---------------------------------
        if args.validate_only:
            validation = {'run': run_meta, 'results': []}
            for case in cases:
                url = f"{fixture_state['base_url']}/{case['file']}"
                for viewport_id in viewports:
                    evidence_dir = paths.evidence / case['case_id'] / 'validation'
                    evidence_dir.mkdir(parents=True, exist_ok=True)
                    clock = time.perf_counter()
                    result = validate_fixture(
                        browser, playwright, url, case, viewport_id,
                        lambda: list(fixture_server.FixtureHandler.requests), evidence_dir,
                        {'nav': int(args.validation_timeout * 1000), 'ready': int(args.validation_timeout * 1000)},
                        events=events, run_id=run_id)
                    result['durationMs'] = round((time.perf_counter() - clock) * 1000, 2)
                    result['url'] = url
                    validation['results'].append(result)
                    events.write(run_id, 'fixture_validation', case_id=case['case_id'],
                                 viewport=viewport_id, status='ok' if result['ok'] else 'invalid',
                                 duration_ms=result['durationMs'], error=result.get('error'))
                    passed = sum(1 for check in result['checks'] if check.get('ok'))
                    print(f"fixture {'OK  ' if result['ok'] else 'FAIL'} {case['case_id']:<32} {viewport_id:<13} "
                          f"{passed}/{len(result['checks'])} {result.get('error') or ''}")
                    for failure in result['failures']:
                        print(f"    - {failure['id']}: expected {failure['expected']} actual {failure['actual']} "
                              f"({failure.get('error') or failure.get('reason')})")
            validation['okCount'] = sum(1 for item in validation['results'] if item['ok'])
            validation['total'] = len(validation['results'])
            (paths.run_dir / 'validation.json').write_text(
                json.dumps(validation, ensure_ascii=False, indent=1), encoding='utf-8')
            events.write(run_id, 'run_end', status='ok',
                         detail={'mode': 'validate-only', 'ok': validation['okCount'], 'total': validation['total']})
            run_meta['finishedAt'] = utc_now()
            print(f'样例有效性：{validation["okCount"]}/{validation["total"]} 通过；结果见 {paths.run_dir / "validation.json"}')
            exit_code = EXIT_OK if validation['okCount'] == validation['total'] else EXIT_INVALID_FIXTURE
            raise SystemExit(exit_code)

        # --- case × repeat ------------------------------------------------
        for repeat in range(1, args.repeat + 1):
            for case in cases:
                case_started = time.perf_counter()
                url = f"{fixture_state['base_url']}/{case['file']}"
                # fixture validation happens before scoring, in a fresh context
                per_viewport_fixture = {}
                for viewport_id in viewports:
                    evidence_dir = paths.evidence / case['case_id'] / f'r{repeat}'
                    evidence_dir.mkdir(parents=True, exist_ok=True)
                    clock = time.perf_counter()
                    result = validate_fixture(
                        browser, playwright, url, case, viewport_id,
                        lambda: list(fixture_server.FixtureHandler.requests), evidence_dir,
                        {'nav': int(args.validation_timeout * 1000), 'ready': int(args.validation_timeout * 1000)},
                        events=events, run_id=run_id, repeat=repeat)
                    result['durationMs'] = round((time.perf_counter() - clock) * 1000, 2)
                    per_viewport_fixture[viewport_id] = result
                    events.write(run_id, 'fixture_validation', case_id=case['case_id'],
                                 viewport=viewport_id, repeat=repeat,
                                 status='ok' if result['ok'] else 'invalid',
                                 duration_ms=result['durationMs'],
                                 error=result.get('error'),
                                 detail={'passed': sum(1 for c in result['checks'] if c.get('ok')),
                                         'total': len(result['checks'])})

                # one scan for all requested viewports, through the product API
                submit_clock = time.perf_counter()
                try:
                    created = client.submit(url, viewports, checks, f"{case['case_id']} r{repeat}")
                    events.write(run_id, 'scan_submit', case_id=case['case_id'], repeat=repeat,
                                 duration_ms=round((time.perf_counter() - submit_clock) * 1000, 2),
                                 detail={'scanId': created['id']})
                    final = client.wait(created['id'], timeout=args.case_timeout)
                    report = client.report(created['id'])
                    wall_ms = round((time.perf_counter() - submit_clock) * 1000, 2)
                    scan = report['scan']
                    # Preserve the established rule-level baseline. Grouped user
                    # findings are presentation output, not new ground truth.
                    findings = report.get('ruleFindings', report['findings'])
                    events.write(run_id, 'scan_done', case_id=case['case_id'], repeat=repeat,
                                 status=scan.get('status'), duration_ms=wall_ms,
                                 detail={'scanId': scan.get('id'), 'findings': len(findings),
                                         'warnings': len(scan.get('warnings') or [])})
                    copied = archive_evidence(paths, case, repeat, report, viewports)
                    events.write(run_id, 'evidence_archive', case_id=case['case_id'], repeat=repeat,
                                 detail={'files': len(copied)})
                    for viewport_id in viewports:
                        record = scoring.score_record(case, viewport_id, scan, findings,
                                                      per_viewport_fixture[viewport_id], repeat,
                                                      strategy=args.strategy)
                        record['scanWallMs'] = wall_ms
                        labels = manifest.get('rootLabels', {}).get(case['case_id'], {}).get(viewport_id)
                        record['rootCauseScore'] = scoring.root_scoring.score(labels, report['findings'], viewport_id)
                        visible = [f for f in report['findings'] if viewport_id in scoring.finding_viewports(f)]
                        record['evidenceCounts'] = {level:sum(f.get('reliability') == level for f in visible)
                                                    for level in ('confirmed', 'suspected', 'rejected')}
                        element_expectations = [e for e in scoring.case_entry(case, viewport_id).get('expectedFindings', []) if e['target']['kind'] == 'selector']
                        record['targetLocalization'] = {
                            'expectedTargets':len(element_expectations),
                            'locatedTargets':sum(any(scoring.target_matches(e['target'], f) and scoring.rule_matches(e['ruleIds'], f)
                                                    and viewport_id in scoring.finding_viewports(f) for f in findings) for e in element_expectations)}
                        record['caseDurationMs'] = round((time.perf_counter() - case_started) * 1000, 2)
                        records.append(record)
                        events.write(run_id, 'score', case_id=case['case_id'], viewport=viewport_id,
                                     repeat=repeat,
                                     status='ok' if record['fixtureValid'] else 'invalid_fixture',
                                     detail={'outcomes': [e['outcome'] for e in record['expectations']],
                                             'fps': len(record['fps']),
                                             'clues': len(record['clueHits'])})
                except Exception as exc:
                    error = f'{type(exc).__name__}: {exc}'
                    events.write(run_id, 'scan', case_id=case['case_id'], repeat=repeat,
                                 status='failed', error=error)
                    traceback.print_exc()
                    scan = {'id': None, 'status': 'failed', 'warnings': [error], 'coverage': [],
                            'timings': {}, 'screenshots': []}
                    for viewport_id in viewports:
                        record = scoring.score_record(case, viewport_id, scan, [],
                                                      per_viewport_fixture[viewport_id], repeat,
                                                      strategy=args.strategy)
                        record['scanFailed'] = True
                        record['scanStatus'] = 'failed'
                        record['failureReason'] = error
                        record['scanWallMs'] = None
                        records.append(record)
    except SystemExit:
        pass
    except KeyboardInterrupt:
        exit_code = EXIT_CANCELLED
        events.write(run_id, 'run_interrupted', status='cancelled')
        print('已收到中断信号，保存已有结果。', file=sys.stderr)
    except Exception as exc:
        exit_code = EXIT_ENVIRONMENT
        events.write(run_id, 'run_error', status='error', error=f'{type(exc).__name__}: {exc}')
        traceback.print_exc()
    finally:
        # Always release resources, in reverse order of acquisition.
        try:
            if browser:
                browser.close()
        except Exception:
            pass
        try:
            if playwright:
                playwright.stop()
        except Exception:
            pass
        try:
            if client:
                client.close()
        except Exception:
            pass
        try:
            if app_state['server']:
                app_state['server'].stop()
        except Exception:
            pass
        try:
            if fixture_state['server']:
                fixture_state['server'].shutdown()
                fixture_state['server'].server_close()
        except Exception:
            pass

    finished = utc_now()
    run_meta['finishedAt'] = finished
    run_meta['cleanup'] = cleanup
    run_meta['preflight'] = preflight

    summary = scoring.summarize(records, manifest, run_meta)
    summary['run']['complete'] = (
        summary['metrics']['invalidFixtureRecords'] == 0
        and summary['metrics']['scanFailedRecords'] == 0
        and len(records) == len(cases) * len(viewports) * args.repeat)

    (paths.run_dir / 'results.json').write_text(
        json.dumps({'run': run_meta, 'records': records}, ensure_ascii=False, indent=1), encoding='utf-8')
    (paths.run_dir / 'summary.json').write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')
    (paths.run_dir / 'report.md').write_text(
        scoring.render_markdown(summary, records, manifest), encoding='utf-8')
    (paths.run_dir / 'manifest-used.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding='utf-8')
    if args.compare_to:
        old_payload = json.loads((Path(args.compare_to) / 'results.json').read_text(encoding='utf-8'))
        old_records = old_payload['records']
        common = {(r['case_id'], r['viewport']) for r in old_records} & {(r['case_id'], r['viewport']) for r in records}
        before = [r for r in old_records if (r['case_id'], r['viewport']) in common]
        after = [r for r in records if (r['case_id'], r['viewport']) in common]
        comparison = {'baseline':str(Path(args.compare_to).resolve()), 'commonCaseViewports':sorted(common),
                      'before':{'rule':scoring.metrics_for(before), 'performance':scoring.performance_for(before)},
                      'after':{'rule':scoring.metrics_for(after), 'performance':scoring.performance_for(after)},
                      'note':'Matched case/viewport cohort; repetition counts and tuning may differ. No significance claim.'}
        (paths.run_dir / 'comparison.json').write_text(json.dumps(comparison, ensure_ascii=False, indent=1), encoding='utf-8')
        comparison_lines = ['# 新旧运行对比', '', f'共同案例×视口组数：{len(common)}。',
                            '仅比较共同案例；重复次数、浏览器环境和配置仍须人工核对，不能据此声称因果收益。', '']
        for label, block in (('优化前', comparison['before']), ('优化后', comparison['after'])):
            strict = block['rule']['confirmedOnly']
            total = block['performance']['scanTotalMs']
            comparison_lines.append(f"- {label}：Precision={strict['precision']}，Recall={strict['recall']}，F1={strict['f1']}；"
                                    f"任务总耗时 P50={total['median']}ms、P95={total['p95']}ms，n={total['samples']}。")
        (paths.run_dir / 'comparison.md').write_text('\n'.join(comparison_lines), encoding='utf-8')
    (paths.run_dir / 'review-checklist.md').write_text(
        render_review_checklist(manifest, records), encoding='utf-8')
    write_evidence_for_failures(paths, records, run_id)
    events.write(run_id, 'run_end', status='ok', detail={'records': len(records),
                                                         'summary': 'summary.json'})

    metrics = summary['metrics']
    print(f'run_id      : {run_id}')
    print(f'archive     : {paths.run_dir}')
    print(f'records     : {len(records)} (invalid_fixture={metrics["invalidFixtureRecords"]}, '
          f'scan_failed={metrics["scanFailedRecords"]})')
    print(f'confirmed   : TP={metrics["confirmedOnly"]["tp"]} FP={metrics["confirmedOnly"]["fp"]} '
          f'FN={metrics["confirmedOnly"]["fn"]} '
          f'P={metrics["confirmedOnly"]["precision"]} R={metrics["confirmedOnly"]["recall"]} '
          f'F1={metrics["confirmedOnly"]["f1"]}')
    print(f'clue-level  : TP={metrics["clueLevel"]["tp"]} FP={metrics["clueLevel"]["fp"]} '
          f'FN={metrics["clueLevel"]["fn"]}')
    print(f'boundary    : {metrics["boundaryExpression"]["passed"]}/{metrics["boundaryExpression"]["samples"]}')
    print(f'unknown     : {metrics["unknownRules"]["ratio"]}')

    if exit_code == EXIT_OK:
        if args.fail_on == 'silent':
            pass
        elif args.fail_on == 'fixture':
            if metrics['invalidFixtureRecords']:
                exit_code = EXIT_INVALID_FIXTURE
            elif metrics['scanFailedRecords']:
                exit_code = EXIT_SCAN_FAILURE
        else:
            if metrics['invalidFixtureRecords']:
                exit_code = EXIT_INVALID_FIXTURE
            if metrics['scanFailedRecords']:
                exit_code = EXIT_SCAN_FAILURE
            unmet = any(expectation['outcome'] != 'tp'
                        for record in records for expectation in record['expectations'])
            if metrics['confirmedOnly']['fp'] or metrics['forbiddenViolations'] or unmet:
                exit_code = EXIT_MISMATCH
    return exit_code


if __name__ == '__main__':
    raise SystemExit(main())
