"""Prepared regressions for additional evidence; not run during implementation."""
from copy import deepcopy

from backend.rules import evaluate


def clipping_snapshot():
    return {'url':'https://example.test/', 'width':390,'clientWidth':390,'innerWidth':390,
            'height':844,'documentWidth':390,'documentHeight':844,'scrollY':0,
            'nodes':[{'selector':'#text','tag':'p','hasText':True,'inViewport':True,
                      'overflowX':'visible','overflowY':'hidden','clientWidth':220,'scrollWidth':220,
                      'clientHeight':24,'scrollHeight':240,
                      'rect':{'x':0,'y':0,'left':0,'right':220,'top':0,'bottom':24,'width':220,'height':24}}]}


def test_unstable_new_position_cannot_confirm_text_clipping():
    hits, statuses = evaluate(clipping_snapshot(), 'mobile-390', ['text-clipping'], '/s.png','scan', {'stable':False})
    assert hits and all(h['reliability'] == 'suspected' for h in hits)
    assert statuses['text-clipping'] == 'suspected'


def test_ancestor_clipped_text_is_not_a_visible_text_defect():
    snapshot = clipping_snapshot()
    snapshot['nodes'][0]['inViewport'] = False
    hits, _ = evaluate(snapshot,'mobile-390',['text-clipping'],'/s.png','scan')
    assert not hits


def test_repeated_occlusion_points_do_not_establish_overlay_intent():
    snapshot = clipping_snapshot()
    node = snapshot['nodes'][0]
    node.update(coveredBy='#overlay',occlusionPoints=[{'x':10,'y':10,'hit':'#overlay','rect':node['rect']}] * 5,
                occlusionVerification={'consistentAcrossFrames':True,'allSamplePointsBlocked':True})
    hits, _ = evaluate(snapshot,'mobile-390',['occlusion'],'/s.png','scan')
    assert len(hits) == 1 and hits[0]['reliability'] == 'suspected'
    hidden = deepcopy(snapshot)
    hidden['nodes'][0]['inViewport'] = False
    hits, _ = evaluate(hidden,'mobile-390',['occlusion'],'/s.png','scan')
    assert not hits
