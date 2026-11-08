"""Unit tests for the benchmark's own scoring/cleaning logic (no browser needed).

Run with:  python -m pytest benchmark/tests -q
"""
import json
import sys
from pathlib import Path

import pytest

BENCHMARK = Path(__file__).resolve().parents[1]
PROJECT = BENCHMARK.parent
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(BENCHMARK))

import scoring  # noqa: E402
import run_benchmark  # noqa: E402

MANIFEST = scoring.load_manifest(BENCHMARK / 'cases' / 'cases.json')


def case_of(case_id):
    return next(case for case in MANIFEST['cases'] if case['case_id'] == case_id)


def finding(rule_id, selector='#x', reliability='confirmed', viewports=('mobile-390',),
            severity='medium'):
    return {
        'ruleId': rule_id, 'selector': selector, 'reliability': reliability, 'severity': severity,
        'rootCause': 'document-overflow' if rule_id == 'page-horizontal-overflow' else rule_id,
        'viewport': {'id': viewports[0]},
        'affectedViewports': [{'id': vid} for vid in viewports],
    }


def scan_doc(viewports=('mobile-390',), rules=None, warnings=None, truncated=False, stable=True,
             elements=10):
    coverage = []
    for vid in viewports:
        coverage.append({'viewport': vid, 'scrollY': 0, 'elements': elements, 'truncated': truncated,
                         'readiness': {'stable': stable}, 'failedRequests': 0,
                         'rules': rules or {}})
    return {'id': 'a' * 32, 'status': 'completed', 'coverage': coverage, 'warnings': warnings or [],
            'timings': {}, 'screenshots': []}


VALID = {'ok': True, 'checks': [], 'failures': []}


def test_skipped_scroll_attempt_is_not_an_unstable_snapshot():
    scan = scan_doc()
    scan['coverage'].append({'sampled':False, 'scrollY':0,
                             'rules':{'page-horizontal-overflow':'unknown'}})
    checks = scoring.check_coverage({'stable':True, 'minSamples':1, 'unknownRulesMin':1}, scan)
    assert all(check['ok'] for check in checks)


def test_task_stage_statistics_do_not_double_count_two_viewports():
    records = [{'scanId':'scan', 'viewport':v, 'timings':{'browserLaunchMs':5000}}
               for v in ('desktop-1440', 'mobile-390')]
    stats = scoring.performance_for(records)['scanStages']['browserLaunchMs']
    assert stats['samples'] == 1


def test_document_target_does_not_match_an_element_finding():
    expectation = {'kind': 'document'}
    assert scoring.target_matches(expectation, finding('page-horizontal-overflow', 'html'))
    assert not scoring.target_matches(expectation, finding('element-out-of-bounds', '#wide'))


def test_merged_finding_only_covering_mobile_does_not_affect_desktop():
    # Regression guard for the smoke run: the same page-level finding is produced
    # once per scan, and merging must not turn the clean desktop viewport into an
    # FP or a forbidden violation.
    merged = finding('page-horizontal-overflow', 'html', viewports=('mobile-390',))
    assert scoring.finding_viewports(merged) == {'mobile-390'}
    case = case_of('01-overflow-fixed-width')
    desktop = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440',)), [merged], VALID, 1)
    assert desktop['fps'] == []
    assert desktop['forbiddenViolations'] == []
    assert desktop['expectations'] == []


def test_finding_that_really_covers_a_clean_viewport_is_a_false_positive_there():
    # If the detector claims the overflow on desktop as well, that IS a false
    # positive for the desktop expectation (desktop annotations declare none).
    merged = finding('page-horizontal-overflow', 'html', viewports=('desktop-1440', 'mobile-390'))
    case = case_of('01-overflow-fixed-width')
    desktop = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440',)), [merged], VALID, 1)
    mobile = scoring.score_record(case, 'mobile-390', scan_doc(('mobile-390',)), [merged], VALID, 1)
    assert len(desktop['fps']) == 1
    assert len(desktop['forbiddenViolations']) == 1  # 案例 01 的 desktop 禁止任何发现，故同一项同时构成违规
    assert mobile['expectations'][0]['outcome'] == 'tp'
    assert mobile['expectations'][0]['affectedViewports'] == ['desktop-1440', 'mobile-390']


def test_finding_from_another_viewport_is_not_this_viewports_false_positive():
    case = case_of('07-healthy-responsive')
    other = finding('occlusion', '#case06-action', reliability='suspected', viewports=('mobile-390',))
    record = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440', 'mobile-390')),
                                  [other], VALID, 1)
    assert record['fps'] == [] and record['clueHits'] == []


def test_level_error_counts_as_fn_and_never_as_fp():
    case = case_of('06-occlusion-full-cover')
    actual = finding('occlusion', '#case06-action', reliability='medium-only', viewports=('mobile-390',))
    record = scoring.score_record(case, 'mobile-390', scan_doc(), [actual], VALID, 1)
    expectation = record['expectations'][0]
    assert expectation['outcome'] == 'level_error'
    assert record['levelErrors'] == 1
    assert record['fps'] == []          # no double penalty
    metrics = scoring.metrics_for([record])
    assert metrics['confirmedOnly']['fn'] == 1
    assert metrics['confirmedOnly']['fp'] == 0


def test_strongest_reliability_wins_and_extra_hits_become_duplicates():
    case = case_of('04-clipping-button-text')
    findings = [
        finding('content-clipped', '#case04-button', reliability='suspected', viewports=('mobile-390',)),
        finding('text-clipping', '#case04-button', reliability='confirmed', viewports=('mobile-390',)),
    ]
    record = scoring.score_record(case, 'mobile-390', scan_doc(), findings, VALID, 1)
    expectation = record['expectations'][0]
    assert expectation['outcome'] == 'tp'
    assert expectation['matchedRuleId'] == 'text-clipping'
    assert expectation['matchedReliability'] == 'confirmed'
    assert expectation['duplicateCount'] == 1
    assert record['duplicates'] == 1


def test_allowed_clue_is_not_a_false_positive_and_forbidden_is():
    case = case_of('12-valid-modal-overlay')
    clue = finding('occlusion', '#case12-pay', reliability='suspected', viewports=('desktop-1440',))
    record = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440',)), [clue], VALID, 1)
    assert record['fps'] == [] and len(record['clueHits']) == 1

    confirmed = finding('occlusion', '#case12-pay', reliability='confirmed', viewports=('desktop-1440',))
    record = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440',)), [confirmed], VALID, 1)
    assert len(record['fps']) == 1
    assert len(record['forbiddenViolations']) == 1


def test_unknown_status_marks_evidence_gap_but_stays_a_miss():
    case = case_of('04-clipping-button-text')
    doc = scan_doc(rules={'text-clipping': 'unknown', 'content-clipped': 'unknown'}, stable=False)
    record = scoring.score_record(case, 'mobile-390', doc, [], VALID, 1)
    expectation = record['expectations'][0]
    assert expectation['outcome'] == 'fn'
    assert expectation['evidenceGap'] and 'unknown' in expectation['evidenceGap']
    metrics = scoring.metrics_for([record])
    assert metrics['unknownExpectations'] == 1


def test_invalid_fixture_samples_are_excluded_from_accuracy():
    case = case_of('07-healthy-responsive')
    record = scoring.score_record(case, 'desktop-1440', scan_doc(('desktop-1440',)), [],
                                  {'ok': False, 'checks': [], 'failures': [{'id': 'x'}]}, 1)
    metrics = scoring.metrics_for([record])
    assert metrics['invalidFixtureRecords'] == 1
    assert metrics['usableRecords'] == 0
    assert metrics['confirmedOnly']['precision'] is None  # N/A, never faked as 100%


def test_warnings_are_attributed_to_their_viewport():
    warnings = ['桌面 1440：无法滚动到 100px（当前 0px）。', '手机 390，滚动 0px：页面在等待预算内未稳定。']
    assert scoring.warnings_for_viewport(warnings, 'desktop-1440') == [warnings[0]]
    assert scoring.warnings_for_viewport(warnings, 'mobile-390') == [warnings[1]]


def test_coverage_elements_range_and_truncation():
    case = case_of('20-boundary-dom-truncation')
    doc = scan_doc(rules={'text-clipping': 'unknown', 'box-model-overflow': 'unknown',
                          'occlusion': 'unknown'},
                   warnings=['手机 390：规则 a 结果为无法判断（页面未稳定/采样截断/资源失败），不代表页面正常。'],
                   truncated=True, elements=2999)
    checks = scoring.check_coverage(case['viewports']['mobile-390']['expectedCoverage'], doc, 'mobile-390')
    by_key = {item['key']: item for item in checks}
    assert by_key['truncated']['ok'] is True
    assert by_key['elementsRange']['ok'] is True
    assert by_key['unknownRulesMin']['ok'] is True
    assert by_key['warningsMatch:无法判断']['ok'] is True


def test_percentile_is_nearest_rank_and_empty_is_unavailable():
    stats = scoring._stats([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert stats['median'] == 5
    assert stats['p95'] == 10
    empty = scoring._stats([])
    assert empty['samples'] == 0 and empty['median'] is None
    assert 'unavailable' in empty['note']


def test_jaccard_treats_two_empty_sets_as_one_only_for_consistency():
    assert scoring._jaccard([], []) == 1.0
    assert scoring._jaccard(['a'], []) == 0.0
    assert scoring._jaccard(['a', 'b'], ['b', 'c']) == pytest.approx(1 / 3, abs=1e-3)


def test_temp_cleanup_refuses_links_and_unmarked_directories(tmp_path):
    tmp_root = tmp_path / 'tmp'
    tmp_root.mkdir()
    marked = tmp_root / 'run-1'
    marked.mkdir()
    (marked / run_benchmark.TMP_MARKER).write_text('run-1', encoding='utf-8')
    unmarked = tmp_root / 'user-data'
    unmarked.mkdir()
    (unmarked / 'keep.txt').write_text('keep', encoding='utf-8')
    outside = tmp_path / 'outside'
    outside.mkdir()
    (outside / 'secret.txt').write_text('secret', encoding='utf-8')
    link = tmp_root / 'evil-link'
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        link = None

    outcome = run_benchmark.safe_remove_test_temp(tmp_root)

    assert str(marked) in outcome['removed']
    assert not marked.exists()
    assert unmarked.exists() and (unmarked / 'keep.txt').is_file()
    assert outside.exists() and (outside / 'secret.txt').is_file()
    if link is not None:
        assert link.exists()
        assert any('链接' in item['reason'] for item in outcome['skipped'])


def test_manifest_is_internally_consistent():
    original_cases = [c for c in MANIFEST['cases'] if c['order'] <= 20]
    assert len(original_cases) == 20
    ids = [case['case_id'] for case in MANIFEST['cases']]
    assert len(set(ids)) == len(MANIFEST['cases'])
    files = [case['file'] for case in MANIFEST['cases']]
    assert len(set(files)) == len(MANIFEST['cases'])
    for case in MANIFEST['cases']:
        assert (BENCHMARK / 'cases' / case['file']).is_file(), case['file']
        assert case['viewports'], case['case_id']
        for viewport_id, entry in case['viewports'].items():
            assert viewport_id in MANIFEST['viewports'], (case['case_id'], viewport_id)
            assert entry['fixtureChecks'], (case['case_id'], viewport_id)
            for check in entry['fixtureChecks']:
                assert check.get('reason'), (case['case_id'], viewport_id, check.get('id'))
            for expectation in entry['expectedFindings']:
                assert expectation['ruleIds'] and expectation['target'], case['case_id']
                assert expectation['allowedReliability'], case['case_id']
                assert expectation['rationale'], case['case_id']
    expected_count = sum(len(entry['expectedFindings'])
                         for case in MANIFEST['cases']
                         for entry in case['viewports'].values())
    assert sum(len(entry['expectedFindings']) for c in original_cases for entry in c['viewports'].values()) == 14
    assert expected_count == 18, expected_count


def test_manifest_covers_all_required_scenario_kinds():
    by_id = {case['case_id']: case for case in MANIFEST['cases']}
    required = [
        'overflow-fixed-width', 'overflow-content-box', 'overflow-nowrap', 'clipping-button-text',
        'clipping-multiline', 'occlusion-full-cover', 'healthy-responsive', 'valid-scroll-table',
        'valid-carousel-clip', 'valid-offscreen-drawer', 'valid-text-ellipsis', 'valid-modal-overlay',
        'dynamic-mount-healthy', 'dynamic-mount-overflow', 'dynamic-image-shift', 'dynamic-font-reflow',
        'dynamic-entry-animation', 'dynamic-lazy-growth', 'boundary-never-stable',
        'boundary-dom-truncation',
    ]
    for index, slug in enumerate(required, start=1):
        case_id = f'{index:02d}-{slug}'
        assert case_id in by_id, case_id
    # 原始 20 例的分类分布必须保持不变；additional_cases.json 只能追加新案例。
    base_ids = {f'{index:02d}-{slug}' for index, slug in enumerate(required, start=1)}
    base_categories = {}
    for case_id in base_ids:
        category = by_id[case_id]['category']
        base_categories[category] = base_categories.get(category, 0) + 1
    assert base_categories == {'defect': 6, 'legit': 6, 'dynamic': 6, 'boundary': 2}, base_categories
    extension = [case for case in MANIFEST['cases'] if case['case_id'] not in base_ids]
    assert extension, 'expected additive cases from additional_cases.json'
    assert {case['category'] for case in extension} <= {'defect', 'valid'}, \
        sorted({case['category'] for case in extension})
    assert any(entry.get('allowedClues') for case in MANIFEST['cases']
               for entry in case['viewports'].values())
    json.dumps(MANIFEST)  # serialisable, no NaN/objects leaked in
