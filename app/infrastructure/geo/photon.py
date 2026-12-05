import asyncio
import time

import httpx

_VN_BBOX = '102.1,8.1,109.6,23.4'


class PhotonGeocoder:
    endpoint = 'https://photon.komoot.io/api/'
    user_agent = 'RealtorAI-dev/0.1'

    def __init__(self, min_interval: float = 1.0):
        self.min_interval = min_interval
        self._lock = asyncio.Lock()
        self._last = 0.0
        self._cache: dict[str, dict[str, object] | None] = {}

    async def geocode(self, query: str) -> dict[str, object] | None:
        key = query.casefold().strip()
        if not key:
            return None
        if key in self._cache:
            return self._cache[key]
        async with self._lock:
            delay = self.min_interval - (time.monotonic() - self._last)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last = time.monotonic()
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(6.0, connect=3.0), headers={'User-Agent': self.user_agent}
                ) as client:
                    r = await client.get(self.endpoint, params={'q': query[:200], 'limit': 1, 'bbox': _VN_BBOX})
                r.raise_for_status()
                features = [
                    f for f in r.json().get('features') or [] if (f.get('properties') or {}).get('countrycode') == 'VN'
                ]
            except (httpx.HTTPError, ValueError):
                features = []
            result = None
            if features:
                f = features[0]
                lon, lat = f['geometry']['coordinates'][:2]
                p = f.get('properties') or {}
                parts = [p.get(k) for k in ('name', 'street', 'district', 'city', 'state', 'country') if p.get(k)]
                result = {
                    'lat': float(lat),
                    'lon': float(lon),
                    'precision': 'address' if p.get('housenumber') else 'approximate',
                    'display_name': ', '.join(dict.fromkeys(parts))[:300],
                }
            self._cache[key] = result
            if len(self._cache) > 500:
                self._cache.pop(next(iter(self._cache)))
            return result


photon_geocoder = PhotonGeocoder()
