import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError, as_completed

import httpx

from app.domain.housing.poi import Poi, overpass_query, parse_overpass
from app.infrastructure.geo.wikidata_images import enrich_poi_images

log = logging.getLogger(__name__)

MIRRORS = (
    'https://overpass-api.de/api/interpreter',
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
)
_UA = 'realtor-ai/0.1 (inventory map, low volume)'


class OverpassError(RuntimeError):
    pass


class StreetAreaUnavailable(RuntimeError):
    """Every road source failed; ask again later."""


class OverpassClient:
    def __init__(
        self,
        mirrors: tuple[str, ...] = MIRRORS,
        timeout: float = 60.0,
        retries: int = 2,
        backoff: float = 15.0,
    ):
        self.mirrors = mirrors
        self.timeout = timeout
        self.retries = retries
        self.backoff = backoff

    def _post(self, url: str, query: str) -> dict:
        with httpx.Client(timeout=self.timeout, headers={'User-Agent': _UA, 'Accept': 'application/json'}) as client:
            response = client.post(url, data={'data': query})
        response.raise_for_status()
        if not response.content.lstrip().startswith(b'{'):
            raise OverpassError('non-JSON response')
        return json.loads(response.content)

    def around(self, lat: float, lng: float, radius_m: int) -> list[Poi]:
        query = overpass_query(lat, lng, radius_m)
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            for url in self.mirrors:
                try:
                    return enrich_poi_images(parse_overpass(self._post(url, query)))
                except Exception as e:
                    last = e
                    log.info('overpass %s failed: %s', url, e)
            time.sleep(self.backoff * (attempt + 1))
        raise OverpassError(f'all Overpass mirrors failed: {last}')


# The main public servers are often at capacity; this one answered road lookups in about 2 s when they timed out.
STREET_MIRRORS = ('https://overpass.private.coffee/api/interpreter', *MIRRORS)


class OverpassStreetArea:
    """Whole-road circle for street-level listings, cached per road and rough location."""

    def __init__(self, client: OverpassClient | None = None, fallback=None, cache_size: int = 300):
        self.client = client or OverpassClient(mirrors=STREET_MIRRORS, timeout=25, retries=0, backoff=0)
        # fallback(name, lat, lon) -> Overpass-shaped data or None, used when every mirror fails.
        self.fallback = fallback
        self.cache_size = cache_size
        self._cache: dict[tuple[str, float, float], dict | None] = {}

    def area(self, name: str, lat: float, lon: float) -> dict | None:
        from app.domain.housing.street_area import overpass_street_query, street_area

        key = (name.casefold().strip(), round(lat, 2), round(lon, 2))
        if key in self._cache:
            return self._cache[key]
        query = overpass_street_query(name, lat, lon)
        # Ask every mirror at once and keep the first good answer: public servers are often at capacity.
        pool = ThreadPoolExecutor(max_workers=len(self.client.mirrors))
        futures = [pool.submit(self.client._post, url, query) for url in self.client.mirrors]
        data = None
        try:
            for done in as_completed(futures, timeout=self.client.timeout + 2):
                try:
                    reply = done.result()
                except Exception as e:
                    log.info('overpass street lookup failed: %s', e)
                    continue
                # An overloaded server can answer JSON with only a "remark"; that is a failure, not "no road".
                if reply.get('elements') or not reply.get('remark'):
                    data = reply
                    break
                log.info('overpass street remark: %s', str(reply.get('remark'))[:200])
        except TimeoutError:
            log.info('overpass street lookup timed out for %s', name)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
        if data is None and self.fallback:
            data = self.fallback(name, lat, lon)
            if data is not None and not data.get('elements'):
                data = None  # a busy day, not proof the road is missing: let the next request try Overpass
        if data is None:
            raise StreetAreaUnavailable(name)  # not cached, so the next request tries again
        result = street_area(data, (lat, lon))
        if len(self._cache) >= self.cache_size:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = result
        return result
