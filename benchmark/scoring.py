"""Scoring for the CodePilot web-layout benchmark.

Matching model (kept explicit on purpose, see cases/cases.json "grading"):

- one-to-one expectation matching: an expectation is satisfied by at most one
  reported finding; extra matching findings are duplicates and never add TP;
- a match requires: rule id in the expectation's allowed set, target match
  (document-level overflow never matches an element selector), the viewport
  covered by the finding (``affectedViewports`` first, ``viewport.id`` as
  fallback) and a reliability level inside the allowed set;
- located but wrong reliability level => ``level_error``: it counts as a FN in
  the strict statistics and is *not* additionally counted as FP;
- an unmatched finding is a clue when it matches ``allowed_clues``, otherwise a
  false positive; forbidden findings are reported as violations inside the FP
  list so they are counted exactly once;
- ``unknown`` rule status never counts as a detection: the unmet expectation
  stays a FN but is tagged with the evidence-gap reason.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
try:
    from . import root_scoring
except ImportError:
    import root_scoring

STRATEGY = 'current'
FAILED_STATUSES = ('failed', 'timeout', 'cancelled')
# Scan warnings are prefixed with the viewport label, so a warning can be
# attributed to the viewport that produced it. Warnings without a label are
# generic and apply to the whole scan.
VIEWPORT_LABELS = {
    'desktop-1440': '桌面 1440', 'desktop-1280': '桌面 1280', 'desktop-1024': '桌面 1024',
    'mobile-390': '手机 390', 'mobile-375': '手机 375',
}


# --------------------------------------------------------------------------- #
# manifest
# --------------------------------------------------------------------------- #
def load_manifest(path):
    path = Path(path)
    manifest = json.loads(path.read_text(encoding='utf-8'))
    # Additive sidecars preserve the original twenty cases byte-for-byte.
    if path.name == 'cases.json':
        extra = path.with_name('additional_cases.json')
        if extra.exists():
            additions = json.loads(extra.read_text(encoding='utf-8'))
            existing = {c['case_id'] for c in manifest['cases']}
            if any(c['case_id'] in existing for c in additions['cases']):
                raise ValueError('Additional case IDs must be unique')
            manifest['cases'].extend(additions['cases'])
            manifest['extensionVersion'] = additions['version']
        roots = path.with_name('root_labels.json')
        if roots.exists():
            root_annotations = json.loads(roots.read_text(encoding='utf-8'))
            manifest['rootLabels'] = root_annotations['labels']
            manifest['rootLabelReviewStatus'] = root_annotations.get('reviewStatus', 'unspecified')
    return manifest


def iter_cases(manifest, selected=None):
    cases = sorted(manifest['cases'], key=lambda c: c['order'])
    if not selected:
        return cases
    wanted = set(selected)
    return [case for case in cases if case['case_id'] in wanted]


def case_entry(case, viewport_id):
    entry = (case.get('viewports') or {}).get(viewport_id)
    if entry:
        return entry
    raise KeyError(f'{case["case_id"]} 缺少视口 {viewport_id} 的标注')


# --------------------------------------------------------------------------- #
# finding normalisation
# --------------------------------------------------------------------------- #
def finding_viewports(finding):
    ids = {v.get('id') for v in (finding.get('affectedViewports') or []) if isinstance(v, dict) and v.get('id')}
    if ids:
        return ids
    viewport_id = (finding.get('viewport') or {}).get('id')
    return {viewport_id} if viewport_id else set()


def finding_target_kind(finding):
    if finding.get('ruleId') == 'page-horizontal-overflow' or finding.get('rootCause') == 'document-overflow':
        return 'document'
    return 'selector'


def finding_key(finding):
    """Normalised issue identity used for stability comparison and reports."""
    kind = finding_target_kind(finding)
    target = 'document' if kind == 'document' else (finding.get('selector') or '?')
    return f'{finding.get("ruleId")}@{target}'


def target_matches(expected_target, finding):
    target = expected_target or {'kind': 'any'}
    kind = target.get('kind', 'any')
    if kind == 'any':
        return True
    if kind == 'document':
        return finding_target_kind(finding) == 'document'
    if kind == 'selector':
        return (finding_target_kind(finding) == 'selector'
                and finding.get('selector') == target.get('selector'))
    raise ValueError(f'未知目标类型：{kind}')


def rule_matches(rule_ids, finding):
    rule_ids = rule_ids or []
    return '*' in rule_ids or finding.get('ruleId') in rule_ids


def _reliability_rank(value):
    return {'suspected': 1, 'confirmed': 2}.get(value, 0)


# --------------------------------------------------------------------------- #
# coverage assertions
# --------------------------------------------------------------------------- #
def _unknown_rules(coverage):
    unknown = set()
    for entry in coverage or []:
        for rule_id, status in (entry.get('rules') or {}).items():
            if status == 'unknown':
                unknown.add(rule_id)
    return sorted(unknown)


def is_real_snapshot(entry):
    """A skipped scroll attempt (sampled=false) is not a rule evaluation.

    The engine records skipped attempts in coverage with placeholder statuses;
    counting those as "unknown rule results" inflates the unknown share and makes
    it incomparable with runs that had no skip entries.
    """
    return entry.get('sampled') is not False


def _unknown_reasons(entry):
    reasons = []
    readiness = entry.get('readiness') or {}
    if readiness.get('stable') is False:
        reasons.append('unstable')
    if entry.get('truncated'):
        reasons.append('truncated')
    if entry.get('failedRequests'):
        reasons.append('resource-failure')
    if entry.get('coverageStatus') == 'insufficient':
        reasons.append('insufficient-coverage')
    if (entry.get('sampleScope') or {}).get('kind') == 'internal':
        reasons.append('internal-scope')
    if entry.get('sampled') is False:
        reasons.append('skipped-attempt')
    return reasons


def warnings_for_viewport(warnings, viewport_id):
    mine = VIEWPORT_LABELS.get(viewport_id)
    other_labels = {label for vid, label in VIEWPORT_LABELS.items() if vid != viewport_id}
    return [warning for warning in (warnings or [])
            if not any(warning.startswith(label) for label in other_labels)]


# Rules whose *negative* conclusion is measured on the whole document rather than
# on the region that happened to be sampled. A stable, non-truncated snapshot
# judges them even when some internal region was not scrolled to.
# Everything else (media, resources, text/clip/box/table/occlusion/bounds) can
# still be hidden inside an unchecked region, so their negatives stay "unknown in
# sampled scope" and the report says "part of the page was not checked" instead of
# claiming the page is fine.
WHOLE_DOCUMENT_RULES = ('page-horizontal-overflow', 'reduced-motion')


def coverage_expression(record):
    """Split "conclusions inside the sampled scope" from "page coverage status"."""
    coverage = record.get('coverage') or []
    judged, unknown_in_scope, unchecked = [], [], []
    partial = False
    for entry in coverage:
        if not is_real_snapshot(entry):
            continue
        reasons = _unknown_reasons(entry)
        scope = entry.get('sampleScope') or {}
        if 'insufficient-coverage' in reasons or scope.get('kind') == 'internal':
            partial = True
            target = scope.get('target') or scope.get('containerId')
            label = target or '（页面级覆盖不足，未定位具体容器）'
            if label not in unchecked:
                unchecked.append(label)
        for rule, status in (entry.get('rules') or {}).items():
            if status != 'unknown':
                if rule not in judged:
                    judged.append(rule)
                continue
            stable = (entry.get('readiness') or {}).get('stable') is not False
            truncated = bool(entry.get('truncated'))
            if rule in WHOLE_DOCUMENT_RULES and stable and not truncated:
                if rule not in judged:
                    judged.append(rule)
            elif rule not in unknown_in_scope:
                unknown_in_scope.append(rule)
    expression = {
        'partialCoverage': partial,
        'uncheckedScopes': unchecked[:10],
        'judgedInSampledScope': sorted(judged),
        'unknownInSampledScope': sorted(unknown_in_scope),
        'message': ('部分区域未检查（内部滚动容器或覆盖不足），因此仅对已采样范围给出结论；'
                    '页面级宽度/动画等文档级否定结论仍然有效。'
                    if partial else '采样范围覆盖全部已记录位置。'),
    }
    return expression


def record_expression(record):
    """Coverage expression for a record, recomputed for older archives.

    Results archived before the sampled-scope split have no
    ``coverageExpression`` field; ``--rescore`` must still work on them.
    """
    expression = record.get('coverageExpression')
    if isinstance(expression, dict):
        return expression
    expression = coverage_expression(record)
    record['coverageExpression'] = expression
    return expression


def check_coverage(expected, scan, viewport_id=None):
    """Evaluate the manifest's expected_coverage block against the real scan."""
    # Scroll attempts without a snapshot are not samples. Keep their unknown
    # statuses separately for coverage diagnostics, never invent readiness.
    all_coverage = scan.get('coverage') or []
    coverage = [item for item in all_coverage if item.get('sampled', True)]
    warnings = warnings_for_viewport(scan.get('warnings') or [], viewport_id)
    checks = []

    def add(key, ok, actual, expected_value, note=''):
        checks.append({'key': key, 'ok': bool(ok), 'actual': actual,
                       'expected': expected_value, 'note': note})

    if 'minSamples' in expected:
        add('minSamples', len(coverage) >= expected['minSamples'], len(coverage), f">= {expected['minSamples']}")
    stable_flags = [bool((entry.get('readiness') or {}).get('stable')) for entry in coverage]
    if 'stable' in expected:
        if expected['stable']:
            add('stable', bool(stable_flags) and all(stable_flags), stable_flags, 'all samples stable')
        else:
            minimum = int(expected.get('unstableSamplesMin', 1))
            unstable = sum(1 for flag in stable_flags if not flag)
            add('unstableSamplesMin', unstable >= minimum, {'unstableSamples': unstable, 'flags': stable_flags},
                f'>= {minimum} unstable sample(s)')
    if 'truncated' in expected:
        flags = [bool(entry.get('truncated')) for entry in coverage]
        ok = (any(flags) if expected['truncated'] else not any(flags))
        add('truncated', ok, flags, str(expected['truncated']))
    if 'elementsEquals' in expected:
        counts = [entry.get('elements') for entry in coverage]
        add('elementsEquals', all(count == expected['elementsEquals'] for count in counts),
            counts, f"all == {expected['elementsEquals']}")
    if 'elementsMin' in expected or 'elementsMax' in expected:
        counts = [entry.get('elements') for entry in coverage]
        low, high = expected.get('elementsMin'), expected.get('elementsMax')
        ok = bool(counts) and all(
            (low is None or (count is not None and count >= low))
            and (high is None or (count is not None and count <= high)) for count in counts)
        add('elementsRange', ok, counts, f'每样本元素数在 [{low}, {high}] 内')
    if 'unknownRulesMin' in expected:
        unknown = _unknown_rules(all_coverage)
        add('unknownRulesMin', len(unknown) >= expected['unknownRulesMin'], unknown,
            f">= {expected['unknownRulesMin']} unknown rule(s)")
    if 'maxScrollYAtLeast' in expected:
        scrolls = [entry.get('scrollY') for entry in coverage]
        best = max([value for value in scrolls if value is not None], default=None)
        add('maxScrollYAtLeast', best is not None and best >= expected['maxScrollYAtLeast'], scrolls,
            f">= {expected['maxScrollYAtLeast']}px")
    if 'coverageInsufficient' in expected:
        insufficient = any(c.get('coverageStatus') == 'insufficient' or c.get('truncated') for c in all_coverage)
        add('coverageInsufficient', insufficient == expected['coverageInsufficient'], insufficient, expected['coverageInsufficient'])
    if 'internalSamplesMin' in expected:
        internal_samples = sum(c.get('sampleScope', {}).get('kind') == 'internal' for c in coverage)
        add('internalSamplesMin', internal_samples >= expected['internalSamplesMin'], internal_samples, expected['internalSamplesMin'])
    for pattern in expected.get('warningsMatch') or []:
        hit = [warning for warning in warnings if pattern in warning]
        add(f'warningsMatch:{pattern}', bool(hit), hit[:2], f'warning contains "{pattern}"')
    for pattern in expected.get('warningsAbsent') or []:
        hit = [warning for warning in warnings if pattern in warning]
        add(f'warningsAbsent:{pattern}', not hit, hit[:2], f'no warning contains "{pattern}"')
    return checks


# --------------------------------------------------------------------------- #
# one record = one (case, viewport, repeat)
# --------------------------------------------------------------------------- #
def score_record(case, viewport_id, scan, findings, fixture, repeat, strategy=STRATEGY):
    entry = case_entry(case, viewport_id)
    status = scan.get('status')
    # Only evidence that covers THIS viewport belongs to this record: a finding
    # merged across viewports (affectedViewports) is scored once per covered
    # viewport, and a finding from another viewport is never counted as this
    # viewport's false positive.
    actual = [finding for finding in (findings or [])
              if viewport_id in finding_viewports(finding)]
    viewport_coverage = [item for item in (scan.get('coverage') or [])
                         if item.get('viewport') == viewport_id]
    scan_view = {**scan, 'coverage': viewport_coverage}
    record = {
        'case_id': case['case_id'],
        'order': case['order'],
        'title': case['title'],
        'category': case['category'],
        'mechanism': case.get('mechanism'),
        'viewport': viewport_id,
        'repeat': repeat,
        'strategy': strategy,
        'scanId': scan.get('id'),
        'scanStatus': status,
        'scanFailed': status in FAILED_STATUSES,
        'scanTimeout': status == 'timeout',
        'fixtureValid': bool(fixture.get('ok')),
        'fixture': fixture,
        'warnings': scan.get('warnings') or [],
        'findingsCount': len(findings or []),
        'viewportFindings': len(actual),
        'expectations': [],
        'fps': [],
        'clueHits': [],
        'forbiddenViolations': [],
        'duplicates': 0,
        'unconfirmedMatches': 0,
        'levelErrors': 0,
        'coverageChecks': [],
        'issueSet': sorted({finding_key(f) for f in actual}),
        'timings': scan.get('timings') or {},
        'performanceClass':case.get('performanceClass', 'dense' if case['case_id'].startswith('20-') else 'ordinary'),
        'coverage': viewport_coverage,
        'screenshots': [s for s in (scan.get('screenshots') or []) if s.get('viewport') == viewport_id],
    }
    record['coverageChecks'] = check_coverage(entry.get('expectedCoverage') or {}, scan_view, viewport_id)
    record['coverageExpression'] = coverage_expression(record)

    consumed = set()
    for expectation in entry.get('expectedFindings') or []:
        allowed = set(expectation.get('allowedReliability') or ['confirmed'])
        matches = [
            (index, finding) for index, finding in enumerate(actual)
            if rule_matches(expectation.get('ruleIds'), finding)
            and target_matches(expectation.get('target'), finding)
            and viewport_id in finding_viewports(finding)
        ]
        good = [(index, finding) for index, finding in matches
                if finding.get('reliability') in allowed]
        # Prefer the strongest evidence: a confirmed finding satisfies an
        # expectation even when a weaker suspected finding for the same root
        # cause was reported first.
        good.sort(key=lambda item: _reliability_rank(item[1].get('reliability')), reverse=True)
        outcome = {
            'id': expectation['id'],
            'ruleIds': expectation.get('ruleIds'),
            'target': expectation.get('target'),
            'allowedReliability': sorted(allowed),
            'rationale': expectation.get('rationale', ''),
            'outcome': 'fn',
            'matchedRuleId': None,
            'matchedReliability': None,
            'matchedSeverity': None,
            'affectedViewports': None,
            'viewportEvidence': None,
            'duplicateCount': 0,
            'evidenceGap': None,
            'reason': None,
        }
        if good:
            index, finding = good[0]
            consumed.add(index)
            for extra_index, _ in good[1:]:
                consumed.add(extra_index)
            per_viewport = [item for item in (finding.get('evidence') or {}).get('perViewport') or []
                            if (item.get('viewport') or {}).get('id') == viewport_id]
            outcome.update(outcome='tp', matchedRuleId=finding.get('ruleId'),
                           matchedReliability=finding.get('reliability'),
                           matchedSeverity=finding.get('severity'),
                           affectedViewports=sorted(finding_viewports(finding)),
                           viewportEvidence=per_viewport[:1] or None,
                           duplicateCount=len(good) - 1,
                           reason='命中允许的规则、目标与可靠性。')
            if finding.get('reliability') != 'confirmed':
                record['unconfirmedMatches'] += 1
        elif matches:
            index, finding = matches[0]
            consumed.add(index)
            outcome.update(outcome='level_error', matchedRuleId=finding.get('ruleId'),
                           matchedReliability=finding.get('reliability'),
                           reason=f'定位正确但可靠性为 {finding.get("reliability")}，不在允许范围 {sorted(allowed)}。')
            record['levelErrors'] += 1
        else:
            unknown = _unknown_rules(record['coverage'])
            gap_rules = [rule_id for rule_id in (expectation.get('ruleIds') or []) if rule_id in unknown]
            if gap_rules:
                outcome['evidenceGap'] = f'规则 {", ".join(gap_rules)} 状态为 unknown（未稳定/截断/资源失败）。'
                outcome['reason'] = '未检出，但存在证据不足原因（unknown 不计为正确检出）。'
            else:
                outcome['reason'] = '未检出。'
        record['expectations'].append(outcome)

    record['duplicates'] = sum(item['duplicateCount'] for item in record['expectations'])

    clues = entry.get('allowedClues') or []
    forbidden = entry.get('forbiddenFindings') or []
    for index, finding in enumerate(actual):
        if index in consumed:
            continue
        if any(rule_matches(clue.get('ruleIds'), finding)
               and target_matches(clue.get('target') or {'kind': 'any'}, finding)
               and _reliability_rank(finding.get('reliability')) <= _reliability_rank(clue.get('maxReliability', 'suspected'))
               for clue in clues):
            record['clueHits'].append({
                'ruleId': finding.get('ruleId'), 'selector': finding.get('selector'),
                'reliability': finding.get('reliability'), 'severity': finding.get('severity'),
                'reason': next((clue.get('reason') for clue in clues
                                if rule_matches(clue.get('ruleIds'), finding)), ''),
            })
            continue
        violation = [item for item in forbidden
                     if rule_matches(item.get('ruleIds'), finding)
                     and target_matches(item.get('target') or {'kind': 'any'}, finding)
                     and (not item.get('reliability') or finding.get('reliability') in item['reliability'])]
        entry_fp = {
            'ruleId': finding.get('ruleId'), 'selector': finding.get('selector'),
            'reliability': finding.get('reliability'), 'severity': finding.get('severity'),
            'forbidden': bool(violation),
            'reason': violation[0].get('reason') if violation else '未在标注中出现，也不属于允许线索。',
        }
        record['fps'].append(entry_fp)
        if violation:
            record['forbiddenViolations'].append(entry_fp)
    return record


# --------------------------------------------------------------------------- #
# aggregation
# --------------------------------------------------------------------------- #
def _rate(numerator, denominator):
    if not denominator:
        return None
    return round(numerator / denominator, 4)


def _safe_div(numerator, denominator):
    return None if not denominator else numerator / denominator


def _f1(precision, recall):
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def metrics_for(records):
    usable = [r for r in records if r['fixtureValid'] and not r['scanFailed']]
    invalid = [r for r in records if not r['fixtureValid']]
    failed = [r for r in records if r['scanFailed']]

    strict_tp = strict_fp = 0
    clue_tp = clue_fp = 0
    strict_fn = 0
    clue_fn = 0
    level_errors = 0
    unconfirmed = 0
    expectations_total = 0
    duplicates = 0
    unknown_expectations = 0
    legit_samples = 0
    legit_fp_any = 0
    legit_fp_confirmed = 0
    boundary_samples = 0
    boundary_pass = 0
    unknown_entries = 0
    rule_entries = 0
    skipped_entries = 0
    document_judged_entries = 0
    unknown_in_partial = 0
    partial_coverage_records = 0
    unknown_reason_counts = {}

    for record in usable:
        expectations_total += len(record['expectations'])
        duplicates += record['duplicates']
        for expectation in record['expectations']:
            if expectation['outcome'] == 'tp':
                clue_tp += 1
                if expectation['matchedReliability'] == 'confirmed':
                    strict_tp += 1
                else:
                    unconfirmed += 1
                    strict_fn += 1
            elif expectation['outcome'] == 'level_error':
                level_errors += 1
                strict_fn += 1
                clue_fn += 1
            else:
                strict_fn += 1
                clue_fn += 1
                if expectation['evidenceGap']:
                    unknown_expectations += 1
        for fp in record['fps']:
            clue_fp += 1
            if fp['reliability'] == 'confirmed':
                strict_fp += 1

        if record['category'] in ('legit', 'valid'):
            # 'valid' is the additive-manifest name for legal-looking cases; they
            # must be part of the false-positive denominator too.
            legit_samples += 1
            if record['fps']:
                legit_fp_any += 1
            if any(fp['reliability'] == 'confirmed' for fp in record['fps']):
                legit_fp_confirmed += 1
        if record['category'] == 'boundary':
            boundary_samples += 1
            if record['coverageChecks'] and all(check['ok'] for check in record['coverageChecks']):
                boundary_pass += 1

        for entry in record['coverage']:
            if not is_real_snapshot(entry):
                skipped_entries += 1
                continue
            reasons = _unknown_reasons(entry)
            stable = (entry.get('readiness') or {}).get('stable') is not False
            truncated = bool(entry.get('truncated'))
            for rule, status in (entry.get('rules') or {}).items():
                rule_entries += 1
                if status != 'unknown':
                    continue
                if rule in WHOLE_DOCUMENT_RULES and stable and not truncated:
                    # Document-level negative is still valid even when some
                    # internal region was not checked: judge it in sampled scope,
                    # do not count it as unknown.
                    document_judged_entries += 1
                    continue
                unknown_entries += 1
                if reasons:
                    unknown_in_partial += 1
            for reason in reasons:
                unknown_reason_counts[reason] = unknown_reason_counts.get(reason, 0) + 1
        if record_expression(record)['partialCoverage']:
            partial_coverage_records += 1

    strict_precision = _rate(strict_tp, strict_tp + strict_fp)
    strict_recall = _rate(strict_tp, strict_tp + strict_fn)
    clue_precision = _rate(clue_tp, clue_tp + clue_fp)
    clue_recall = _rate(clue_tp, clue_tp + clue_fn)

    return {
        'records': len(records),
        'usableRecords': len(usable),
        'invalidFixtureRecords': len(invalid),
        'scanFailedRecords': len(failed),
        'scanTimeoutRecords': sum(1 for r in failed if r['scanTimeout']),
        'expectationTotal': expectations_total,
        'confirmedOnly': {
            'tp': strict_tp,
            'fp': strict_fp,
            'fn': strict_fn,
            'precision': strict_precision,
            'recall': strict_recall,
            'f1': _f1(strict_precision, strict_recall),
            'note': '只有 confirmed 等级的命中计入 TP；suspected 命中记为未检出（unconfirmedMatch），等级错误的命中记为 level_error 并计入 FN，不重复计为 FP。',
        },
        'clueLevel': {
            'tp': clue_tp,
            'fp': clue_fp,
            'fn': clue_fn,
            'precision': clue_precision,
            'recall': clue_recall,
            'f1': _f1(clue_precision, clue_recall),
            'note': 'confirmed + suspected 都算检出，用于度量“线索层面”的召回。',
        },
        'levelErrors': level_errors,
        'unconfirmedMatches': unconfirmed,
        'duplicates': duplicates,
        'unknownExpectations': unknown_expectations,
        'legitFalsePositive': {
            'samples': legit_samples,
            'samplesWithAnyFinding': legit_fp_any,
            'samplesWithConfirmedFinding': legit_fp_confirmed,
            'rateConfirmed': _rate(legit_fp_confirmed, legit_samples),
            'rateAny': _rate(legit_fp_any, legit_samples),
        },
        'boundaryExpression': {
            'samples': boundary_samples,
            'passed': boundary_pass,
            'rate': _rate(boundary_pass, boundary_samples),
        },
        'unknownRules': {
            'unknownEntries': unknown_entries,
            'totalRuleEntries': rule_entries,
            'ratio': _rate(unknown_entries, rule_entries),
            'reasons': unknown_reason_counts,
            'skippedCoverageEntries': skipped_entries,
            'documentScopeJudgedEntries': document_judged_entries,
            'unknownInsidePartialCoverage': unknown_in_partial,
            'partialCoverageRecords': partial_coverage_records,
            'note': ('unknown 只统计“已采样范围内仍无法判定”的规则；'
                     '稳定的文档级规则（页面级横向溢出/动画）在部分区域未检查时仍按已判定处理。'
                     'reasons 按覆盖记录统计、一条记录可命中多个原因，因此不等于 unknown 规则条数。'),
        },
        'forbiddenViolations': sum(len(r['forbiddenViolations']) for r in usable),
        'clueHits': sum(len(r['clueHits']) for r in usable),
    }


def consistency_for(records):
    """Repeat-level stability per (case × viewport × strategy)."""
    groups = {}
    for record in records:
        if not (record['fixtureValid'] and not record['scanFailed']):
            continue
        key = (record['case_id'], record['viewport'], record['strategy'])
        groups.setdefault(key, []).append(record)
    output = []
    for (case_id, viewport_id, strategy), items in sorted(groups.items()):
        items = sorted(items, key=lambda r: r['repeat'])
        pass_flags = []
        for record in items:
            expected_ok = all(expectation['outcome'] == 'tp' for expectation in record['expectations'])
            clean = expected_ok and not record['forbiddenViolations'] and not record['fps']
            pass_flags.append({
                'repeat': record['repeat'],
                'expectedOk': expected_ok,
                'noFalsePositive': not record['fps'],
                'clean': clean,
                'issueSet': record['issueSet'],
                'unstable': any((entry.get('readiness') or {}).get('stable') is False
                                for entry in record['coverage']),
            })
        jaccards = []
        for index in range(len(pass_flags)):
            for other in range(index + 1, len(pass_flags)):
                jaccards.append(_jaccard(pass_flags[index]['issueSet'], pass_flags[other]['issueSet']))
        output.append({
            'caseId': case_id,
            'viewport': viewport_id,
            'strategy': strategy,
            'repeats': len(items),
            'expectedPassRate': _rate(sum(1 for flag in pass_flags if flag['expectedOk']), len(pass_flags)),
            'cleanRate': _rate(sum(1 for flag in pass_flags if flag['clean']), len(pass_flags)),
            'unstableRate': _rate(sum(1 for flag in pass_flags if flag['unstable']), len(pass_flags)),
            'issueSetJaccard': {
                'mean': round(sum(jaccards) / len(jaccards), 4) if jaccards else None,
                'min': min(jaccards) if jaccards else None,
                'pairs': len(jaccards),
                'note': '两轮均为空集时记为 1；空一致性必须与准确性指标一起解读。',
            },
            'issueSets': [flag['issueSet'] for flag in pass_flags],
        })
    return output


def _jaccard(first, second):
    a, b = set(first), set(second)
    if not a and not b:
        return 1.0
    return round(len(a & b) / len(a | b), 4)


def _percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(fraction * len(ordered)))
    return ordered[rank - 1]


def _stats(values, unit='ms'):
    clean = [value for value in values if isinstance(value, (int, float))]
    if not clean:
        return {'samples': 0, 'median': None, 'p95': None, 'unit': unit,
                'note': 'unavailable：本轮没有任何样本取得该阶段耗时，未填 0。'}
    return {
        'samples': len(clean),
        'median': round(_percentile(clean, 0.5), 2),
        'p95': round(_percentile(clean, 0.95), 2),
        'min': round(min(clean), 2),
        'max': round(max(clean), 2),
        'unit': unit,
        'method': 'nearest-rank：排序后取第 ceil(p*n) 个样本，中位数 p=0.5，P95 p=0.95。',
    }


def performance_for(records):
    total_wall, queue, scan_total, persist = [], [], [], []
    navigation, stability, snapshot, screenshot, rules, sample_total = [], [], [], [], [], []
    context, page_setup = [], []
    deep_css, scroll_wait, candidate_counts, sampling_ratios = [], [], [], []
    internal_scroll, occlusion_probe = [], []
    scans, scan_records = {}, {}
    startups = {}
    unavailable = {'navigation': 0, 'stability': 0, 'snapshot': 0, 'screenshot': 0, 'rules': 0, 'persist': 0,
                   'context': 0, 'page': 0}
    for record in records:
        timings = record.get('timings') or {}
        if record.get('scanId'):
            scans.setdefault(record['scanId'], timings)
            scan_records.setdefault(record['scanId'], record)
        if timings.get('serviceInstanceId') and isinstance(timings.get('serviceStartupLaunchMs'), (int, float)):
            startups.setdefault(timings['serviceInstanceId'], timings['serviceStartupLaunchMs'])
        if isinstance(timings.get('queueMs'), (int, float)):
            queue.append(timings['queueMs'])
        else:
            queue.append(None)
        if isinstance(timings.get('totalMs'), (int, float)):
            scan_total.append(timings['totalMs'])
        else:
            scan_total.append(None)
        if isinstance(timings.get('persistMs'), (int, float)):
            persist.append(timings['persistMs'])
        else:
            unavailable['persist'] += 1
        wall = record.get('scanWallMs')
        total_wall.append(wall if isinstance(wall, (int, float)) else None)
        viewports = {item.get('viewport'): item for item in timings.get('viewports') or []}
        phase = viewports.get(record['viewport']) or {}
        internal_scroll.append(phase.get('internalScrollMs'))
        for name, bucket in (('navigationMs', navigation), ('stabilityMs', stability),
                             ('contextMs', context), ('pageMs', page_setup)):
            value = phase.get(name)
            if isinstance(value, (int, float)):
                bucket.append(value)
            else:
                unavailable[name.replace('Ms', '').lower()] += 1
        for sample in phase.get('samples') or []:
            deep_css.append(sample.get('deepCssMs'))
            scroll_wait.append(sample.get('readyMs'))
            sampling = sample.get('sampling') or {}
            candidate_counts.append(sampling.get('deepSampleCount'))
            sampling_ratios.append(sampling.get('deepSampleRatio'))
            occlusion_probe.append(sample.get('occlusionProbeMs'))
            for name, bucket in (('snapshotMs', snapshot), ('screenshotMs', screenshot),
                                 ('rulesMs', rules), ('totalMs', sample_total)):
                value = sample.get(name)
                if isinstance(value, (int, float)):
                    bucket.append(value)
                else:
                    unavailable[name.replace('Ms', '').replace('total', 'sample').lower()] += 1
    return {
        'serviceStartupLaunchMs':{**_stats(list(startups.values())), 'scope':'outside scan execution; once per service instance'},
        'scanStages': {name: _stats([t[name] for t in scans.values() if isinstance(t.get(name), (int, float))])
                       for name in ('browserLaunchMs', 'browserCloseMs', 'executionMs', 'mergeMs', 'summaryMs')},
        'scanWallMs': _stats([r.get('scanWallMs') for r in scan_records.values()]),
        'queueMs': _stats([t.get('queueMs') for t in scans.values()]),
        'scanTotalMs': _stats([t['totalMs'] for t in scans.values() if isinstance(t.get('totalMs'), (int, float))]),
        'deepCssMs':_stats(deep_css), 'scrollStabilityMs':_stats(scroll_wait),
        'internalScrollMs':_stats(internal_scroll), 'occlusionProbeMs':_stats(occlusion_probe),
        'deepSampleCount':_stats(candidate_counts, unit='elements'),
        'deepSampleRatio':_stats(sampling_ratios, unit='fraction'),
        'persistMs': _stats([t.get('persistMs') for t in scans.values()]),
        'contextMs': _stats(context),
        'pageMs': _stats(page_setup),
        'navigationMs': _stats(navigation),
        'stabilityMs': _stats(stability),
        'sampleTotalMs': _stats(sample_total),
        'snapshotMs': _stats(snapshot),
        'screenshotMs': _stats(screenshot),
        'rulesMs': _stats(rules),
        'unavailableCounts': unavailable,
        'notes': [
            'queueMs / totalMs / 阶段耗时来自 backend/scanner.py 的最小化插桩（只记录时间，不改变检测语义）。',
            'scanWallMs 是执行脚本观测到的从提交到终态的真实墙钟时间，含认证与轮询。',
            '缺失值记为 unavailable 并从统计中排除，绝不填 0。',
            'scanStages 按 scanId 去重统计任务级阶段；旧归档缺字段时为 unavailable。mergeMs 包含在 summaryMs 中，不可重复累加。',
            'executionBreakdown 是互不重叠的执行阶段；persistMs 与视口内采样阶段为嵌套诊断，不可再次加入阶段总和。最终数据库写入不包含在 totalMs/executionMs 中。',
        ],
    }


def performance_groups(records):
    groups = {}
    for axis, getter in (
        ('viewport', lambda r:r['viewport']),
        ('density', lambda r:r.get('performanceClass', 'ordinary')),
        ('browserMode', lambda r:(r.get('timings') or {}).get('browserMode', 'unavailable')),
    ):
        buckets = {}
        for record in records:
            buckets.setdefault(getter(record), []).append(record)
        groups[axis] = {name:performance_for(items) for name, items in buckets.items()}
    return groups


def summarize(records, manifest, run_meta):
    per_repeat = {}
    for record in records:
        per_repeat.setdefault(record['repeat'], []).append(record)
    repeat_metrics = {repeat: metrics_for(items) for repeat, items in sorted(per_repeat.items())}
    overall = metrics_for(records)
    usable = [r for r in records if r.get('fixtureValid') and not r.get('scanFailed')]
    located = sum(r.get('targetLocalization', {}).get('locatedTargets', 0) for r in usable)
    expected_targets = sum(r.get('targetLocalization', {}).get('expectedTargets', 0) for r in usable)
    return {
        'run': run_meta,
        'manifestVersion': manifest.get('manifestVersion'),
        'benchmark': manifest.get('benchmark'),
        'strategy': run_meta.get('strategy', STRATEGY),
        'metrics': overall,
        'ruleLevel':overall['confirmedOnly'],
        'rootCauseLevel':{**root_scoring.aggregate(records), 'labelReviewStatus':manifest.get('rootLabelReviewStatus', 'unavailable')},
        'performanceGroups':performance_groups(records),
        'evidenceCounts':{
            'confirmedTP':overall['confirmedOnly']['tp'],
            'suspected':sum(r.get('evidenceCounts', {}).get('suspected', 0) for r in records),
            'rejected':sum(r.get('evidenceCounts', {}).get('rejected', 0) for r in records),
            'coverageInsufficient':sum(any(c.get('coverageStatus') == 'insufficient' or c.get('truncated') for c in r.get('coverage', [])) for r in records),
        },
        'targetLocalization':{
            'locatedTargets':located, 'expectedTargets':expected_targets,
            'rate':_rate(located, expected_targets),
            'availableRecords':sum('targetLocalization' in r for r in usable),
            'definition':'Exact element-selector and rule match against authored element expectations, regardless of evidence level; document findings excluded.',
        },
        'perRepeat': {str(repeat): metrics for repeat, metrics in repeat_metrics.items()},
        'consistency': consistency_for(records),
        'performance': performance_for(records),
        'breaks': sorted({(r['case_id'], r['viewport']) for r in records
                          if r['expectations'] and any(e['outcome'] != 'tp' for e in r['expectations'])}),
    }


# --------------------------------------------------------------------------- #
# markdown report
# --------------------------------------------------------------------------- #
def _fmt(value, digits=2, suffix=''):
    if value is None:
        return 'N/A'
    if isinstance(value, float):
        return f'{value:.{digits}f}{suffix}'
    return f'{value}{suffix}'


def _pct(value):
    return 'N/A' if value is None else f'{value * 100:.1f}%'


def render_markdown(summary, records, manifest):
    meta = summary['run']
    metrics = summary['metrics']
    lines = []
    lines.append(f"# CodePilot 网页审查基准测试 · 首版运行结果（{meta.get('runId')}）")
    lines.append('')
    lines.append(f"- 基准：`{summary.get('benchmark')}` manifest `{summary.get('manifestVersion')}`")
    lines.append(f"- 策略：`{summary.get('strategy')}`；视口：{', '.join(meta.get('viewports') or [])}")
    lines.append(f"- 重复次数：{meta.get('repeat')}；案例数：{len(manifest['cases'])}；"
                 f"共 {metrics['records']} 个案例×视口×重复记录")
    lines.append(f"- 开始 / 结束：{meta.get('startedAt')} / {meta.get('finishedAt')}")
    lines.append(f"- 夹具服务：`{meta.get('fixtureBaseUrl')}`；应用：`{meta.get('appBaseUrl')}`")
    lines.append('')
    lines.append('## 一、检测准确性（严格：仅 confirmed 计入 TP）')
    lines.append('')
    strict = metrics['confirmedOnly']
    lines.append('| 指标 | 数值 |')
    lines.append('| --- | --- |')
    lines.append(f"| TP / FP / FN | {strict['tp']} / {strict['fp']} / {strict['fn']} |")
    lines.append(f"| Precision | {_pct(strict['precision'])} |")
    lines.append(f"| Recall | {_pct(strict['recall'])} |")
    lines.append(f"| F1 | {_fmt(strict['f1'], 3)} |")
    lines.append(f"| 预期缺陷总数 | {metrics['expectationTotal']} |")
    lines.append(f"| 其中 suspected 命中（不计入严格 TP） | {metrics['unconfirmedMatches']} |")
    lines.append(f"| 等级错误 level_error | {metrics['levelErrors']} |")
    lines.append(f"| 重复告警 duplicate（规则级） | {metrics['duplicates']} |")
    root_level = summary.get('rootCauseLevel') or {}
    if root_level:
        lines.append(f"| 重复告警 duplicate（根因级） | {root_level.get('duplicates', 'N/A')} |")
    lines.append('')
    lines.append(f"> {strict['note']}")
    lines.append('> 规则级 duplicate 是保留的原始口径（展示归并不会把它归零）；'
                 '根因级低于规则级说明部分同源症状被保守分开，**不能据此声称所有重复根因已消除**。')
    lines.append('')
    clue = metrics['clueLevel']
    lines.append('## 二、线索层面（confirmed + suspected 都算检出）')
    lines.append('')
    lines.append('| 指标 | 数值 |')
    lines.append('| --- | --- |')
    lines.append(f"| TP / FP / FN | {clue['tp']} / {clue['fp']} / {clue['fn']} |")
    lines.append(f"| Precision | {_pct(clue['precision'])} |")
    lines.append(f"| Recall | {_pct(clue['recall'])} |")
    lines.append(f"| F1 | {_fmt(clue['f1'], 3)} |")
    lines.append(f"| 允许线索命中（不计入缺陷） | {metrics['clueHits']} |")
    lines.append('')
    lines.append('## 三、合法布局误报')
    lines.append('')
    legit = metrics['legitFalsePositive']
    lines.append('| 指标 | 数值 |')
    lines.append('| --- | --- |')
    lines.append(f"| 合法样本数（`legit` + `valid`，案例×视口×重复） | {legit['samples']} |")
    lines.append(f"| 其中出现任意发现的样本 | {legit['samplesWithAnyFinding']} |")
    lines.append(f"| 其中出现确定缺陷的样本 | {legit['samplesWithConfirmedFinding']} |")
    lines.append(f"| 本轮合法样本误报情况 | 无误报" if not legit['samplesWithAnyFinding']
                 else f"| 本轮合法样本误报情况 | {legit['samplesWithAnyFinding']}/{legit['samples']} 个样本出现发现 |")
    lines.append('')
    lines.append(f"> 口径：本轮 {legit['samples']} 个合法样本未发现误报/确定缺陷。"
                 '这是**本基准样本集合内**的观察，不能扩展成生产总体误报率为零；'
                 '样本量、页面题材与交互状态都有限。')
    lines.append('')
    lines.append('## 四、边界表达与不确定性')
    lines.append('')
    boundary = metrics['boundaryExpression']
    unknown = metrics['unknownRules']
    lines.append('| 指标 | 数值 |')
    lines.append('| --- | --- |')
    lines.append(f"| 边界样本数 | {boundary['samples']} |")
    lines.append(f"| 边界表达通过率 | {_pct(boundary['rate'])}（{boundary['passed']}/{boundary['samples']}） |")
    lines.append(f"| 已采样范围内 unknown 占比 | {_pct(unknown['ratio'])}（{unknown['unknownEntries']}/{unknown['totalRuleEntries']}） |")
    lines.append(f"| 文档级规则在部分覆盖下仍判定 | {unknown['documentScopeJudgedEntries']} 条 |")
    lines.append(f"| 部分区域未检查的样本 | {unknown['partialCoverageRecords']} 条 |")
    lines.append(f"| 未检查范围内 unknown 规则 | {unknown['unknownInsidePartialCoverage']} 条 |")
    lines.append(f"| 跳过尝试（不计入分母） | {unknown['skippedCoverageEntries']} 条覆盖记录 |")
    lines.append(f"| unknown 原因分布（按覆盖记录，可重叠） | {unknown['reasons'] or 'N/A'} |")
    lines.append(f"| 因 unknown 未检出的预期缺陷 | {metrics['unknownExpectations']} |")
    lines.append(f"| forbidden_findings 违规 | {metrics['forbiddenViolations']} |")
    lines.append('')
    lines.append(f"> {unknown['note']}")
    lines.append('')
    partial = [record for record in records if record_expression(record)['partialCoverage']]
    lines.append('### 覆盖表达：部分区域未检查')
    lines.append('')
    if not partial:
        lines.append('本轮没有出现"部分区域未检查"的样本。')
    else:
        lines.append('这些样本只对**已采样范围**给出规则结论；未检查区域不会被当成正常，也不会被读成"发现问题"。')
        lines.append('')
        lines.append('| 案例 | 视口 | 重复 | 未检查范围 | 已判定规则数 | 范围内仍 unknown 的规则数 |')
        lines.append('| --- | --- | --- | --- | --- | --- |')
        for record in partial:
            expression = record['coverageExpression']
            scopes = ', '.join(expression['uncheckedScopes'][:3]) or '（未标注容器）'
            lines.append(f"| {record['case_id']} | {record['viewport']} | {record['repeat']} | {scopes} | "
                         f"{len(expression['judgedInSampledScope'])} | {len(expression['unknownInSampledScope'])} |")
    lines.append('')
    lines.append('## 五、执行完整性')
    lines.append('')
    lines.append('| 指标 | 数值 |')
    lines.append('| --- | --- |')
    lines.append(f"| 记录总数 | {metrics['records']} |")
    lines.append(f"| 可用记录 | {metrics['usableRecords']} |")
    lines.append(f"| invalid_fixture | {metrics['invalidFixtureRecords']} |")
    lines.append(f"| 扫描失败 | {metrics['scanFailedRecords']}（其中 timeout {metrics['scanTimeoutRecords']}） |")
    lines.append('')
    lines.append('> invalid_fixture 不计入 TP/FP/FN，单独计数；出现 invalid_fixture 或扫描失败时整轮结果为「不完整」。')
    lines.append('')
    lines.append('## 六、性能')
    lines.append('')
    perf = summary['performance']
    lines.append('| 阶段 | 样本 | 中位数 | P95 | 最小 | 最大 |')
    lines.append('| --- | --- | --- | --- | --- | --- |')
    for key, label in (('scanWallMs', '扫描墙钟（提交→终态）'), ('queueMs', '排队（createdAt→startedAt）'),
                       ('scanTotalMs', '扫描任务总耗时'), ('contextMs', '浏览器 context 创建'),
                       ('pageMs', '页面创建+初始化脚本'), ('navigationMs', '导航'),
                       ('stabilityMs', '稳定等待'), ('sampleTotalMs', '单次采样合计'),
                       ('snapshotMs', 'DOM 采样'), ('screenshotMs', '截图'), ('rulesMs', '规则计算'),
                       ('persistMs', '持久化累计')):
        block = perf[key]
        if not block.get('samples'):
            lines.append(f"| {label} | 0 | unavailable | unavailable | unavailable | unavailable |")
            continue
        lines.append(f"| {label} | {block['samples']} | {_fmt(block['median'])} ms | {_fmt(block['p95'])} ms | "
                     f"{_fmt(block.get('min'))} ms | {_fmt(block.get('max'))} ms |")
    lines.append('')
    lines.append(f"> {perf['notes'][0]}")
    lines.append(f"> {perf['notes'][1]}")
    lines.append(f"> {perf['notes'][2]}")
    lines.append('')
    lines.append('## 七、稳定性（案例×视口×策略）')
    lines.append('')
    lines.append('| 案例 | 视口 | 预期通过率 | 无 FP 率 | 未稳定率 | 问题集合 Jaccard（均值） | 重复 |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- |')
    for group in summary['consistency']:
        jaccard = group['issueSetJaccard']
        lines.append(f"| {group['caseId']} | {group['viewport']} | {_pct(group['expectedPassRate'])} | "
                     f"{_pct(group['cleanRate'])} | {_pct(group['unstableRate'])} | "
                     f"{_fmt(jaccard['mean'], 3)} | {group['repeats']} |")
    lines.append('')
    lines.append('> 问题集合按规范化 `ruleId@目标` 表示；两轮均为空集时 Jaccard 记为 1，必须与准确性指标一起解读。')
    lines.append('')
    lines.append('## 八、逐案例结果')
    lines.append('')
    lines.append('| 案例 | 视口 | 重复 | 夹具 | 扫描 | 预期 | 实际命中 | FP | 线索 | 重复告警 |')
    lines.append('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for record in sorted(records, key=lambda r: (r['order'], r['viewport'], r['repeat'])):
        expected_total = len(record['expectations'])
        matched = sum(1 for expectation in record['expectations'] if expectation['outcome'] == 'tp')
        matched_rules = sorted({expectation['matchedRuleId'] for expectation in record['expectations']
                                if expectation['matchedRuleId']})
        lines.append(
            f"| {record['case_id']} | {record['viewport']} | {record['repeat']} | "
            f"{'有效' if record['fixtureValid'] else 'invalid'} | {record['scanStatus']} | "
            f"{matched}/{expected_total} | "
            f"{', '.join(matched_rules) or '—'} | "
            f"{len(record['fps'])} | {len(record['clueHits'])} | {record['duplicates']} |")

    lines.append('')
    lines.append('## 九、归并后根因指标与采样诊断')
    lines.append('')
    root = summary.get('rootCauseLevel', {})
    lines.append(f"根因严格 TP/FP/FN：{root.get('tp', 'N/A')}/{root.get('fp', 'N/A')}/{root.get('fn', 'N/A')}；"
                 f"Precision={_pct(root.get('precision'))}，Recall={_pct(root.get('recall'))}，F1={_fmt(root.get('f1'), 3)}。")
    lines.append(f"独立标注可用记录：{root.get('availableRecords', 0)}；缺标注记录：{root.get('unavailableRecords', 0)}。")
    lines.append(f"根因标注人工复核状态：{root.get('labelReviewStatus', 'unavailable')}。")
    lines.append('根因匹配使用独立症状/目标标注，不能直接比较预测 rootCauseId。重复归并不会自动提高规则召回。')
    lines.append(f"证据计数：{summary.get('evidenceCounts', {})}")
    startup = summary['performance'].get('serviceStartupLaunchMs', {})
    lines.append(f"服务预热（扫描之外）：P50={startup.get('median')}ms，P95={startup.get('p95')}ms，n={startup.get('samples', 0)}。")
    for key in ('deepCssMs', 'scrollStabilityMs', 'deepSampleCount', 'deepSampleRatio'):
        block = summary['performance'].get(key, {})
        lines.append(f"- {key}: P50={block.get('median')}，P95={block.get('p95')}，n={block.get('samples', 0)}，单位={block.get('unit', 'unavailable')}")
    lines.append(f"元素定位匹配：{summary.get('targetLocalization', {})}")
    for key, block in summary['performance'].get('scanStages', {}).items():
        lines.append(f"- {key}: P50={block.get('median')} ms，P95={block.get('p95')} ms，n={block['samples']}（按 scanId 去重）")
    lines.append('冷/热、视口、密集/普通分组见 summary.json 的 performanceGroups；视口分组中的任务总耗时仍是双视口任务总耗时，不是该视口单独耗时。')
    lines.append('')
    return '\n'.join(lines)
