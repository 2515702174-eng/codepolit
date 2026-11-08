"""Phase 1 regression specifications. Added for the user's later full run."""
from copy import deepcopy

import pytest

from backend.finding_manager import build_findings
from backend.rules import evaluate
from backend.scanner import active_findings, public_scan, merge_viewport_findings


def snapshot(client=390, inner=410, document=410):
    return {'url':'https://example.test/', 'width':client, 'clientWidth':client,
            'innerWidth':inner, 'height':844, 'documentWidth':document,
            'documentHeight':844, 'nodes':[], 'scrollY':0}


@pytest.mark.parametrize('client,inner,document,expected', [
    (390, 410, 410, True), (390, 409, 409, True), (390, 411, 411, True),
    (1425, 1440, 1425, False),  # classic scrollbar occupies 15px
    (1425, 1440, 1440, True),  # 100vw content can genuinely overflow its gutter
    (1440, 1440, 1440, False),  # overlay scrollbar occupies no layout space
    (390, 390, 392, False), (390, 390, 393, True),
])
def test_page_overflow_uses_content_viewport(client, inner, document, expected):
    hits, _ = evaluate(snapshot(client, inner, document), 'mobile-390', ['layout-overflow'], '/shot.png', 'scan')
    assert any(h['ruleId'] == 'page-horizontal-overflow' for h in hits) is expected


def clipping_hits():
    snap = snapshot(document=390)
    snap['nodes'] = [{
        'selector':'#button', 'tag':'button', 'hasText':True, 'important':True,
        'isInteractive':True, 'inViewport':True, 'clipped':False,
        'text':'Long action text', 'overflowX':'hidden', 'overflowY':'visible',
        'scrollWidth':220, 'clientWidth':120, 'scrollHeight':40, 'clientHeight':40,
        'rect':{'x':10, 'y':10, 'left':10, 'right':130, 'top':10, 'bottom':50, 'width':120, 'height':40},
    }]
    hits, _ = evaluate(snap, 'mobile-390', ['layout-overflow', 'text-clipping', 'scroll-anomaly'], '/shot.png', 'scan')
    for i, hit in enumerate(hits):
        hit.update(ruleHitId=f'H{i}', sampleId='mobile-390:0')
    return hits


def test_same_clipping_constraint_groups_without_mutating_raw_levels():
    hits = clipping_hits()
    before = deepcopy(hits)
    grouped = build_findings(hits)
    assert len(grouped) == 1
    assert set(grouped[0]['symptoms']) == {'content-clipped', 'text-clipping', 'scroll-container-clipping'}
    assert grouped[0]['evidenceStatus'] == 'confirmed'
    assert sum(h['reliability'] == 'suspected' for h in grouped[0]['relatedRuleHits']) == 2
    assert hits == before


@pytest.mark.parametrize('difference', ['viewport', 'target', 'axis', 'region', 'missing-evidence'])
def test_uncertain_causes_remain_separate(difference):
    hits = clipping_hits()[:2]
    if difference == 'viewport':
        hits[1]['viewport']['id'] = 'desktop-1440'
    elif difference == 'target':
        hits[1]['selector'] = '#other'
    elif difference == 'axis':
        hits[1]['causeEvidence']['axes'] = ['Y']
    elif difference == 'region':
        hits[1]['causeEvidence']['region']['y'] += 10
    else:
        hits[1].pop('causeEvidence')
    assert len(build_findings(hits)) == 2


def test_suspected_occlusion_is_never_promoted_by_grouping():
    hit = {'ruleId':'occlusion', 'selector':'#action', 'viewport':{'id':'mobile-390'},
           'scanId':'scan', 'reliability':'suspected', 'evidence':{'summary':'covered'}, 'ruleHitId':'H1'}
    grouped = build_findings([hit, deepcopy(hit)])
    assert len(grouped) == 1
    assert grouped[0]['evidenceStatus'] == grouped[0]['reliability'] == 'suspected'


def test_report_count_uses_grouped_view_and_hides_raw_payload_from_polling():
    hits = clipping_hits()
    scan = {'findings':hits, 'rawRuleHits':hits, 'managedFindings':build_findings(hits)}
    assert len(active_findings(scan)) == 1
    public = public_scan(scan)
    assert public['findingsCount'] == 1
    assert not {'rawRuleHits', 'managedFindings', 'findings'} & public.keys()


def test_rule_level_cross_viewport_merge_does_not_lend_confirmation():
    first = {'fingerprint':'same', 'rootCause':'document-overflow', 'viewport':{'id':'desktop-1440'},
             'reliability':'confirmed', 'evidence':{}}
    second = deepcopy(first)
    second.update(viewport={'id':'mobile-390'}, reliability='suspected')
    findings = merge_viewport_findings([first, second])
    assert len(findings) == 2
    assert findings[1]['reliability'] == 'suspected'
    assert findings[1]['affectedViewports'] == [{'id':'mobile-390'}]
