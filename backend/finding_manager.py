"""Conservative presentation grouping; raw rule hits remain the scoring evidence."""
from copy import deepcopy
from hashlib import sha256
import json


CLIPPING_RULES = {'content-clipped', 'text-clipping', 'scroll-container-clipping'}


def _key(hit):
    viewport = (hit.get('viewport') or {}).get('id')
    cause = hit.get('causeEvidence')
    if hit.get('ruleId') in CLIPPING_RULES and cause:
        # Equality includes element, axes, clip styles, dimensions and region.
        return ('clipping', viewport, hit.get('selector'), json.dumps(cause, sort_keys=True))
    return ('rule', viewport, hit.get('ruleId'), hit.get('selector'), hit.get('rootCause'))


def build_findings(raw_hits):
    """Group only explicit common constraints. Never infer a cause from names.

    Keep viewports separate: confirmation at one viewport cannot confirm another.
    The representative is an actual hit; associated weaker hits retain their level.
    """
    groups = {}
    for hit in raw_hits:
        groups.setdefault(_key(hit), []).append(hit)
    result = []
    level = {'rejected': 0, 'suspected': 1, 'confirmed': 2}
    for key, hits in groups.items():
        primary = max(hits, key=lambda h: level.get(h.get('reliability'), 0))
        finding = deepcopy(primary)
        digest = sha256(json.dumps([primary.get('scanId'), key], ensure_ascii=False).encode()).hexdigest()[:24]
        finding['id'] = 'F-' + digest
        finding['findingId'] = finding['id']
        finding['rootCauseId'] = 'RC-' + digest
        # status=open is the existing workflow contract. Evidence state is separate.
        finding['evidenceStatus'] = primary.get('reliability', 'suspected')
        finding['symptoms'] = sorted({h['ruleId'] for h in hits})
        finding['relatedRuleHits'] = [{
            'ruleHitId': h.get('ruleHitId'), 'ruleId': h.get('ruleId'),
            'sampleId': h.get('sampleId'), 'viewport': deepcopy(h.get('viewport')),
            'reliability': h.get('reliability'), 'severity': h.get('severity'),
            'selector': h.get('selector'), 'evidence': deepcopy(h.get('evidence', {})),
        } for h in hits]
        finding['mergeReason'] = ('same-element-region-axis-and-clipping-constraint'
                                  if key[0] == 'clipping' and len(finding['symptoms']) > 1
                                  else 'same-rule-target-and-viewport')
        finding['affectedViewports'] = [deepcopy(primary.get('viewport', {}))]
        result.append(finding)
    return result
