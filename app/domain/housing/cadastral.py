"""Land-parcel geometry read from certificate pages (sổ hồng) posted in web listings.

Certificates print corner coordinates in VN-2000: X is the northing, Y the easting, on a 3-degree
Transverse Mercator zone (k = 0.9999, false easting 500 km) with a province-specific central meridian.
Converting them gives the exact parcel. When the table is unreadable, `estimated_lot` draws a rectangle
from one trusted corner and the printed width x depth, which is only an approximation.
"""

import math
from dataclasses import dataclass, field

# Central meridians (degrees) of the 3-degree VN-2000 zones, Circular 973/2001/TT-TCĐC.
CENTRAL_MERIDIAN = {'ho chi minh': 105.75, 'binh duong': 105.75, 'dong nai': 107.75, 'ha noi': 105.0}

_A = 6378137.0
_F = 1 / 298.257223563
_E2 = _F * (2 - _F)
# VN-2000 -> WGS84, 7 parameters (Decision 05/2007/QĐ-BTNMT), position-vector convention.
_TOWGS84 = (-191.90441429, -39.30318279, -111.45032835, -0.00928836, 0.01975479, -0.00427372, 0.252906278)

ESTIMATED = 'estimated'
SURVEYED = 'surveyed'


@dataclass
class Parcel:
    ring: list[tuple[float, float]]  # (lat, lng), closed
    method: str
    area_m2: float
    sheet_no: str | None = None  # số tờ
    parcel_no: str | None = None  # số thửa
    note: str = ''
    meta: dict = field(default_factory=dict)


def _tm_inverse(northing: float, easting: float, lon0: float, k0: float = 0.9999) -> tuple[float, float]:
    e2 = _E2
    ep2 = e2 / (1 - e2)
    m = northing / k0
    mu = m / (_A * (1 - e2 / 4 - 3 * e2**2 / 64 - 5 * e2**3 / 256))
    e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    phi1 = (
        mu
        + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
        + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
        + (151 * e1**3 / 96) * math.sin(6 * mu)
        + (1097 * e1**4 / 512) * math.sin(8 * mu)
    )
    s, c, t = math.sin(phi1), math.cos(phi1), math.tan(phi1)
    n1 = _A / math.sqrt(1 - e2 * s * s)
    r1 = _A * (1 - e2) / (1 - e2 * s * s) ** 1.5
    c1 = ep2 * c * c
    t1 = t * t
    d = (easting - 500000.0) / (n1 * k0)
    lat = phi1 - (n1 * t / r1) * (
        d**2 / 2
        - (5 + 3 * t1 + 10 * c1 - 4 * c1**2 - 9 * ep2) * d**4 / 24
        + (61 + 90 * t1 + 298 * c1 + 45 * t1**2 - 252 * ep2 - 3 * c1**2) * d**6 / 720
    )
    lon = (
        math.radians(lon0)
        + (d - (1 + 2 * t1 + c1) * d**3 / 6 + (5 - 2 * c1 + 28 * t1 - 3 * c1**2 + 8 * ep2 + 24 * t1**2) * d**5 / 120)
        / c
    )
    return lat, lon


def _to_ecef(lat: float, lon: float) -> tuple[float, float, float]:
    n = _A / math.sqrt(1 - _E2 * math.sin(lat) ** 2)
    return (n * math.cos(lat) * math.cos(lon), n * math.cos(lat) * math.sin(lon), n * (1 - _E2) * math.sin(lat))


def _from_ecef(x: float, y: float, z: float) -> tuple[float, float]:
    lon = math.atan2(y, x)
    p = math.hypot(x, y)
    lat = math.atan2(z, p * (1 - _E2))
    for _ in range(6):
        n = _A / math.sqrt(1 - _E2 * math.sin(lat) ** 2)
        lat = math.atan2(z + _E2 * n * math.sin(lat), p)
    return lat, lon


def vn2000_to_wgs84(x: float, y: float, lon0: float = 105.75) -> tuple[float, float]:
    """Certificate X (northing), Y (easting) -> (lat, lng) in WGS84."""
    lat, lon = _tm_inverse(x, y, lon0)
    px, py, pz = _to_ecef(lat, lon)
    tx, ty, tz, rx, ry, rz, s = _TOWGS84
    rx, ry, rz = (math.radians(v / 3600) for v in (rx, ry, rz))
    k = 1 + s * 1e-6
    qx = tx + k * (px - rz * py + ry * pz)
    qy = ty + k * (rz * px + py - rx * pz)
    qz = tz + k * (-ry * px + rx * py + pz)
    lat, lon = _from_ecef(qx, qy, qz)
    return math.degrees(lat), math.degrees(lon)


def _radii(lat_deg: float) -> tuple[float, float]:
    """Metres per radian of latitude (meridian) and of longitude at this latitude."""
    s2 = math.sin(math.radians(lat_deg)) ** 2
    m = _A * (1 - _E2) / (1 - _E2 * s2) ** 1.5
    n = _A / math.sqrt(1 - _E2 * s2)
    return m, n * math.cos(math.radians(lat_deg))


def _offset(lat: float, lng: float, dist_m: float, bearing_deg: float) -> tuple[float, float]:
    b = math.radians(bearing_deg)
    m, n = _radii(lat)
    return lat + math.degrees(dist_m * math.cos(b) / m), lng + math.degrees(dist_m * math.sin(b) / n)


def ring_area_m2(ring: list[tuple[float, float]]) -> float:
    """Planar area of a small (lat, lng) ring, good to well under 0.1% for a city lot."""
    m, n = _radii(sum(p[0] for p in ring) / len(ring))
    pts = [(math.radians(p[1]) * n, math.radians(p[0]) * m) for p in ring]
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1], strict=False))) / 2


def _close(ring: list[tuple[float, float]]) -> list[tuple[float, float]]:
    return ring if ring[0] == ring[-1] else ring + [ring[0]]


def surveyed_parcel(points_xy: list[tuple[float, float]], lon0: float = 105.75, **kw) -> Parcel:
    """Every corner from the certificate's coordinate table, in table order."""
    ring = _close([vn2000_to_wgs84(x, y, lon0) for x, y in points_xy])
    return Parcel(ring, SURVEYED, round(ring_area_m2(ring[:-1]), 1), **kw)


def estimated_lot(
    corner: tuple[float, float], width_m: float, depth_m: float, depth_bearing: float, width_side: str = 'right', **kw
) -> Parcel:
    """Rectangle from one known corner: depth runs along `depth_bearing` (degrees from north), width to the
    given side of that direction. Only the corner is real; the shape is an approximation."""
    wb = depth_bearing + (90 if width_side == 'right' else -90)
    a = corner
    b = _offset(*a, width_m, wb)
    c = _offset(*b, depth_m, depth_bearing)
    d = _offset(*a, depth_m, depth_bearing)
    ring = _close([a, b, c, d])
    return Parcel(ring, ESTIMATED, round(ring_area_m2(ring[:-1]), 1), **kw)
