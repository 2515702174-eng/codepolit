"""Independent fixture validity checks.

These checks confirm that the *premise* of a benchmark case actually holds in the
browser before any detector output is scored:
viewport size, target presence, delayed component mounted, resource really delayed,
and the preset overflow / clipping really happening.

Rules of the road (deliberate):
- no import of backend.rules / backend.scanner anywhere in this module, so a
  fixture can never be "validated" by the code that is being measured;
- only raw DOM geometry, computed style, elementFromPoint and the fixture
  server's own request log are used;
- a failing premise marks the sample invalid_fixture and is excluded from
  precision/recall, but counted separately.
"""
from __future__ import annotations

import re
from typing import Any

_GEOMETRY = """
() => {
  const d = document.documentElement;
  const b = document.body;
  const docWidth = (document.scrollingElement || d).scrollWidth;
  return {docWidth, clientWidth: d.clientWidth, innerWidth: window.innerWidth,
          docHeight: Math.max(d.scrollHeight, b ? b.scrollHeight : 0),
          clientHeight: d.clientHeight, rootScrollWidth: d.scrollWidth,
          bodyScrollWidth: b ? b.scrollWidth : 0};
}
"""

_COVERED = """
([targetSel, coverSel]) => {
  const el = document.querySelector(targetSel);
  const cover = document.querySelector(coverSel);
  if (!el || !cover) return {ok: false, reason: 'missing element', points: []};
  const r = el.getBoundingClientRect();
  let cl = Math.max(0, r.left), cr = Math.min(document.documentElement.clientWidth, r.right);
  let ct = Math.max(0, r.top), cb = Math.min(document.documentElement.clientHeight, r.bottom);
  for (let parent=el.parentElement; parent && parent !== document.scrollingElement; parent=parent.parentElement) {
    const style=getComputedStyle(parent), box=parent.getBoundingClientRect();
    if (['hidden','clip','auto','scroll'].includes(style.overflowX)) {
      cl=Math.max(cl,box.left+parent.clientLeft); cr=Math.min(cr,box.left+parent.clientLeft+parent.clientWidth);
    }
    if (['hidden','clip','auto','scroll'].includes(style.overflowY)) {
      ct=Math.max(ct,box.top+parent.clientTop); cb=Math.min(cb,box.top+parent.clientTop+parent.clientHeight);
    }
  }
  if (cr-cl<=1 || cb-ct<=1) return {ok:false,reason:'target outside visible clip',points:[]};
  const points = [[.5,.25],[.25,.5],[.75,.5],[.5,.75],[.5,.5]].map(([x, y]) =>
    [cl + (cr - cl) * x, ct + (cb - ct) * y]);
  const hits = points.map(([x, y]) => {
    const top = document.elementFromPoint(x, y);
    return {x: Math.round(x), y: Math.round(y),
            hit: top ? (top.id ? '#' + top.id : top.tagName.toLowerCase()) : null,
            isCover: !!(top && (top === cover || cover.contains(top)))};
  });
  return {ok: hits.every(h => h.isCover), points: hits};
}
"""

_COMPARE = {
    '==': lambda a, b: _num(a) == _num(b),
    '!=': lambda a, b: _num(a) != _num(b),
    '>': lambda a, b: _num(a) > _num(b),
    '>=': lambda a, b: _num(a) >= _num(b),
    '<': lambda a, b: _num(a) < _num(b),
    '<=': lambda a, b: _num(a) <= _num(b),
}


def _num(value):
    if isinstance(value, bool):
        return 1 if value else 0
    try:
        return float(value)
    except (TypeError, ValueError):
        return float('nan')


def _apply(op, actual, expected):
    comparator = _COMPARE.get(op)
    if comparator is None:
        raise ValueError(f'未知比较符：{op}')
    return comparator(actual, expected)


class FixtureValidator:
    """Runs the declarative fixture checks of one case/viewport on a raw page."""

    def __init__(self, page, request_log=None):
        self.page = page
        self.request_log = request_log or (lambda: [])

    def _element_metric(self, selector: str, expr: str):
        return self.page.evaluate(
            """([sel, body]) => {
              const el = document.querySelector(sel);
              if (!el) return null;
              return new Function('el', 'return (' + body + ')()')(el);
            }""",
            [selector, expr],
        )

    def run(self, checks: list[dict[str, Any]]) -> dict[str, Any]:
        results = []
        for check in checks:
            entry = {'id': check.get('id'), 'kind': check.get('kind'),
                     'reason': check.get('reason', ''), 'ok': False, 'actual': None,
                     'expected': None, 'error': None}
            try:
                self._run_one(check, entry)
            except Exception as exc:  # a broken check must not abort the whole run
                entry['error'] = f'{type(exc).__name__}: {exc}'
            results.append(entry)
        failures = [item for item in results if not item['ok']]
        return {'ok': not failures, 'checks': results, 'failures': failures}

    def _run_one(self, check, entry):
        kind = check['kind']
        if kind == 'page_overflow_min_px':
            geometry = self.page.evaluate(_GEOMETRY)
            overflow = geometry['docWidth'] - geometry['clientWidth']
            entry['actual'] = {'overflowPx': overflow, **geometry}
            entry['expected'] = f'>= {check["minPx"]}px'
            entry['ok'] = overflow >= check['minPx']
        elif kind == 'page_overflow_max_px':
            geometry = self.page.evaluate(_GEOMETRY)
            overflow = geometry['docWidth'] - geometry['clientWidth']
            entry['actual'] = {'overflowPx': overflow, **geometry}
            entry['expected'] = f'<= {check["maxPx"]}px'
            entry['ok'] = overflow <= check['maxPx']
        elif kind == 'element_exists':
            found = self.page.evaluate('(sel) => !!document.querySelector(sel)', check['selector'])
            entry['actual'] = {'found': found}
            entry['expected'] = 'exists'
            entry['ok'] = bool(found)
        elif kind == 'element_rect_px':
            value = self._element_metric(
                check['selector'],
                f"() => {{ const r = el.getBoundingClientRect(); return r['{check['field']}']; }}")
            entry['actual'] = value
            entry['expected'] = f"{check['field']} {check['op']} {check['value']}"
            entry['ok'] = value is not None and _apply(check['op'], value, check['value'])
        elif kind in ('element_clip_px', 'element_clip_px_max'):
            axis = check.get('axis', 'horizontal')
            expr = ("() => el.scrollWidth - el.clientWidth" if axis == 'horizontal'
                    else "() => el.scrollHeight - el.clientHeight")
            value = self._element_metric(check['selector'], expr)
            entry['actual'] = value
            if kind == 'element_clip_px':
                entry['expected'] = f'{axis} clip >= {check["minPx"]}px'
                entry['ok'] = value is not None and value >= check['minPx']
            else:
                entry['expected'] = f'{axis} clip <= {check["maxPx"]}px'
                entry['ok'] = value is not None and value <= check['maxPx']
        elif kind == 'element_exceeds_parent_px':
            value = self._element_metric(check['selector'], """() => {
              const r = el.getBoundingClientRect();
              const p = el.parentElement ? el.parentElement.getBoundingClientRect() : r;
              return Math.max(r.right - p.right, p.left - r.left);
            }""")
            entry['actual'] = value
            entry['expected'] = f'exceeds parent >= {check["minPx"]}px'
            entry['ok'] = value is not None and value >= check['minPx']
        elif kind == 'element_inside_viewport':
            value = self.page.evaluate("""([sel, margin]) => {
              const el = document.querySelector(sel);
              if (!el) return null;
              const r = el.getBoundingClientRect();
              return {left: r.left, right: r.right, top: r.top, bottom: r.bottom,
                      inside: r.left >= -margin && r.right <= window.innerWidth + margin
                              && r.top >= -margin && r.bottom <= window.innerHeight + margin};
            }""", [check['selector'], check.get('marginPx', 2)])
            entry['actual'] = value
            entry['expected'] = f'inside viewport ±{check.get("marginPx", 2)}px'
            entry['ok'] = bool(value and value['inside'])
        elif kind == 'computed_style_equals':
            value = self._element_metric(
                check['selector'], f"() => getComputedStyle(el).getPropertyValue('{check['property']}').trim()")
            entry['actual'] = value
            entry['expected'] = check['value']
            entry['ok'] = value == check['value']
        elif kind == 'computed_style_in':
            value = self._element_metric(
                check['selector'], f"() => getComputedStyle(el).getPropertyValue('{check['property']}').trim()")
            entry['actual'] = value
            entry['expected'] = f'in {check["values"]}'
            entry['ok'] = value in check['values']
        elif kind == 'unclamped_exceeds':
            # Independent proof that a CSS clamp (line-clamp / fixed height) is
            # really cutting content: render the same markup at the same width
            # with the clamp removed and compare heights.
            outcome = self.page.evaluate("""([sel, minPx]) => {
              const el = document.querySelector(sel);
              if (!el) return {ok: false, reason: 'missing element'};
              const clone = el.cloneNode(true);
              clone.removeAttribute('id');
              clone.style.cssText = 'position:absolute;left:-99999px;top:0;visibility:hidden;display:block;' +
                'width:' + el.clientWidth + 'px;overflow:visible;-webkit-line-clamp:unset;';
              document.body.appendChild(clone);
              const full = Math.round(clone.getBoundingClientRect().height);
              clone.remove();
              const shown = Math.round(el.getBoundingClientRect().height);
              return {ok: (full - shown) >= minPx, unclampedHeight: full, renderedHeight: shown,
                      clientHeight: el.clientHeight, scrollHeight: el.scrollHeight};
            }""", [check['selector'], check.get('minPx', 8)])
            entry['actual'] = outcome
            entry['expected'] = f'unclamped height exceeds rendered height by >= {check.get("minPx", 8)}px'
            entry['ok'] = bool(outcome.get('ok'))
        elif kind == 'covered_points':
            outcome = self.page.evaluate(_COVERED, [check['target'], check['cover']])
            entry['actual'] = outcome
            entry['expected'] = f'all 5 points hit {check["cover"]}'
            entry['ok'] = bool(outcome.get('ok'))
        elif kind == 'element_visible_fraction':
            value = self.page.evaluate("""selector => {
              const el=document.querySelector(selector); if (!el) return null;
              const r=el.getBoundingClientRect();
              let x1=Math.max(0,r.left), x2=Math.min(document.documentElement.clientWidth,r.right);
              let y1=Math.max(0,r.top), y2=Math.min(document.documentElement.clientHeight,r.bottom);
              for (let p=el.parentElement; p && p !== document.scrollingElement; p=p.parentElement) {
                const s=getComputedStyle(p), b=p.getBoundingClientRect();
                if (['auto','scroll','hidden','clip'].includes(s.overflowX)) {x1=Math.max(x1,b.left+p.clientLeft);x2=Math.min(x2,b.left+p.clientLeft+p.clientWidth);}
                if (['auto','scroll','hidden','clip'].includes(s.overflowY)) {y1=Math.max(y1,b.top+p.clientTop);y2=Math.min(y2,b.top+p.clientTop+p.clientHeight);}
              }
              return r.width*r.height ? Math.max(0,x2-x1)*Math.max(0,y2-y1)/(r.width*r.height) : 0;
            }""", check['selector'])
            entry['actual'] = value
            entry['expected'] = f"visible fraction {check['op']} {check['value']}"
            entry['ok'] = value is not None and _apply(check['op'], value, check['value'])
        elif kind == 'element_index_less_than':
            value = self.page.evaluate(
                '(sel) => [...document.querySelectorAll("body *")].indexOf(document.querySelector(sel))',
                check['selector'])
            entry['actual'] = value
            entry['expected'] = f'index < {check["value"]}'
            entry['ok'] = value >= 0 and value < check['value']
        elif kind == 'element_index_greater_than':
            value = self.page.evaluate(
                '(sel) => [...document.querySelectorAll("body *")].indexOf(document.querySelector(sel))',
                check['selector'])
            entry['actual'] = value
            entry['expected'] = f'index > {check["value"]}'
            entry['ok'] = value > check['value']
        elif kind == 'total_elements_at_least':
            value = self.page.evaluate('() => document.querySelectorAll("body *").length')
            entry['actual'] = value
            entry['expected'] = f'>= {check["value"]}'
            entry['ok'] = value >= check['value']
        elif kind == 'server_delay_at_least':
            entries = [item for item in self.request_log()
                       if item.get('path') == check['path'] and item.get('status', 0) == 200]
            best = max((item.get('delayMs', 0) for item in entries), default=None)
            entry['actual'] = {'requests': len(entries), 'maxDelayMs': best}
            entry['expected'] = f'>= {check["minDelayMs"]}ms'
            entry['ok'] = best is not None and best >= check['minDelayMs']
        elif kind == 'js_metric':
            value = self.page.evaluate(f'() => ({check["expr"]})')
            entry['actual'] = value
            entry['expected'] = f'{check["expr"]} {check["op"]} {check["value"]}'
            entry['ok'] = _apply(check['op'], value, check['value'])
        else:
            raise ValueError(f'未知 fixture check 类型：{kind}')


def apply_load_condition(page, url, condition: dict[str, Any], timeouts: dict[str, int]):
    """Apply the manifest's load/action condition to a raw validation page."""
    wait_ms = timeouts.get('ready', 10000)
    page.goto(url, wait_until='domcontentloaded', timeout=timeouts.get('nav', 20000))
    if condition.get('scrollToTrigger'):
        # Drive the same interaction the lazy-growth case documents: scroll until
        # the page reports it has appended content.
        for _ in range(12):
            page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
            page.wait_for_timeout(150)
            if page.evaluate('document.documentElement.getAttribute("data-fixture-ready") === "1"'):
                break
    if condition.get('waitReady'):
        try:
            page.wait_for_selector('html[data-fixture-ready="1"]', timeout=wait_ms, state='attached')
        except Exception:
            # Reported by the per-check results; the caller records invalid_fixture.
            pass
    selector = condition.get('waitForSelector')
    if selector:
        try:
            page.wait_for_selector(selector, timeout=wait_ms)
        except Exception:
            pass
    extra = int(condition.get('extraWaitMs') or 0)
    if extra:
        page.wait_for_timeout(extra)
    else:
        page.wait_for_timeout(120)


def strip_volatile(value):
    """Kept for symmetry with scoring: validation evidence is stored verbatim."""
    return value


def normalize_warning_patterns(patterns):
    return [re.compile(pattern) for pattern in patterns or []]
