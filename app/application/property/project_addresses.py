"""Find where a project is when the inventory sheet only names it: read its address from the web, then geocode.

The sheet carries no address column, and geocoding a bare project name misses about a third of projects.
Pipeline per project: web search -> an LLM reads the address out of the snippets (or says it cannot)
-> geocode the most precise part of that address that resolves.
"""

import asyncio
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from app.application.property.geocode_projects import Geocoder, clean_name
from app.domain.entities import WebHit
from app.domain.repositories import UnitOfWork
from app.domain.services.normalize import strip_accents

log = logging.getLogger(__name__)

MIN_CONFIDENCE = 0.6


class Search(Protocol):
    def search(self, query: str, max_results: int) -> list[WebHit]: ...


# (project name, snippets) -> {'address', 'ward', 'district', 'province', 'confidence', 'source_url'} or None
ReadAddress = Callable[[str, list[WebHit]], dict | None]


@dataclass
class AddressResult:
    project_id: int
    name: str
    address: dict | None = None
    location: dict | None = None
    # address | place | ward | district: which part of the address the pin comes from
    level: str | None = None
    notes: list[str] = field(default_factory=list)


_ADMIN = re.compile(
    r'^(?:phường|p\.|xã|thị trấn|tt\.|quận|q\.|huyện|thị xã|tx\.|thành phố|tp\.?|tỉnh)\s*', re.IGNORECASE
)
_NOT_A_PLACE = re.compile(r'^(?:số|lô|tòa|block|mặt tiền|đối diện|gần|ngã|km)\b|^\d', re.IGNORECASE)


# 2025 merger: old province -> the province it now belongs to. Web pages still use the old names,
# OpenStreetMap already uses the new ones, so either may appear in a correct geocoder answer.
_MERGED = {
    'ha giang': 'tuyen quang', 'yen bai': 'lao cai', 'bac kan': 'thai nguyen', 'vinh phuc': 'phu tho',
    'hoa binh': 'phu tho', 'bac giang': 'bac ninh', 'thai binh': 'hung yen', 'hai duong': 'hai phong',
    'ha nam': 'ninh binh', 'nam dinh': 'ninh binh', 'quang binh': 'quang tri', 'quang nam': 'da nang',
    'kon tum': 'quang ngai', 'binh dinh': 'gia lai', 'ninh thuan': 'khanh hoa', 'dak nong': 'lam dong',
    'binh thuan': 'lam dong', 'phu yen': 'dak lak', 'binh duong': 'ho chi minh', 'ba ria vung tau': 'ho chi minh',
    'ba ria - vung tau': 'ho chi minh', 'binh phuoc': 'dong nai', 'long an': 'tay ninh', 'soc trang': 'can tho',
    'hau giang': 'can tho', 'ben tre': 'vinh long', 'tra vinh': 'vinh long', 'tien giang': 'dong thap',
    'bac lieu': 'ca mau', 'kien giang': 'an giang',
}  # fmt: skip
_ESTATE = re.compile(r'^(?:khu đô thị|kđt|khu đt|khu dân cư|kdc|dự án)\s+', re.IGNORECASE)
_STREET = re.compile(r'^(?:đường|đại lộ|quốc lộ|tỉnh lộ|phố|ngã tư|ngã ba)\b', re.IGNORECASE)


def _fold(text: str) -> str:
    return re.sub(r'\s+', ' ', strip_accents(str(text or '')).casefold().replace('đ', 'd')).strip()


_ENGLISH = re.compile(r'\s+(?:ward|district|city|province|commune|town)$', re.IGNORECASE)
_SPELLING = {'hanoi': 'ha noi', 'saigon': 'ho chi minh', 'danang': 'da nang', 'haiphong': 'hai phong'}


def _bare(admin: str) -> str:
    """'Phường An Phú' -> 'an phu', 'TP. Thủ Đức' -> 'thu duc', 'Cau Giay District' -> 'cau giay'."""
    bare = _fold(_ENGLISH.sub('', _ADMIN.sub('', str(admin or '').strip())))
    return _SPELLING.get(bare, bare)


def _provinces(province: str) -> set[str]:
    bare = _bare(province).replace('tp ', '').replace('hcm', 'ho chi minh').strip()
    if bare in {'tp ho chi minh', 'ho chi minh city', 'sai gon'}:
        bare = 'ho chi minh'
    return {bare, _MERGED.get(bare, bare)} if bare else set()


def _queries(address: dict) -> list[tuple[str, str, str]]:
    """(level, query, name the geocoder's answer must contain), most precise first.

    A free-text geocoder happily returns some house in the next ward, so every answer is checked
    against a name it must mention: the ward, the named place (e.g. Vinhomes Ocean Park 3) or the district.
    """
    ward, district, province = (str(address.get(k) or '').strip() for k in ('ward', 'district', 'province'))
    street = str(address.get('address') or '').strip()
    out = []
    if street and (ward or district):
        out.append(('address', street, _bare(ward) or _bare(district)))
    # Named places inside the address: urban areas and estates are often on the map when the street is not.
    for part in (p.strip() for p in re.split(r'[,;]', street)):
        # OSM names the estate itself ("Vinhomes Ocean Park 3"), not "Khu đô thị Vinhomes Ocean Park 3".
        part = _ESTATE.sub('', part).strip()
        bare = _bare(part)
        if not part or _NOT_A_PLACE.search(part) or _ADMIN.match(part) or len(bare) < 5:
            continue
        if bare in {_bare(ward), _bare(district), _bare(province)}:
            continue
        if _STREET.match(part):
            # Road names repeat across the country: also require the ward (or district) in the answer.
            area = _bare(ward) or _bare(district)
            if area:
                out.append(('place', ', '.join(p for p in (part, ward or district, province) if p), f'{bare}|{area}'))
            continue
        out.append(('place', ', '.join(p for p in (part, province) if p), bare))
    if ward and province:
        out.append(('ward', ', '.join(p for p in (ward, district, province) if p), _bare(ward)))
    if district and province:
        out.append(('district', f'{district}, {province}', _bare(district)))
    seen, unique = set(), []
    for q in out:
        if q[1] not in seen:
            seen.add(q[1])
            unique.append(q)
    return unique


def _confirms(hit: dict, needle: str, provinces: set[str] = frozenset(), level: str = 'place') -> bool:
    """Is this geocoder answer really the place we asked for?

    display_name reads "<feature name>, <smaller area>, ..., <province>, <postcode>, Việt Nam". A ward or
    district must appear in the areas, not just inside the feature's own name (a hospital called
    "Vân Đồn" can sit on another island), and the province must be among the last areas named.
    """
    parts = [_fold(p).replace('-', ' ') for p in str(hit.get('display_name') or '').split(',')]
    parts = [p for p in parts if p and not p.isdigit() and p not in {'viet nam', 'vietnam'}]
    if not parts:
        return False
    # The feature's own name counts only for a named place, or when the feature is itself the ward/district.
    own_name_counts = level == 'place' or _ADMIN.match(str(hit.get('display_name') or '').split(',')[0].strip())
    areas = ', '.join(parts if own_name_counts else parts[1:])
    names = [n.replace('-', ' ') for n in needle.split('|') if n]
    if not names or not all(n in areas for n in names):
        return False
    if not provinces:
        return True
    # The province is one of the last areas named (OSM sometimes appends an estate after it).
    tail = ', '.join(parts[-3:])
    return any(p.replace('-', ' ') in tail for p in provinces)


async def locate(
    pid: int,
    name: str,
    search: Search,
    read: ReadAddress,
    geocoders: list[Geocoder],
    max_results: int = 5,
    known: dict | None = None,
) -> AddressResult:
    res = AddressResult(pid, name)
    plain = clean_name(name)
    if known is not None:
        if float(known.get('confidence') or 0) < MIN_CONFIDENCE:
            res.address = known
            res.notes.append('no confident address in web results')
            return res
        return await _pin(res, known, geocoders)
    try:
        hits = await asyncio.to_thread(search.search, f'Dự án {plain} địa chỉ ở đâu', max_results)
    except Exception as e:
        res.notes.append(f'search failed: {str(e)[:120]}')
        return res
    if not hits:
        res.notes.append('no web results')
        return res
    try:
        found = await asyncio.to_thread(read, plain, hits)
    except Exception as e:
        res.notes.append(f'address reader failed: {str(e)[:120]}')
        return res
    if not found or float(found.get('confidence') or 0) < MIN_CONFIDENCE:
        res.notes.append('no confident address in web results')
        res.address = found
        return res
    return await _pin(res, found, geocoders)


async def _pin(res: AddressResult, found: dict, geocoders: list[Geocoder]) -> AddressResult:
    res.address = found
    provinces = _provinces(str(found.get('province') or ''))
    for level, query, needle in _queries(found):
        for geo in geocoders:
            try:
                hit = await geo.geocode(query)
            except Exception:
                hit = None
            if hit and _confirms(hit, needle, provinces, level):
                res.location, res.level = hit, level
                return res
            if hit:
                res.notes.append(f'rejected {level} match: {str(hit.get("display_name"))[:80]}')
    res.notes.append('address found but not geocoded')
    return res


async def research(
    uow_factory: Callable[[], UnitOfWork],
    search: Search,
    read: ReadAddress,
    geocoders: list[Geocoder],
    *,
    limit: int | None = None,
    apply: bool = False,
    known: dict[str, dict] | None = None,
) -> dict:
    """known: project name -> address already read (a previous run's output), so only geocoding is redone."""
    with uow_factory() as uow:
        todo = uow.listings.projects_without_location()
    if limit:
        todo = todo[:limit]
    results = []
    for pid, name in todo:
        r = await locate(pid, name, search, read, geocoders, known=(known or {}).get(name))
        results.append(r)
        if apply and r.location:
            a = r.address or {}
            with uow_factory() as uow:
                uow.listings.set_project_address(
                    pid,
                    address=a.get('address') or None,
                    ward=a.get('ward') or None,
                    province=a.get('province') or None,
                )
                uow.listings.set_location(
                    pid, float(r.location['lat']), float(r.location['lon']), f'web_address:{r.level}'
                )
                uow.commit()
        log.info('%s -> %s %s', name, r.level or '-', (r.address or {}).get('address') or r.notes)
    return {
        'checked': len(results),
        'located': sum(1 for r in results if r.location),
        'applied': apply,
        'results': [
            {
                'project': r.name,
                'address': r.address,
                'level': r.level,
                'match': (r.location or {}).get('display_name'),
                'lat': (r.location or {}).get('lat'),
                'lng': (r.location or {}).get('lon'),
                'notes': r.notes,
            }
            for r in results
        ],
    }


def run(*args, **kwargs) -> dict:
    return asyncio.run(research(*args, **kwargs))
