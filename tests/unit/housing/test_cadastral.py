import math

import pytest

from app.domain.housing.cadastral import (
    ESTIMATED,
    SURVEYED,
    _radii,
    estimated_lot,
    ring_area_m2,
    surveyed_parcel,
    vn2000_to_wgs84,
)


def _dist_m(a, b):
    m, n = _radii(a[0])
    return math.hypot(math.radians(a[0] - b[0]) * m, math.radians(a[1] - b[1]) * n)


@pytest.mark.parametrize(
    ('x', 'y', 'lat', 'lng'),
    [
        # Reference values from PROJ (tmerc lon_0=105.75 k=0.9999 + towgs84 of Decision 05/2007).
        (1212956.36, 582061.91, 10.9674239, 106.5026391),
        (1190000.0, 600000.0, 10.7594438, 106.6661237),
    ],
)
def test_vn2000_to_wgs84_matches_proj(x, y, lat, lng):
    got = vn2000_to_wgs84(x, y)
    assert _dist_m(got, (lat, lng)) < 0.05


def test_estimated_lot_keeps_corner_size_and_direction():
    corner = vn2000_to_wgs84(1212956.36, 582061.91)
    p = estimated_lot(corner, 5.0, 29.98, 204.7, 'right', sheet_no='8', parcel_no='902')
    assert p.method == ESTIMATED
    assert p.ring[0] == corner and p.ring[-1] == corner
    assert p.area_m2 == pytest.approx(149.9, abs=0.3)
    assert _dist_m(p.ring[0], p.ring[1]) == pytest.approx(5.0, abs=0.02)
    assert _dist_m(p.ring[1], p.ring[2]) == pytest.approx(29.98, abs=0.05)
    # depth runs south-west: the far corner is south and west of the known corner
    assert p.ring[3][0] < corner[0] and p.ring[3][1] < corner[1]


def test_surveyed_parcel_area_from_corner_table():
    # 10 m x 20 m square in VN-2000 metres
    pts = [(1200000.0, 590000.0), (1200000.0, 590010.0), (1199980.0, 590010.0), (1199980.0, 590000.0)]
    p = surveyed_parcel(pts)
    assert p.method == SURVEYED
    assert p.area_m2 == pytest.approx(200.0, rel=0.003)
    assert ring_area_m2(p.ring[:-1]) == pytest.approx(200.0, rel=0.003)
