"""Small dashboard aggregates over the same managed findings used by reports."""
from .config import DESIGN_ENTRY_CHECKS
from .rules import RULES

CHECK_ALIASES = {
    'layout-overflow': 'scroll-anomaly',
    'element-out-of-bounds': 'scroll-anomaly',
    'responsive-anomaly': 'scroll-anomaly',
    'occlusion': 'click-target',
}


def chart_summary(scan, findings):
    if scan.get('inputSource') == 'screenshot-upload':
        return None
    checks = list(dict.fromkeys(scan.get('checks') or []))
    design = set(DESIGN_ENTRY_CHECKS)
    business = ('design' if checks and set(checks) <= design else
                'mixed' if set(checks) & design else 'geometry')
    counts = dict.fromkeys(checks, 0)
    severity = dict.fromkeys(('high', 'medium', 'low'), 0)
    viewports = {'desktop': 0, 'mobile': 0}
    unclassified = 0
    for finding in findings:
        check = RULES.get(finding.get('ruleId'), {}).get('check', finding.get('type'))
        if check not in counts:
            check = CHECK_ALIASES.get(check, check)
        if check in counts:
            counts[check] += 1
        else:
            unclassified += 1
        level = finding.get('severity')
        if level == 'critical':
            level = 'high'
        if level in severity:
            severity[level] += 1
        viewport = (finding.get('viewport') or {}).get('id', '')
        if viewport:
            viewports['mobile' if viewport.startswith('mobile') else 'desktop'] += 1

    # Coverage can be incomplete even when the job itself has completed.
    uncertain = set()
    for sample in scan.get('coverage') or []:
        for rule_id, status in (sample.get('rules') or {}).items():
            check = RULES.get(rule_id, {}).get('check', rule_id if rule_id in counts else None)
            if check not in counts:
                check = CHECK_ALIASES.get(check, check)
            if check in counts and status not in ('confirmed', 'suspected', 'not-triggered'):
                uncertain.add(check)
    complete = scan.get('status') == 'completed'
    return {
        'business': business,
        'checks': [{'id': check, 'count': count if (complete and check not in uncertain) or count else None,
                    'complete': complete and check not in uncertain}
                   for check, count in counts.items()],
        'severity': severity,
        'severityComplete': complete and sum(severity.values()) == len(findings) and not uncertain,
        'byViewportGroup': viewports,
        'total': len(findings),
        'unclassified': unclassified,
    }
