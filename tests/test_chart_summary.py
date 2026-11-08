from backend.scanner import public_scan


def test_chart_uses_managed_findings_selected_checks_and_legacy_mapping():
    scan = {'status': 'completed', 'checks': ['scroll-anomaly', 'click-target', 'text-clipping'],
            'findings': [{'ruleId': 'occlusion', 'severity': 'low'}] * 9,
            'managedFindings': [
                {'ruleId': 'page-horizontal-overflow', 'severity': 'critical', 'viewport': {'id': 'desktop-1440'}},
                {'ruleId': 'occlusion', 'severity': 'medium', 'viewport': {'id': 'mobile-390'}},
                {'ruleId': 'click-target-size', 'severity': 'low'},
            ]}
    result = public_scan(scan)
    chart = result['chartSummary']
    assert result['findingsCount'] == chart['total'] == 2
    assert chart['business'] == 'geometry'
    assert [(c['id'], c['count']) for c in chart['checks']] == [
        ('scroll-anomaly', 1), ('click-target', 1), ('text-clipping', 0)]
    assert chart['severity'] == {'high': 1, 'medium': 1, 'low': 0}
    assert chart['byViewportGroup'] == {'desktop': 1, 'mobile': 1}
    assert chart['severityComplete']
    assert 'managedFindings' not in result


def test_unknown_and_in_progress_are_not_successful_zeroes():
    scan = {'status': 'completed', 'checks': ['text-clipping', 'table-overflow'], 'findings': [],
            'coverage': [{'rules': {'text-clipping': 'unknown', 'table-overflow': 'not-triggered'}}]}
    chart = public_scan(scan)['chartSummary']
    assert chart['checks'][0] == {'id': 'text-clipping', 'count': None, 'complete': False}
    assert chart['checks'][1]['count'] == 0
    assert not chart['severityComplete']
    scan['status'] = 'running'
    assert all(c['count'] is None for c in public_scan(scan)['chartSummary']['checks'])
    scan['findings'] = [{'ruleId': 'text-clipping', 'severity': 'low'}]
    chart = public_scan(scan)['chartSummary']
    assert chart['checks'][0]['count'] == 1
    assert not chart['checks'][0]['complete']


def test_design_business_is_inferred_from_all_four_design_checks():
    for checks in [['typography-patterns'], ['redundant-copy'],
                   ['template-aesthetic', 'ai-style-signals', 'typography-patterns', 'redundant-copy']]:
        chart = public_scan({'checks': checks, 'status': 'completed', 'findings': []})['chartSummary']
        assert chart['business'] == 'design'
        assert len(chart['checks']) == len(checks)
    assert public_scan({'inputSource': 'screenshot-upload'})['chartSummary'] is None
