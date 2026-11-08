"""Unit tests for pure scanner helpers (no browser, no temp dirs)."""
import struct

from backend.scanner import (_container_range, _internal_positions, _png_size,
                             _range_grew, _record_request_failure, active_findings,
                             public_scan)


def test_retired_rules_do_not_affect_public_count():
    scan = {'findingsCount': 23, 'findings': [
        {'id': 'old', 'ruleId': 'click-target-size'},
        {'id': 'kept', 'ruleId': 'occlusion'},
    ]}
    assert [item['id'] for item in active_findings(scan)] == ['kept']
    assert public_scan(scan)['findingsCount'] == 1


def _png_head(width, height):
    return b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', width, height) + b'\x08\x02\x00\x00\x00'


def test_png_size_reads_viewport_pixels():
    assert _png_size(_png_head(390, 844)) == {'width': 390, 'height': 844}


def test_png_size_rejects_other_formats():
    assert _png_size(b'GIF89a' + b'\x00' * 18) is None
    assert _png_size(b'\x89PNG\r\n\x1a\n') is None
    assert _png_size(b'') is None


class FakeRequest:
    def __init__(self, url, method='GET', resource_type='image', failure=None):
        self.url = url
        self.method = method
        self.resource_type = resource_type
        self.failure = failure


def test_guard_aborts_and_non_get_requests_are_not_resource_failures():
    failures = []
    _record_request_failure(failures, FakeRequest('https://cdn.example/a.png', failure='net::ERR_ABORTED'))
    _record_request_failure(failures, FakeRequest('https://api.example/collect', method='POST', failure='net::ERR_FAILED'))
    assert failures == []


def test_real_fetch_failures_are_recorded():
    failures = []
    _record_request_failure(failures, FakeRequest('https://cdn.example/broken.png', failure='net::ERR_NAME_NOT_RESOLVED'))
    assert failures == [{'url': 'https://cdn.example/broken.png', 'type': 'image', 'failure': 'net::ERR_NAME_NOT_RESOLVED'}]


def container(**overrides):
    data = dict(scrollWidth=300, clientWidth=300, scrollHeight=200, clientHeight=200,
                scrollLeft=0, scrollTop=0)
    data.update(overrides)
    return data


def test_internal_positions_scale_with_range_not_pixels():
    # 20px range inside a 200px box: only the far end is missing evidence.
    tiny = container(scrollHeight=220)
    assert _internal_positions(tiny) == ['end']
    # Medium range (0.6 of the cross-section): origin already covered, so one sample.
    medium = container(scrollHeight=560, clientHeight=350)
    assert _internal_positions(medium) == ['end']
    # Long range (2.4x): endpoints plus a middle sample.
    long = container(scrollHeight=1200, clientHeight=350)
    assert _internal_positions(long) == ['middle', 'end']
    # A container discovered while already scrolled needs its own start sample.
    scrolled = container(scrollHeight=1200, clientHeight=350, scrollTop=200)
    assert _internal_positions(scrolled) == ['start', 'middle', 'end']


def test_small_container_uses_ratio_not_absolute_threshold():
    # 300px of scroll in a 300px-tall box is a 1.0 ratio (long), even though the
    # absolute pixel distance would pass a fixed 100px threshold.
    tall_small = container(scrollHeight=600, clientHeight=300)
    assert _internal_positions(tall_small) == ['middle', 'end']
    # The reverse: 40px inside a 1000px box is a 0.04 ratio (tiny).
    wide_short = container(scrollHeight=1040, clientHeight=1000)
    assert _internal_positions(wide_short) == ['end']


def test_dual_axis_container_is_classified_by_the_larger_ratio():
    dual = container(scrollWidth=320, clientWidth=300, scrollHeight=1200, clientHeight=350)
    assert _container_range(dual) == (20, 850)
    assert _internal_positions(dual) == ['middle', 'end']


def test_childless_or_unscrollable_container_has_no_internal_positions():
    assert _internal_positions(container()) == []


def test_range_growth_detects_lazy_content_only_when_material():
    planned = _container_range(container(scrollHeight=714, clientHeight=200))  # (0, 514)
    assert planned == (0, 514)
    assert _range_grew(container(scrollHeight=900, clientHeight=200), planned)
    assert not _range_grew(container(scrollHeight=724, clientHeight=200), planned)
