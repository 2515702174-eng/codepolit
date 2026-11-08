from backend.rules import analyze, responsive_findings


def node(selector, left, right, ancestors=None):
    return dict(selector=selector, tag='div', text='', stableId=None,
                rect=dict(left=left,right=right,top=10,bottom=40,width=right-left,height=30),
                clipped=False,inViewport=right>0 and left<390,important=False,
                scrollWidth=10,clientWidth=10,overflowX='visible',ancestors=ancestors or [])


def snapshot(nodes):
    return dict(url='https://example.test/',width=390,height=844,scrollY=0,
                documentWidth=390,nodes=nodes)


def test_offscreen_drawer_is_not_bounds_error():
    for item in (node('#drawer',-250,0),node('#next',390,640)):
        assert analyze(snapshot([item]),'mobile-390',['element-out-of-bounds'],'/shot','scan')==[]


def test_real_overflow_is_reported_once_per_container_and_id_is_stable():
    data=snapshot([node('#container',20,450),node('#child',30,440,['#container'])])
    a=analyze(data,'mobile-390',['element-out-of-bounds'],'/shot','scan')
    b=analyze(data,'mobile-390',['element-out-of-bounds'],'/shot','new-scan')
    assert len(a)==1 and a[0]['selector']=='#container'
    assert a[0]['id']==b[0]['id']


def test_unreliable_cross_device_path_does_not_match():
    small=snapshot([node('div > button',10,450)])
    large=snapshot([node('div > button',10,200)])
    large['width']=1440
    small['nodes'][0].update(important=True,inViewport=True)
    assert responsive_findings([dict(snapshot=small,viewport='mobile-390',screenshot='/a'),
                               dict(snapshot=large,viewport='desktop-1440',screenshot='/b')],
                              ['responsive-anomaly'],'scan')==[]
