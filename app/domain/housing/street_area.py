"""The area a street-level listing can be in: a circle around the whole named road, not one point on it."""

import re
from math import asin, cos, radians, sin, sqrt

MIN_RADIUS_M = 200
MAX_RADIUS_M = 5000
MARGIN_M = 80
# OSM splits one road into named pieces with unnamed bridges, ramps or junctions between them;
# pieces this close count as the same road.
JOIN_M = 300
MAX_PATH_POINTS = 400


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(radians, (*a, *b))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * asin(sqrt(h))


_ROAD = re.compile(r'\b(?:đường|phố)\s+([^,;|()]{3,70})', re.IGNORECASE)


def street_name(*texts: str | None) -> str | None:
    """First road named in the texts: 'Đường Mai Chí Thọ, Phường An Phú' -> 'Mai Chí Thọ'.

    A numbered house means the listing is not street-level, so those are skipped.
    """
    for text in texts:
        for part in re.split(r'[,;|]', str(text or '')):
            m = _ROAD.search(part.strip())
            if m and not re.match(r'^\d', part.strip()):
                name = re.sub(r'\s+', ' ', m[1]).strip(' .-')
                if len(name) >= 3:
                    return name
    return None


def overpass_street_query(name: str, lat: float, lon: float, span_deg: float = 0.055) -> str:
    """Exact-name lookup in a box around the reference point (exact tags are far cheaper than regex)."""
    clean = re.sub(r'[^\w\s/-]', '', name).strip()
    box = f'({lat - span_deg:.5f},{lon - span_deg:.5f},{lat + span_deg:.5f},{lon + span_deg:.5f})'
    # OSM names are title-cased ("Mai Chí Thọ"); listings are often typed in lower case.
    title = ' '.join(w[:1].upper() + w[1:] for w in clean.split())
    names = dict.fromkeys(f'{prefix}{n}' for n in (clean, title) for prefix in ('', 'Đường ', 'Phố '))
    ways = ''.join(f'way["highway"]["name"="{n}"]{box};' for n in names)
    return f'[out:json][timeout:20];({ways});out geom;'


def _ways(data: dict) -> list[list[tuple[float, float]]]:
    out = []
    for e in data.get('elements') or []:
        pts = [(float(p['lat']), float(p['lon'])) for p in e.get('geometry') or [] if 'lat' in p and 'lon' in p]
        if len(pts) >= 2:
            out.append(pts)
    return out


def _close(a: tuple[float, float], b: tuple[float, float]) -> bool:
    # Flat approximation: fine at junction scale and much cheaper than haversine in the pairwise scan.
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * cos(radians(a[0]))
    return dx * dx + dy * dy <= JOIN_M * JOIN_M


def _near(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> bool:
    """Joined when an end of one lies on or near the other (shared nodes included)."""
    return any(_close(x, y) for x in (a[0], a[-1]) for y in b) or any(_close(x, y) for x in (b[0], b[-1]) for y in a)


def _thin(lines: list[list[tuple[float, float]]]) -> list[list[list[float]]]:
    total = sum(len(line) for line in lines)
    step = max(1, -(-total // MAX_PATH_POINTS))
    out = []
    for line in lines:
        kept = line[::step]
        if kept[-1] != line[-1]:
            kept.append(line[-1])
        out.append([[round(lat, 6), round(lon, 6)] for lat, lon in kept])
    return out


def street_area(data: dict, reference: tuple[float, float]) -> dict | None:
    """Circle covering the road the reference point sits on.

    Only ways joined to the one nearest the reference count, so a same-named road in another
    district does not stretch the circle.
    """
    ways = _ways(data)
    if not ways:
        return None
    start = min(range(len(ways)), key=lambda i: min(distance_m(reference, p) for p in ways[i]))
    if min(distance_m(reference, p) for p in ways[start]) > 1500:
        return None
    picked, frontier = {start}, [start]
    while frontier:
        i = frontier.pop()
        for j in range(len(ways)):
            if j not in picked and _near(ways[i], ways[j]):
                picked.add(j)
                frontier.append(j)
    lines = [ways[i] for i in sorted(picked)]
    pts = [p for line in lines for p in line]
    lats, lons = [p[0] for p in pts], [p[1] for p in pts]
    center = ((min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2)
    reach = max(distance_m(center, p) for p in pts) + MARGIN_M
    return {
        'lat': round(center[0], 6),
        'lon': round(center[1], 6),
        'radius_m': int(min(MAX_RADIUS_M, max(MIN_RADIUS_M, reach))),
        'length_m': int(sum(distance_m(a, b) for line in lines for a, b in zip(line, line[1:], strict=False))),
        'path': _thin(lines),
    }
