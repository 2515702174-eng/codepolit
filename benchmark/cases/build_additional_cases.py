"""Author additive fixtures/labels only; does not run browsers or the benchmark."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIEWPORTS = ('desktop-1440', 'mobile-390')


def page(name, content, style=''):
    (HERE / 'pages' / (name + '.html')).write_text(
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>{name}</title><style>html,body{{margin:0}}body{{font:16px/1.5 sans-serif}}'
        f'*{{box-sizing:border-box}}{style}</style></head><body>{content}</body></html>', encoding='utf-8')


def check(kind, **kwargs):
    return {'id':kind + '-' + str(kwargs.get('selector', 'page')), 'kind':kind,
            'reason':'Independent browser geometry premise for ' + kind, **kwargs}


def expected(rule, selector=None):
    return {'id':rule, 'ruleIds':[rule],
            'target':{'kind':'selector', 'selector':selector} if selector else {'kind':'document'},
            'allowedReliability':['confirmed'], 'rationale':'Independent authored geometry defect.'}


def main():
    cases = []
    definitions = [
        ('21a-overflow-20px', '20px 页面溢出边界',
         '<div id="case21-wide" style="width:calc(100% + 20px);height:80px">20px overflow</div>', '',
         [check('page_overflow_min_px', minPx=20), check('page_overflow_max_px', maxPx=20)],
         [expected('page-horizontal-overflow')], []),
        ('21b-internal-overflow', '内部横向滚动不扩大页面',
         '<div id="case21-container" style="width:100%;overflow-x:auto"><div style="width:calc(100% + 20px);height:80px">Internal content</div></div>', '',
         [check('page_overflow_max_px', maxPx=2), check('element_clip_px', selector='#case21-container', axis='horizontal', minPx=20)], [], []),
        ('21c-scrollbar-gutter', '预留滚动槽的正常页面', '<div style="height:1800px">Gutter page</div>',
         'html{overflow-y:scroll;scrollbar-gutter:stable}', [check('page_overflow_max_px', maxPx=2)], [], []),
        ('21d-platform-scrollbar', '平台默认滚动条的正常页面', '<div style="height:1800px">Platform scrollbar</div>',
         'html{overflow-y:scroll}', [check('page_overflow_max_px', maxPx=2)], [], []),
        ('22-dense-candidates', '约3000元素与少量真实缺陷',
         '<p id="case22-clipped" style="height:24px;width:220px;overflow:hidden;margin:0">'
         + ('Important clipped text ' * 30) + '</p><div id="case22-fill">' + '<span></span>' * 2950 + '</div>',
         '#case22-fill{display:flex;flex-wrap:wrap}#case22-fill span{display:block;width:3px;height:3px}',
         [check('total_elements_at_least', value=2950), check('element_clip_px', selector='#case22-clipped', axis='vertical', minPx=12),
          check('page_overflow_max_px', maxPx=2)], [expected('text-clipping', '#case22-clipped')],
         [{'ruleIds':['scroll-container-clipping'], 'target':{'kind':'selector','selector':'#case22-clipped'}, 'maxReliability':'suspected', 'reason':'Same clipping constraint, evidence stays suspected.'}]),
        ('23-internal-scroll-coverage', '根页面不动时内部滚动覆盖不足',
         '<div id="case23-scroll" style="height:160px;width:100%;overflow:auto">'
         '<div style="height:1200px">Internal scroll content</div></div>',
         'html,body{height:100%;overflow:hidden}',
         [check('page_overflow_max_px', maxPx=2), check('element_clip_px', selector='#case23-scroll', axis='vertical', minPx=500),
          check('js_metric', expr='window.scrollY', op='==', value=0)], [], []),
    ]
    for order, (name, title, content, style, checks, expectations, clues) in enumerate(definitions, 21):
        page(name, content, style)
        views = {}
        for viewport in VIEWPORTS:
            views[viewport] = {'loadCondition':{'waitReady':False}, 'fixtureChecks':checks,
                'expectedFindings':expectations, 'allowedClues':clues,
                'forbiddenFindings':[] if expectations else [{'ruleIds':['page-horizontal-overflow'], 'target':{'kind':'document'}, 'reason':'No document overflow.'}],
                'expectedCoverage':{'stable':True, 'truncated':False, 'minSamples':1}}
            if name in {'21b-internal-overflow', '23-internal-scroll-coverage'}:
                views[viewport]['expectedCoverage']['coverageInsufficient'] = True
        cases.append({'case_id':name, 'order':order, 'title':title,
                      'category':'defect' if expectations else 'valid', 'mechanism':title,
                      'file':'pages/' + name + '.html', 'viewports':views,
                      'performanceClass':'dense' if name.startswith('22-') else 'ordinary',
                      'manualReview':'Confirm authored layout intention; scrollbar platform coverage is measured, never assumed.'})
    (HERE / 'additional_cases.json').write_text(json.dumps({'version':'1.1.0', 'cases':cases}, ensure_ascii=False, indent=2), encoding='utf-8')

    # Independent labels reference human-authored fixture expectations, not any
    # detector output. Case02 explicitly has one cause with two symptom scopes.
    original = json.loads((HERE / 'cases.json').read_text(encoding='utf-8'))['cases']
    labels = {}
    for case in original + cases:
        labels[case['case_id']] = {}
        for viewport, entry in case['viewports'].items():
            roots = []
            for expectation in entry['expectedFindings']:
                symptom = {'ruleIds':expectation['ruleIds'], 'target':expectation['target']}
                if case['case_id'] == '02-overflow-content-box' and roots:
                    roots[0]['symptoms'].append(symptom)
                    continue
                symptoms = [symptom]
                # Authored clipping aliases express the same known constraint.
                if any(r in {'text-clipping', 'content-clipped'} for r in expectation['ruleIds']):
                    symptoms = [{'ruleIds':['text-clipping','content-clipped','scroll-container-clipping'], 'target':expectation['target']}]
                roots.append({'id':case['case_id'] + ':' + expectation['id'], 'symptoms':symptoms,
                              'rationale':expectation.get('rationale', '')})
            labels[case['case_id']][viewport] = roots
    (HERE / 'root_labels.json').write_text(json.dumps({'version':'1.0.0', 'source':'Authored fixture expectations plus explicit same-cause mapping; no detector outputs.',
        'reviewStatus':'pending human review', 'labels':labels}, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Authored 6 additive fixture variants and independent root-label sidecar; no tests executed.')


if __name__ == '__main__':
    main()
