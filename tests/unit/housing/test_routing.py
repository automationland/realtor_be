from app.domain.housing.routing import Route, decode_polyline, nearest_center, straight_m, typical_s


def test_decode_google_polyline_reference_example():
    pts = decode_polyline('_p~iF~ps|U_ulLnnqC_mqNvxq`@')
    assert pts == [(38.5, -120.2), (40.7, -120.95), (43.252, -126.453)]


def test_straight_distance_is_reasonable():
    assert 380 <= straight_m((10.7417, 106.6938), (10.7449, 106.6965)) <= 480
    assert straight_m((10.0, 106.0), (10.0, 106.0)) == 0


def test_typical_time_uses_city_speed_floor():
    assert typical_s(Route('drive', 2600, 180, 'osrm')) == 468
    assert typical_s(Route('walk', 410, 330, 'osrm')) == 330


def test_nearest_center_picks_city_and_rejects_far_points():
    assert nearest_center((10.7417, 106.6938))[0].startswith('Chợ Bến Thành')
    assert nearest_center((21.03, 105.80))[0].startswith('Hồ Hoàn Kiếm')
    assert nearest_center((14.0, 108.0)) is None
