from backend.rules import evaluate, severity_for
from backend.scanner import merge_viewport_findings


def node(selector='#x', **extra):
    data = {
        'selector': selector, 'tag': 'div', 'text': '内容', 'ariaName': None,
        'rect': {'left': 0, 'right': 100, 'top': 0, 'bottom': 30, 'width': 100, 'height': 30},
        'inViewport': True, 'visibleAreaRatio': 1, 'overflowX': 'visible', 'overflowY': 'visible',
        'clientWidth': 100, 'scrollWidth': 100, 'clientHeight': 30, 'scrollHeight': 30,
        'whiteSpace': 'normal', 'textOverflow': 'clip', 'hasText': False,
        'longestTokenLength': 0, 'parentRect': {'left': 0, 'right': 120, 'top': 0, 'bottom': 50, 'width': 120, 'height': 50},
        'parentOverflowX': 'visible', 'clipped': False, 'important': False,
        'isInteractive': False, 'ariaHidden': False, 'coveredBy': None,
    }
    data.update(extra)
    return data


def snap(nodes=None, width=1440, **extra):
    data = {'url':'https://example.test','width':width,'innerWidth':width,'height':900,
            'documentWidth':width,'documentHeight':1200,'scrollY':0,'nodes':nodes or []}
    data.update(extra)
    return data


def run(snapshot, check, viewport='desktop-1440'):
    return evaluate(snapshot, viewport, [check], '/shot.png', 'scan')[0]


def test_unified_geometric_thresholds_desktop_and_mobile():
    assert severity_for('desktop-1440', 23) == 'medium'
    assert severity_for('desktop-1440', 24) == 'high'
    assert severity_for('mobile-390', 11) == 'medium'
    assert severity_for('mobile-390', 12) == 'high'


def test_text_clipping_positive_and_valid_ellipsis_negative():
    bad = node(hasText=True, overflowX='hidden', clientWidth=100, scrollWidth=130)
    assert run(snap([bad]), 'text-clipping')[0]['ruleId'] == 'text-clipping'
    good = node(hasText=True, overflowX='hidden', clientWidth=100, scrollWidth=130,
                whiteSpace='nowrap', textOverflow='ellipsis')
    assert run(snap([good]), 'text-clipping') == []


def test_media_overflow_excludes_explicit_clipping_container():
    media = node(tag='img', media={'kind':'img','complete':True,'naturalWidth':800,'naturalHeight':600,'src':'/a.png'},
                 rect={'left':0,'right':150,'top':0,'bottom':100,'width':150,'height':100})
    assert run(snap([media]), 'media-sizing')[0]['ruleId'] == 'media-sizing'
    media['parentOverflowX'] = 'hidden'
    assert run(snap([media]), 'media-sizing') == []


def test_resource_failures_distinguish_http_and_network_and_image_is_high():
    image = node('#hero', tag='img', media={'kind':'img','complete':False,'naturalWidth':0,'naturalHeight':0,'src':'https://x/a.png'})
    findings = run(snap([image], resourceFailures=[{'url':'https://x/a.png','type':'image','status':404,'failure':'HTTP 404'}]), 'resource-failures')
    assert findings[0]['severity'] == 'high'
    assert findings[0]['evidence']['resource']['status'] == 404
    network = run(snap([], resourceFailures=[{'url':'https://x/a.js','type':'script','failure':'net::ERR_NAME_NOT_RESOLVED'}]), 'resource-failures')
    assert network == []


def test_unmapped_or_tracking_image_failure_is_not_reported():
    failure = {'url':'https://metrics.example/pixel.gif','type':'image','failure':'net::ERR_FAILED'}
    assert run(snap([], resourceFailures=[failure]), 'resource-failures') == []
    pixel = node('#pixel', tag='img', media={'kind':'img','complete':False,'naturalWidth':0,'naturalHeight':0,
                 'src':'https://metrics.example/pixel.gif'},
                 rect={'left':0,'right':1,'top':0,'bottom':1,'width':1,'height':1})
    assert run(snap([pixel], resourceFailures=[failure]), 'resource-failures') == []


def test_scroll_anomaly_excludes_normal_scroll_container():
    bad = node(scrollWidth=180, clientWidth=100, overflowX='hidden', hasText=True)
    assert run(snap([bad]), 'scroll-anomaly')[0]['ruleId'] == 'scroll-container-clipping'
    bad['overflowX'] = 'auto'
    assert run(snap([bad]), 'scroll-anomaly') == []


def test_scroll_anomaly_uses_the_matching_axis_and_ignores_container_aggregate():
    news_container = node(text='新闻', overflowX='hidden', overflowY='hidden',
                          scrollWidth=526, clientWidth=526, scrollHeight=102, clientHeight=60)
    assert run(snap([news_container]), 'scroll-anomaly') == []
    leaf = node(text='完整新闻标题', hasText=True, overflowX='visible', overflowY='hidden',
                scrollWidth=100, clientWidth=100, scrollHeight=70, clientHeight=30)
    finding = run(snap([leaf]), 'scroll-anomaly')[0]
    assert finding['evidence']['measured']['direction'] == '纵向'
    assert finding['review']['mode'] == 'visual-llm'


def test_box_model_reports_actual_form_overflow_not_content_box_alone():
    control = node(tag='input', boxSizing='content-box', paddingX=20, borderX=2,
                   rect={'left':0,'right':130,'top':0,'bottom':30,'width':130,'height':30})
    assert run(snap([control]), 'box-model')[0]['ruleId'] == 'box-model-overflow'
    control['rect']['right'] = 110
    assert run(snap([control]), 'box-model') == []


def test_table_overflow_excludes_horizontal_scroll_wrapper():
    table = node(tag='table', isTable=True,
                 rect={'left':0,'right':180,'top':0,'bottom':100,'width':180,'height':100})
    assert run(snap([table]), 'table-overflow')[0]['ruleId'] == 'table-overflow'
    table['parentOverflowX'] = 'auto'
    assert run(snap([table]), 'table-overflow') == []


def test_click_target_size_is_not_reported():
    button = node(tag='button', isInteractive=True,
                  rect={'left':0,'right':20,'top':0,'bottom':20,'width':20,'height':20})
    assert run(snap([button]), 'click-target') == []


def test_authored_and_multiline_ellipsis_are_not_reported():
    authored = node(hasText=True, text='一条有意省略的新闻标题…', overflowX='hidden',
                    clientWidth=100, scrollWidth=160)
    assert run(snap([authored]), 'text-clipping') == []
    authored['important'] = True
    assert run(snap([authored]), 'scroll-anomaly') == []
    clamped = node(hasText=True, text='多行新闻标题的完整 DOM 内容', overflowY='hidden',
                   clientHeight=30, scrollHeight=60, lineClamp='2')
    assert run(snap([clamped]), 'text-clipping') == []


def test_merged_scroll_option_preserves_original_overflow_and_bounds_checks():
    wide = node('#wide', rect={'left':0,'right':1480,'top':0,'bottom':30,'width':1480,'height':30})
    findings = run(snap([wide], documentWidth=1480), 'scroll-anomaly')
    rule_ids = {finding['ruleId'] for finding in findings}
    assert 'page-horizontal-overflow' in rule_ids
    # 页面级溢出命中时，元素级重复项会按原有去重策略折叠进证据。
    assert '#wide' in {item['selector'] for item in findings[0]['evidence']['affected']}
    bounds_only = run(snap([wide], documentWidth=1440), 'scroll-anomaly')
    assert 'element-out-of-bounds' in {finding['ruleId'] for finding in bounds_only}


def test_merged_click_target_option_preserves_occlusion_check():
    covered = node('#save', tag='button', isInteractive=True, important=True,
                   coveredBy='#dialog', occlusionPoints=[{'x':50,'y':15,'top':'#dialog'}])
    findings = run(snap([covered]), 'click-target')
    assert 'occlusion' in {finding['ruleId'] for finding in findings}


def test_focus_and_reduced_motion_use_runtime_observation():
    observation = {'focus':[{'selector':'#save','name':'保存','visible':False,'width':80,'height':32}],
                   'animationsBefore':2,'animationsReduced':2,'minimumDurationMs':1000,
                   'afterDetails':[{'target':'#hero','duration':2000,'iterations':float('inf'),
                                    'properties':['transform']},
                                   {'target':'#hint','duration':2000,'iterations':float('inf'),
                                    'properties':['opacity']}]}
    findings = run(snap([], accessibility=observation), 'motion-focus')
    assert {f['ruleId'] for f in findings} == {'reduced-motion'}
    assert all(f['severity'] == 'low' for f in findings)
    assert findings[0]['evidence']['measured']['animationsReduced'] == 1


def test_same_root_is_merged_across_viewports_and_keeps_evidence():
    common = {'fingerprint':'same','rootCause':'text-clipping','severity':'medium','evidence':{'screenshot':'/a.png','measured':{'overflow':10}}}
    a = {**common, 'viewport':{'id':'desktop-1440'}, 'evidence':dict(common['evidence'])}
    b = {**common, 'viewport':{'id':'mobile-390'}, 'severity':'high', 'evidence':{'screenshot':'/b.png','measured':{'overflow':20}}}
    merged = merge_viewport_findings([a, b])
    assert len(merged) == 1
    assert merged[0]['severity'] == 'high'
    assert {v['id'] for v in merged[0]['affectedViewports']} == {'desktop-1440','mobile-390'}



def test_proxy_image_failure_is_coverage_warning_not_page_defect():
    for error in ('ERR_TUNNEL_CONNECTION_FAILED', 'ERR_PROXY_CONNECTION_FAILED',
                  'ERR_NO_SUPPORTED_PROXIES', 'ERR_PROXY_AUTH_REQUESTED'):
        image = node('#hero', tag='img', media={'kind':'img', 'complete':True,
                     'naturalWidth':0, 'src':'https://x/a.png'})
        failure = {'url':'https://x/a.png', 'type':'image', 'failure':'net::'+error}
        assert run(snap([image], resourceFailures=[failure]), 'resource-failures') == []


def test_recovered_image_does_not_inherit_earlier_failed_request():
    image = node('#hero', tag='img', media={'kind':'img', 'complete':True,
                 'naturalWidth':800, 'src':'https://x/a.png'})
    for failure in ({'status':404}, {'failure':'net::ERR_CONNECTION_RESET'}):
        failure.update(url='https://x/a.png', type='image')
        assert run(snap([image], resourceFailures=[failure]), 'resource-failures') == []


def test_real_broken_image_without_request_event_still_reported():
    image = node('#hero', tag='img', media={'kind':'img', 'complete':True,
                 'naturalWidth':0, 'src':'https://x/a.png'})
    assert len(run(snap([image]), 'resource-failures')) == 1
