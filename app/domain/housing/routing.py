import math
from dataclasses import dataclass, field

MODES = ('drive', 'walk')


@dataclass(frozen=True)
class Route:
    mode: str
    distance_m: int
    duration_s: int
    provider: str
    path: list[tuple[float, float]] = field(default_factory=list)


CITY_CENTERS = (
    ('Chợ Bến Thành (trung tâm TP.HCM)', 10.77250, 106.69800),
    ('Hồ Hoàn Kiếm (trung tâm Hà Nội)', 21.02870, 105.85240),
    ('Cầu Rồng (trung tâm Đà Nẵng)', 16.06110, 108.22720),
    ('Bến Ninh Kiều (trung tâm Cần Thơ)', 10.03420, 105.78830),
    ('Nhà hát Lớn Hải Phòng', 20.85640, 106.68420),
    ('Tháp Trầm Hương (trung tâm Nha Trang)', 12.23880, 109.19670),
    ('Bãi Cháy (trung tâm du lịch Hạ Long)', 20.95480, 107.04900),
    ('Quảng trường Bình Dương', 10.98040, 106.67470),
    ('Bãi Sau (trung tâm Vũng Tàu)', 10.34680, 107.09380),
)
CENTER_MAX_M = 60_000


def nearest_center(p: tuple[float, float]) -> tuple[str, float, float] | None:
    best = min(CITY_CENTERS, key=lambda c: straight_m(p, (c[1], c[2])))
    return best if straight_m(p, (best[1], best[2])) <= CENTER_MAX_M else None


CITY_SPEED_MPS = {'drive': 20 / 3.6, 'walk': 4.5 / 3.6}


def typical_s(r: Route) -> int:
    return max(r.duration_s, int(round(r.distance_m / CITY_SPEED_MPS[r.mode])))


def straight_m(a: tuple[float, float], b: tuple[float, float]) -> int:
    r = 6_371_000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return int(round(2 * r * math.asin(math.sqrt(h))))


def decode_polyline(encoded: str, precision: int = 5) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = []
    index = lat = lng = 0
    factor = 10**precision
    while index < len(encoded):
        for axis in range(2):
            shift = result = 0
            while True:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if result & 1 else result >> 1
            if axis == 0:
                lat += delta
            else:
                lng += delta
        coords.append((lat / factor, lng / factor))
    return coords
