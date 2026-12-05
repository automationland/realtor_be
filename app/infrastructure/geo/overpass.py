import json
import logging
import time
import urllib.parse
import urllib.request

from app.domain.housing.poi import Poi, overpass_query, parse_overpass

log = logging.getLogger(__name__)

MIRRORS = (
    'https://overpass-api.de/api/interpreter',
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
)
_UA = 'realtor-ai/0.1 (inventory map, low volume)'


class OverpassError(RuntimeError):
    pass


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
        body = urllib.parse.urlencode({'data': query}).encode()
        req = urllib.request.Request(url, data=body, headers={'User-Agent': _UA, 'Accept': 'application/json'})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            raw = r.read()
        if not raw.lstrip().startswith(b'{'):
            raise OverpassError('non-JSON response')
        return json.loads(raw)

    def around(self, lat: float, lng: float, radius_m: int) -> list[Poi]:
        query = overpass_query(lat, lng, radius_m)
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            for url in self.mirrors:
                try:
                    return parse_overpass(self._post(url, query))
                except Exception as e:
                    last = e
                    log.info('overpass %s failed: %s', url, e)
            time.sleep(self.backoff * (attempt + 1))
        raise OverpassError(f'all Overpass mirrors failed: {last}')
