import re
from dataclasses import dataclass

from app.domain.services.normalize import strip_accents

_DENTAL = re.compile(r'^\s*(nha khoa|phong kham|dental)\b')

CATEGORIES: dict[str, str] = {
    'townhall': 'UBND / cơ quan hành chính',
    'school': 'Trường học',
    'kindergarten': 'Mầm non',
    'university': 'Đại học / cao đẳng',
    'hospital': 'Bệnh viện',
    'clinic': 'Phòng khám / trạm y tế',
    'market': 'Chợ',
    'supermarket': 'Siêu thị / TTTM',
    'park': 'Công viên',
}

_OSM: dict[tuple[str, str], str] = {
    ('amenity', 'townhall'): 'townhall',
    ('amenity', 'school'): 'school',
    ('amenity', 'kindergarten'): 'kindergarten',
    ('amenity', 'university'): 'university',
    ('amenity', 'college'): 'university',
    ('amenity', 'hospital'): 'hospital',
    ('amenity', 'clinic'): 'clinic',
    ('amenity', 'doctors'): 'clinic',
    ('healthcare', 'centre'): 'clinic',
    ('amenity', 'marketplace'): 'market',
    ('shop', 'supermarket'): 'supermarket',
    ('shop', 'mall'): 'supermarket',
    ('leisure', 'park'): 'park',
}


@dataclass(frozen=True)
class Poi:
    source_ref: str
    category: str
    name: str
    lat: float
    lng: float
    address: str | None = None


def category_of(tags: dict[str, str]) -> str | None:
    for (k, v), cat in _OSM.items():
        if tags.get(k) == v:
            return cat
    return None


def overpass_query(lat: float, lng: float, radius_m: int) -> str:
    around = f'(around:{radius_m},{lat:.6f},{lng:.6f})'
    parts = (
        f'nwr["amenity"~"^(townhall|school|kindergarten|university|college|hospital|clinic|doctors|marketplace)$"]{around};',
        f'nwr["healthcare"="centre"]{around};',
        f'nwr["shop"~"^(supermarket|mall)$"]{around};',
        f'nwr["leisure"="park"]["name"]{around};',
    )
    return '[out:json][timeout:40];(' + ''.join(parts) + ');out center tags;'


def parse_overpass(data: dict) -> list[Poi]:
    out: dict[str, Poi] = {}
    for e in data.get('elements', []):
        tags = e.get('tags') or {}
        name = (tags.get('name:vi') or tags.get('name') or '').strip()
        cat = category_of(tags)
        lat = e.get('lat', (e.get('center') or {}).get('lat'))
        lng = e.get('lon', (e.get('center') or {}).get('lon'))
        if not name or cat is None or lat is None or lng is None:
            continue
        if cat == 'hospital' and _DENTAL.match(strip_accents(name).lower()):
            cat = 'clinic'
        ref = f'osm:{e.get("type", "x")[0]}{e.get("id")}'
        street = ' '.join(x for x in (tags.get('addr:housenumber'), tags.get('addr:street')) if x)
        out[ref] = Poi(ref, cat, name[:200], float(lat), float(lng), street or None)
    return list(out.values())
