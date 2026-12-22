import logging
import time
from collections.abc import Callable
from dataclasses import asdict, replace
from urllib.parse import quote

from app.domain.entities import ParsedQuery, UnitFilter, WebHit, WebListingFilter
from app.domain.enums import UnitStatus
from app.domain.housing.query_parser import bedroom_types, parse_query
from app.domain.housing.regions import region_of
from app.domain.repositories import UnitOfWork, WebSearchProvider
from app.domain.services.normalize import norm_text, strip_accents

log = logging.getLogger(__name__)

_NAMES_TTL = 300
_MAX_PROJECTS = 10


def maps_link(name: str, location: dict | None, map_url: str | None, province: str | None = None) -> str:
    if map_url:
        return map_url
    if location:
        return f'https://www.google.com/maps/search/?api=1&query={location["lat"]},{location["lng"]}'
    q = f'{name} {province}' if province else name
    return f'https://www.google.com/maps/search/?api=1&query={quote(q)}'


def with_links(p: dict) -> dict:
    p = dict(p)
    p['links'] = {
        'google_maps': maps_link(p['name'], p.get('location'), p.pop('map_url', None), p.get('province')),
        'website': p.pop('website', None),
    }
    return p


def filter_from_parsed(pq: ParsedQuery, limit: int, offset: int, include_sold: bool) -> UnitFilter:
    types = list(pq.unit_types)
    if pq.bedrooms is not None and not types:
        types = bedroom_types(pq.bedrooms)
    return UnitFilter(
        project_ids=list(pq.project_ids),
        unit_types=types,
        price_min=pq.price_min,
        price_max=pq.price_max,
        area_min=pq.area_min,
        area_max=pq.area_max,
        directions=list(pq.directions),
        statuses=[s.value for s in UnitStatus] if include_sold else [],
        limit=limit,
        offset=offset,
    )


def _fold(s: str) -> str:
    return ' '.join(strip_accents(s).lower().split())


class SearchService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        web: WebSearchProvider | None,
        web_ttl_days: int = 7,
        web_max_results: int = 5,
    ):
        self.uow_factory = uow_factory
        self.web = web
        self.web_ttl_days = web_ttl_days
        self.web_max_results = web_max_results
        self._names: list[tuple[int, str]] = []
        self._names_at = 0.0

    def project_names(self) -> list[tuple[int, str]]:
        if not self._names or time.monotonic() - self._names_at > _NAMES_TTL:
            with self.uow_factory() as uow:
                self._names = uow.listings.project_names()
            self._names_at = time.monotonic()
        return self._names

    def _by_location(self, pq: ParsedQuery) -> list[int]:
        if not pq.location_text:
            return []
        loc = _fold(pq.location_text)
        return sorted({pid for pid, name in self.project_names() if loc in _fold(name)})

    def search(
        self,
        q: str,
        limit: int = 20,
        offset: int = 0,
        include_sold: bool = False,
        use_web: bool = True,
        channel: str | None = None,
        with_poster: bool = False,
    ) -> dict:
        t0 = time.perf_counter()
        pq = parse_query(q, self.project_names())
        notes: list[str] = []
        region = None
        named_projects = list(pq.project_ids)
        if pq.location_text and not pq.project_ids:
            by_name = set(self._by_location(pq))
            region = region_of(pq.location_text)
            by_point: set[int] = set()
            if region:
                with self.uow_factory() as uow:
                    by_point = set(uow.listings.projects_in_bbox(region[1]))
            ids = sorted(by_name | by_point)
            if ids:
                pq.project_ids = ids
                area = region[0] if region else pq.location_text
                notes.append(
                    f'Lọc khu vực "{area}" theo vị trí dự án (gần đúng, chưa xác minh); '
                    'dự án chưa có tọa độ sẽ không hiện.'
                )
            else:
                notes.append(f'Chưa có vị trí dự án ở "{pq.location_text}" nên chưa lọc được khu vực.')
        f = replace(filter_from_parsed(pq, limit, offset, include_sold), with_poster=with_poster)
        with self.uow_factory() as uow:
            units, total = uow.listings.find_units(f)
            projects = uow.listings.project_stats(replace(f, limit=limit, offset=0), None, _MAX_PROJECTS)
            projects_total = uow.listings.count_projects(f)
        web = self._web(q, pq) if use_web else {'status': 'skipped', 'items': []}
        web_listings = self._saved_web(pq, named_projects, region, limit)
        took = int((time.perf_counter() - t0) * 1000)
        self._log(q, pq, total, projects_total, web, took, channel)
        return {
            'query': q,
            'parsed': asdict(pq),
            'summary': {'units_total': total, 'projects_total': projects_total},
            'projects': [with_links(p) for p in projects],
            'units': {'items': units, 'total': total, 'limit': limit, 'offset': offset},
            'web': web,
            'web_listings': web_listings,
            'notes': notes,
            'took_ms': took,
        }

    def _saved_web(self, pq: ParsedQuery, named_projects: list[int], region, limit: int) -> dict:
        f = WebListingFilter(
            project_ids=named_projects,
            unit_types=list(pq.unit_types),
            category=pq.category,
            bedrooms=pq.bedrooms,
            price_min=pq.price_min,
            price_max=pq.price_max,
            area_min=pq.area_min,
            area_max=pq.area_max,
            bbox=region[1] if region and not named_projects else None,
            limit=limit,
        )
        try:
            with self.uow_factory() as uow:
                items, total = uow.web_listings.find(f)
            return {'items': items, 'total': total}
        except Exception as e:
            log.warning('saved web listings failed: %s', e)
            return {'items': [], 'total': 0}

    def _web_query(self, q: str, pq: ParsedQuery) -> str:
        if len(pq.project_names) == 1 or (pq.project_names and len(pq.project_ids) <= 3):
            return f'dự án {pq.project_names[0]} giá bán vị trí'
        return f'{q} bất động sản'

    def _web(self, q: str, pq: ParsedQuery) -> dict:
        if self.web is None:
            return {'status': 'disabled', 'items': []}
        wq = self._web_query(q, pq)
        key = norm_text(wq).lower()
        pid = pq.project_ids[0] if len(pq.project_ids) == 1 else None
        try:
            with self.uow_factory() as uow:
                cached = uow.web_cache.get(key, self.web_ttl_days)
            if cached is not None:
                return {'status': 'cached', 'items': [self._hit(h) for h in cached]}
            hits = [replace(h, project_id=pid) for h in self.web.search(wq, self.web_max_results)]
            with self.uow_factory() as uow:
                uow.web_cache.put(key, self.web.name, hits)
                uow.commit()
            return {'status': 'ok', 'items': [self._hit(h) for h in hits]}
        except Exception as e:
            log.warning('web search failed: %s', e)
            return {'status': 'error', 'items': []}

    @staticmethod
    def _hit(h: WebHit) -> dict:
        return asdict(h)

    def _log(self, q: str, pq: ParsedQuery, units: int, projects: int, web: dict, took: int, channel: str | None):
        try:
            with self.uow_factory() as uow:
                uow.search_logs.add(
                    {
                        'query': q,
                        'parsed': asdict(pq),
                        'parser': 'rule',
                        'channel': channel,
                        'unit_hits': units,
                        'project_hits': projects,
                        'web_hits': len(web['items']),
                        'web_status': web['status'],
                        'took_ms': took,
                    }
                )
                uow.commit()
        except Exception as e:
            log.warning('search log failed: %s', e)

    def units(self, f: UnitFilter) -> dict:
        with self.uow_factory() as uow:
            items, total = uow.listings.find_units(f)
        return {'items': items, 'total': total, 'limit': f.limit, 'offset': f.offset}

    def unit(self, unit_id: int) -> dict | None:
        with self.uow_factory() as uow:
            return uow.listings.get_unit(unit_id)

    def projects(self, q: str | None, limit: int, offset: int) -> dict:
        ids = None
        if q:
            pq = parse_query(q, self.project_names())
            ids = pq.project_ids or sorted({pid for pid, name in self.project_names() if _fold(q) in _fold(name)})
        with self.uow_factory() as uow:
            items, total = uow.listings.list_projects(ids, limit, offset)
        return {'items': [with_links(p) for p in items], 'total': total, 'limit': limit, 'offset': offset}

    def project(self, project_id: int) -> dict | None:
        with self.uow_factory() as uow:
            items, _ = uow.listings.list_projects([project_id], 1, 0)
        return with_links(items[0]) if items else None

    def map_projects(self, bbox: tuple[float, float, float, float] | None) -> dict:
        with self.uow_factory() as uow:
            rows = uow.listings.map_features(bbox)
        return {
            'type': 'FeatureCollection',
            'features': [
                {
                    'type': 'Feature',
                    'geometry': {'type': 'Point', 'coordinates': [p['location']['lng'], p['location']['lat']]},
                    'properties': {
                        'id': p['id'],
                        'name': p['name'],
                        'units': p['stats']['units'],
                        'price_min': p['stats']['price_min'],
                        'price_max': p['stats']['price_max'],
                    },
                }
                for p in rows
            ],
        }
