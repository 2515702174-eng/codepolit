"""Independent, label-grounded root scoring. Never trusts predicted cause IDs."""


def _matches(symptom, hit):
    if hit.get('ruleId') not in symptom['ruleIds']:
        return False
    target = symptom['target']
    return (hit.get('ruleId') == 'page-horizontal-overflow' if target['kind'] == 'document'
            else hit.get('selector') == target.get('selector'))


def score(labels, findings, viewport, allowed_clues=()):
    if labels is None:
        return {'available':False, 'reason':'independent root labels unavailable'}
    groups = [f for f in findings if viewport in {v.get('id') for v in (f.get('affectedViewports') or [f.get('viewport', {})])}]
    children = [f.get('relatedRuleHits') or [f] for f in groups]
    graph = {i:[j for j, hits in enumerate(children)
                if any(h.get('reliability') == 'confirmed' and _matches(symptom, h)
                       for symptom in root['symptoms'] for h in hits)] for i, root in enumerate(labels)}
    matched = {}

    def assign(i, seen):
        for j in graph[i]:
            if j in seen:
                continue
            seen.add(j)
            if j not in matched or assign(matched[j], seen):
                matched[j] = i
                return True
        return False

    for i in range(len(labels)):
        assign(i, set())
    duplicates = fp = suspected = rejected = 0
    for j, hits in enumerate(children):
        level = groups[j].get('evidenceStatus', groups[j].get('reliability'))
        suspected += level == 'suspected'
        rejected += level == 'rejected'
        if j in matched or level != 'confirmed':
            continue
        if any(j in choices for choices in graph.values()):
            duplicates += 1
        else:
            # Allowed suspected clues cannot excuse an unrelated confirmed hit.
            fp += 1
    return {'available':True, 'tp':len(matched), 'fp':fp, 'fn':len(labels)-len(matched),
            'suspected':suspected, 'rejected':rejected, 'duplicates':duplicates,
            'expectedRoots':len(labels),
            'matches':[{'labelId':labels[i]['id'], 'findingId':groups[j].get('id')} for j, i in sorted(matched.items())]}


def aggregate(records):
    usable = [r for r in records if r.get('fixtureValid') and not r.get('scanFailed')]
    valid = [r['rootCauseScore'] for r in usable if r.get('rootCauseScore', {}).get('available')]
    counts = {key:sum(r.get(key, 0) for r in valid) for key in ('tp','fp','fn','suspected','rejected','duplicates')}
    tp, fp, fn = (counts[k] for k in ('tp','fp','fn'))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision is not None and recall is not None and precision + recall else (0 if tp + fp + fn else None)
    return {**counts, 'precision':precision, 'recall':recall, 'f1':f1,
            'availableRecords':len(valid), 'unavailableRecords':len(usable)-len(valid),
            'completeLabelCoverage':bool(usable) and len(valid) == len(usable),
            'note':'Only confirmed matches count; independent label symptoms and targets, not engine rootCauseId, determine identity.'}
