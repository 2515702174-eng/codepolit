"""Author a separate validation suite; no detector imports and no test execution."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    base = json.loads((HERE / 'cases.json').read_text(encoding='utf-8'))
    definitions = [
        ('h01-hidden-internal-text', '内部滚动末端真实文本裁切',
         '<div id="hold-pane" style="height:160px;overflow:auto"><div style="padding-top:650px">'
         '<p id="hold-tail" style="margin:0;height:24px;width:220px;overflow:hidden">' + 'Required terms and conditions ' * 30 + '</p></div></div>',
         '', ['text-clipping'], '#hold-tail',
         [{'kind':'element_clip_px','selector':'#hold-tail','axis':'vertical','minPx':12},
          {'kind':'element_visible_fraction','selector':'#hold-tail','op':'<=','value':0.01},
          {'kind':'js_metric','expr':'window.scrollY','op':'==','value':0}]),
        ('h02-valid-anonymous-nested-scroll', '无ID嵌套滚动的正常布局',
         '<div style="height:180px;overflow:auto"><div style="padding-top:260px">'
         '<div style="height:120px;overflow:auto"><div style="height:600px">Accessible by nested scrolling</div></div></div></div>',
         '', [], None, [{'kind':'js_metric','expr':'document.querySelectorAll("div").length','op':'>=','value':4}]),
        ('h03-pointer-events-overlay', '不接收指针的装饰覆盖',
         '<button id="hold-action">Continue</button><div id="hold-cover" style="pointer-events:none"></div>',
         '', [], None, [{'kind':'js_metric','expr':'document.elementFromPoint(70,40).id === "hold-action"','op':'==','value':1}]),
        ('h04-valid-modal-overlay', '正常弹层下的操作遮挡线索',
         '<button id="hold-action">Background action</button><div id="hold-cover" role="dialog" aria-modal="true">Dialog</div>',
         '', [], None, [{'kind':'covered_points','target':'#hold-action','cover':'#hold-cover'}]),
        ('h05-persistent-occlusion', '持续遮挡保持疑似等级',
         '<button id="hold-action">Continue</button><div id="hold-cover">Overlay</div>',
         '', ['occlusion'], '#hold-action', [{'kind':'covered_points','target':'#hold-action','cover':'#hold-cover'}]),
        ('h06-transient-overlay', '延迟移除的短暂覆盖',
         '<button id="hold-action">Continue</button><div id="hold-cover">Loading</div>'
         '<script>setTimeout(()=>{document.querySelector("#hold-cover").remove();document.documentElement.dataset.fixtureReady="1"},700)</script>',
         '', [], None, [{'kind':'js_metric','expr':'document.querySelector("#hold-cover") === null','op':'==','value':1}]),
    ]
    cases, roots = [], {}
    for order, (name, title, body, css, rules, target, checks) in enumerate(definitions, 101):
        html = ('<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f'<title>{title}</title><style>html,body{{margin:0;height:100%;overflow:hidden}}*{{box-sizing:border-box}}'
                '#hold-action{position:absolute;left:20px;top:20px;width:160px;height:48px}'
                '#hold-cover{position:absolute;left:16px;top:16px;width:180px;height:64px;background:#ddd}'
                f'{css}</style></head><body>{body}</body></html>')
        (HERE / 'pages' / (name+'.html')).write_text(html, encoding='utf-8')
        views = {}
        roots[name] = {}
        for viewport in ('desktop-1440','mobile-390'):
            expectations = [{'id':'authored-defect','ruleIds':rules,'target':{'kind':'selector','selector':target},
                'allowedReliability':['suspected'] if rules == ['occlusion'] else ['confirmed'],
                'rationale':title}] if rules else []
            clues = []
            if name == 'h01-hidden-internal-text':
                clues.append({'ruleIds':['scroll-container-clipping'], 'target':{'kind':'selector','selector':target},
                              'maxReliability':'suspected','reason':'Same text clipping constraint.'})
            if name == 'h04-valid-modal-overlay':
                clues.append({'ruleIds':['occlusion'],'target':{'kind':'selector','selector':'#hold-action'},
                              'maxReliability':'suspected','reason':'Expected background blocking by authored dialog.'})
            views[viewport] = {'loadCondition':{'waitReady':False,'extraWaitMs':1000 if name.startswith('h06') else 0},
                'fixtureChecks':[{'id':str(i), 'reason':title, **check} for i,check in enumerate(checks)]
                    + [{'id':'no-page-overflow','kind':'page_overflow_max_px','maxPx':2,'reason':'Internal overflow is not root overflow.'}],
                'expectedFindings':expectations, 'allowedClues':clues,
                'forbiddenFindings':[{'ruleIds':['occlusion'],'target':{'kind':'any'},'reliability':['confirmed'],
                                      'reason':'Read-only geometry cannot confirm overlay intent.'}],
                'expectedCoverage':{'stable':True,'minSamples':1}}
            if name == 'h01-hidden-internal-text':
                views[viewport]['expectedCoverage']['internalSamplesMin'] = 1
            roots[name][viewport] = [{'id':name+':root','symptoms':[{'ruleIds':rules,'target':{'kind':'selector','selector':target}}]}] if rules else []
        cases.append({'case_id':name,'order':order,'title':title,'mechanism':title,
                      'category':'defect' if rules else 'valid','file':'pages/'+name+'.html',
                      'performanceClass':'ordinary','viewports':views,
                      'manualReview':'Independent authored validation intent; freeze before execution, do not tune labels to detector output.'})
    base.update(benchmark='codepilot-layout-holdout-v1', manifestVersion='1.0.0', cases=cases,
                rootLabels=roots, rootLabelReviewStatus='pending human review',
                strategyNotes='Separate authored validation suite, not included in tuning benchmark; no evaluation has been run.')
    (HERE / 'holdout_cases.json').write_text(json.dumps(base,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Authored 6 separate validation fixtures and manifest; no tests executed.')


if __name__ == '__main__':
    main()
