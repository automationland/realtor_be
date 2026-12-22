"""Conservative public Nominatim geocoding and bounded POI search."""

import asyncio
import logging
import re
import time
from threading import Lock

import httpx

from app.domain.housing.poi import Poi, poi_image_url, poi_wikidata_id
from app.domain.housing.routing import straight_m
from app.domain.services.normalize import strip_accents
from app.infrastructure.geo.wikidata_images import enrich_poi_images

log = logging.getLogger(__name__)
_REQUEST_LOCK = Lock()
_LAST_REQUEST = 0.0
_USER_AGENT = 'RealtorAI-local-housing-search/0.1'
_ENDPOINT = 'https://nominatim.openstreetmap.org/search'


def _nominatim_get(params: dict[str, object]) -> list[dict]:
    """Share a one-request-per-second limiter across geocoding and POI lookups."""
    global _LAST_REQUEST
    with _REQUEST_LOCK:
        delay = 1.05 - (time.monotonic() - _LAST_REQUEST)
        if delay > 0:
            time.sleep(delay)
        _LAST_REQUEST = time.monotonic()
        response = httpx.get(
            _ENDPOINT,
            params=params,
            headers={'User-Agent': _USER_AGENT, 'Accept-Language': 'vi,en;q=0.8'},
            timeout=httpx.Timeout(8.0, connect=3.0),
        )
        response.raise_for_status()
        result = response.json()
        if not isinstance(result, list):
            raise ValueError('Invalid Nominatim response')
        return result


class NominatimGeocoder:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._cache: dict[str, dict[str, object] | None] = {}

    async def geocode(self, query: str) -> dict[str, object] | None:
        key = query.casefold().strip()
        if not key:
            return None
        if key in self._cache:
            return self._cache[key]

        async with self._lock:
            if key in self._cache:
                return self._cache[key]
            try:
                results = await asyncio.to_thread(
                    _nominatim_get,
                    {
                        'q': f'{query}, Việt Nam',
                        'format': 'jsonv2',
                        'limit': 1,
                        'countrycodes': 'vn',
                        'addressdetails': 1,
                    },
                )
                result = results[0] if results else None
                if result:
                    address = result.get('address') or {}
                    result = {
                        'lat': float(result['lat']),
                        'lon': float(result['lon']),
                        'precision': 'address'
                        if address.get('house_number')
                        or result.get('type') in {'house', 'building', 'apartments', 'residential'}
                        else 'approximate',
                        'display_name': str(result.get('display_name') or '')[:300],
                    }
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                result = None
            self._cache[key] = result
            if len(self._cache) > 300:
                self._cache.pop(next(iter(self._cache)))
            return result


class NominatimStreetGeocoder:
    """Return a named road reference, never a house or administrative centroid."""

    def __init__(self):
        self._cache: dict[str, dict | None] = {}

    async def geocode(self, query: str) -> dict | None:
        if query in self._cache:
            return self._cache[query]
        street, city = query.rsplit(',', 1)

        def fold(text):
            return re.sub(r'^(?:duong|pho)\s+', '', strip_accents(text).casefold()).strip()

        result = None
        # Prefer a named road over a nearby shop/building with a similar address.
        for prefix in ('Đường ', 'Phố '):
            rows = await asyncio.to_thread(
                _nominatim_get,
                {
                    'q': f'{prefix}{street}, {city.strip()}, Việt Nam',
                    'format': 'jsonv2',
                    'limit': 5,
                    'countrycodes': 'vn',
                    'addressdetails': 1,
                },
            )
            match = next(
                (
                    row
                    for row in rows
                    if row.get('category') == 'highway'
                    and fold(str(row.get('name') or '')) == fold(street)
                    and strip_accents(city).casefold().strip()
                    in strip_accents(str(row.get('display_name') or '')).casefold()
                ),
                None,
            )
            if match:
                result = {
                    'lat': float(match['lat']),
                    'lon': float(match['lon']),
                    'precision': 'street',
                    'display_name': str(match['display_name'])[:300],
                }
                break
        if len(self._cache) >= 300:
            self._cache.pop(next(iter(self._cache)))
        self._cache[query] = result
        return result


class NominatimPoiSource:
    """Bounded POI lookup used when Overpass is unavailable; results may be incomplete."""

    _queries = (
        ('school', '[school]', 'amenity', {'school'}),
        ('kindergarten', '[kindergarten]', 'amenity', {'kindergarten'}),
        ('university', '[university]', 'amenity', {'university'}),
        ('university', '[college]', 'amenity', {'college'}),
        ('hospital', '[hospital]', 'amenity', {'hospital'}),
        ('clinic', '[clinic]', 'amenity', {'clinic', 'doctors'}),
        ('townhall', '[townhall]', 'amenity', {'townhall'}),
        ('market', '[marketplace]', 'amenity', {'marketplace'}),
        ('supermarket', '[supermarket]', 'shop', {'supermarket'}),
        ('supermarket', '[mall]', 'shop', {'mall'}),
        ('park', '[park]', 'leisure', {'park'}),
    )

    def around(self, lat: float, lng: float, radius_m: int) -> list[Poi]:
        from math import cos, radians

        lat_delta = radius_m / 111_320
        lon_delta = lat_delta / max(cos(radians(lat)), 0.01)
        viewbox = f'{lng - lon_delta},{lat + lat_delta},{lng + lon_delta},{lat - lat_delta}'
        found: dict[str, Poi] = {}
        successes = 0
        for category, query, expected_category, expected_types in self._queries:
            try:
                results = _nominatim_get(
                    {
                        'q': query,
                        'format': 'jsonv2',
                        'limit': 10,
                        'countrycodes': 'vn',
                        'viewbox': viewbox,
                        'bounded': 1,
                        'addressdetails': 1,
                        'extratags': 1,
                    }
                )
                successes += 1
            except (httpx.HTTPError, ValueError) as exc:
                log.info('Nominatim POI query %s failed: %s', query, exc)
                continue
            for item in results:
                try:
                    if item.get('category') != expected_category or item.get('type') not in expected_types:
                        continue
                    poi_lat, poi_lng = float(item['lat']), float(item['lon'])
                    if straight_m((lat, lng), (poi_lat, poi_lng)) > radius_m:
                        continue
                    osm_type = str(item.get('osm_type') or 'node').lower()
                    prefix = {'node': 'n', 'way': 'w', 'relation': 'r'}.get(osm_type, 'n')
                    osm_id = item.get('osm_id')
                    if osm_id is None:
                        continue
                    source_ref = f'osm:{prefix}{osm_id}'
                    name = str(item.get('name') or '').strip()
                    if not name:
                        continue
                    normalized_name = strip_accents(name).casefold()
                    if normalized_name.startswith(('duong ', 'phuong ', 'xa ', 'quan ', 'khu pho ', 'thanh pho ')):
                        continue
                    if category == 'supermarket' and any(
                        word in normalized_name for word in ('cong nhom duc', 'lan can', 'hang rao', 'cau thang')
                    ):
                        continue
                    address = item.get('address') or {}
                    street = ' '.join(str(address.get(k) or '') for k in ('house_number', 'road')).strip()
                    tags = item.get('extratags') or {}
                    found[source_ref] = Poi(
                        source_ref,
                        category,
                        name[:200],
                        poi_lat,
                        poi_lng,
                        street or None,
                        poi_image_url(tags),
                        poi_wikidata_id(tags),
                    )
                except (KeyError, TypeError, ValueError):
                    continue
        if not successes:
            raise RuntimeError('Nominatim POI search unavailable')
        return enrich_poi_images(list(found.values()))


nominatim_geocoder = NominatimGeocoder()
nominatim_street_geocoder = NominatimStreetGeocoder()
nominatim_poi_source = NominatimPoiSource()


_BOUNDARY_CACHE: dict[str, dict | None] = {}


def _boundary_lookup(area: str) -> dict | None:
    """Administrative boundary whose own name matches the first part of `area`, simplified for the map."""
    first = strip_accents(area.split(',')[0]).casefold()
    first = re.sub(r'^(?:quan|huyen|phuong|xa|tinh|thanh pho|tp\.?|thi xa|thi tran)\s+', '', first).strip()
    results = _nominatim_get(
        {
            'q': f'{area}, Việt Nam',
            'format': 'jsonv2',
            'limit': 5,
            'countrycodes': 'vn',
            'polygon_geojson': 1,
            'polygon_threshold': 0.0005,
        }
    )
    for result in results:
        geometry = result.get('geojson') or {}
        if result.get('category') != 'boundary' or result.get('type') != 'administrative':
            continue
        if geometry.get('type') not in {'Polygon', 'MultiPolygon'}:
            continue
        name = str(result.get('name') or str(result.get('display_name') or '').split(',')[0])
        if first and first not in strip_accents(name).casefold():
            continue
        return {
            'name': str(result.get('display_name') or name).split(',')[0].strip(),
            'display_name': str(result.get('display_name') or '')[:300],
            'level': result.get('addresstype'),
            'geojson': geometry,
        }
    return None


async def area_boundary(area: str) -> dict | None:
    """Cached boundary polygon for a requested area; None when OSM has no matching administrative unit."""
    key = area.casefold().strip()
    if not key:
        return None
    if key not in _BOUNDARY_CACHE:
        try:
            _BOUNDARY_CACHE[key] = await asyncio.to_thread(_boundary_lookup, area)
        except Exception as exc:
            log.warning('boundary lookup failed for %s: %s', area, exc)
            return None
    return _BOUNDARY_CACHE[key]


def street_ways(name: str, lat: float, lon: float, span_deg: float = 0.055) -> dict | None:
    """Road pieces named `name` near a point, in Overpass `out geom` shape; None when Nominatim fails.

    Fallback for whole-road circles when every Overpass server is busy: Nominatim returns at most
    40 pieces, so a very long road may come back partly.
    """
    from app.domain.housing.street_area import street_name

    try:
        rows = _nominatim_get(
            {
                'q': f'Đường {name}',
                'format': 'jsonv2',
                'limit': 40,
                'countrycodes': 'vn',
                'polygon_geojson': 1,
                'viewbox': f'{lon - span_deg},{lat + span_deg},{lon + span_deg},{lat - span_deg}',
                'bounded': 1,
            }
        )
    except (httpx.HTTPError, ValueError) as exc:
        log.info('nominatim street ways failed: %s', exc)
        return None
    wanted = strip_accents(name).casefold()
    elements = []
    for row in rows:
        found = street_name(str(row.get('name') or '')) or str(row.get('name') or '')
        if row.get('category') != 'highway' or strip_accents(found).casefold() != wanted:
            continue
        geo = row.get('geojson') or {}
        lines = [geo['coordinates']] if geo.get('type') == 'LineString' else []
        if geo.get('type') == 'MultiLineString':
            lines = geo['coordinates']
        for line in lines:
            elements.append({'type': 'way', 'geometry': [{'lat': p[1], 'lon': p[0]} for p in line]})
    return {'elements': elements}
