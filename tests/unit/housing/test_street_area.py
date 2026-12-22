from app.domain.housing.street_area import (
    MAX_RADIUS_M,
    MIN_RADIUS_M,
    distance_m,
    overpass_street_query,
    street_area,
    street_name,
)


def _way(*pts):
    return {'type': 'way', 'geometry': [{'lat': a, 'lon': b} for a, b in pts]}


def test_street_name_reads_the_road_and_skips_house_numbers():
    assert street_name('Đường Mai Chí Thọ, Phường An Phú, Thành phố Hồ Chí Minh') == 'Mai Chí Thọ'
    assert street_name(None, 'Bán căn hộ mặt phố Kim Mã, Ba Đình') == 'Kim Mã'
    assert street_name('12 đường Láng, Đống Đa') is None
    assert street_name('Phường An Phú, Thủ Đức') is None


def test_query_matches_title_cased_names_with_and_without_prefix():
    q = overpass_street_query('mai chí thọ', 10.79, 106.75)
    assert '"name"="Đường Mai Chí Thọ"' in q
    assert '"name"="Mai Chí Thọ"' in q
    assert '(10.73500,106.69500,10.84500,106.80500)' in q
    assert overpass_street_query('A"];out;', 1, 1).count('"name"="A"]') == 0


def test_circle_covers_the_joined_road_but_not_a_same_named_road_far_away():
    # Two pieces with a 150 m unnamed bridge between them, and a namesake 5 km away.
    data = {
        'elements': [
            _way((10.780, 106.700), (10.780, 106.710)),
            _way((10.780, 106.7114), (10.780, 106.720)),
            _way((10.825, 106.700), (10.825, 106.705)),
        ]
    }
    a = street_area(data, (10.7801, 106.705))
    assert len(a['path']) == 2
    ends = [(10.780, 106.700), (10.780, 106.720)]
    assert all(distance_m((a['lat'], a['lon']), p) <= a['radius_m'] for p in ends)
    assert MIN_RADIUS_M <= a['radius_m'] < 1300
    assert 1900 < a['length_m'] < 2200


def test_short_roads_get_a_minimum_circle_and_long_ones_are_capped():
    short = street_area({'elements': [_way((10.0, 106.0), (10.0, 106.0005))]}, (10.0, 106.0))
    assert short['radius_m'] == MIN_RADIUS_M
    long_road = [(10.0 + i * 0.01, 106.0) for i in range(30)]
    assert street_area({'elements': [_way(*long_road)]}, (10.0, 106.0))['radius_m'] == MAX_RADIUS_M


def test_no_area_when_the_road_is_missing_or_far_from_the_reference():
    assert street_area({'elements': []}, (10.0, 106.0)) is None
    assert street_area({'elements': [_way((10.1, 106.0), (10.1, 106.001))]}, (10.0, 106.0)) is None


class _Client:
    mirrors = ('a', 'b')
    timeout = 1

    def __init__(self, replies):
        self.replies, self.calls = replies, 0

    def _post(self, url, query):
        self.calls += 1
        reply = self.replies[url]
        if isinstance(reply, Exception):
            raise reply
        return reply


ROAD = {'elements': [_way((10.0, 106.0), (10.0, 106.01))]}


def test_street_area_uses_the_first_good_mirror_and_caches_it():
    from app.infrastructure.geo.overpass import OverpassStreetArea

    client = _Client({'a': RuntimeError('busy'), 'b': ROAD})
    areas = OverpassStreetArea(client=client)
    assert areas.area('Mai Chí Thọ', 10.0, 106.005)['radius_m'] > MIN_RADIUS_M
    areas.area('mai chí thọ', 10.0, 106.005)
    assert client.calls == 2  # second call served from cache


def test_busy_servers_fall_back_to_nominatim_and_are_never_cached_as_missing():
    import pytest

    from app.infrastructure.geo.overpass import OverpassStreetArea, StreetAreaUnavailable

    busy = _Client({'a': RuntimeError('502'), 'b': {'elements': [], 'remark': 'runtime error'}})
    assert OverpassStreetArea(client=busy, fallback=lambda *_: ROAD).area('X Y', 10.0, 106.005) is not None
    areas = OverpassStreetArea(client=busy, fallback=lambda *_: None)
    with pytest.raises(StreetAreaUnavailable):
        areas.area('X Y', 10.0, 106.005)
    with pytest.raises(StreetAreaUnavailable):
        areas.area('X Y', 10.0, 106.005)
    assert busy.calls == 6
