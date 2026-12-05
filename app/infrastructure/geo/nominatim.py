"""Conservative public Nominatim geocoding for returned web listing titles."""

import asyncio
import time

import httpx


class NominatimGeocoder:
    endpoint = 'https://nominatim.openstreetmap.org/search'
    user_agent = 'RealtorAI-local-housing-search/0.1'

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._last_request = 0.0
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
            delay = 1.05 - (time.monotonic() - self._last_request)
            if delay > 0:
                await asyncio.sleep(delay)
            self._last_request = time.monotonic()
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(5.0, connect=3.0),
                    headers={'User-Agent': self.user_agent, 'Accept-Language': 'vi,en;q=0.8'},
                ) as client:
                    response = await client.get(self.endpoint, params={
                        'q': f'{query}, Việt Nam',
                        'format': 'jsonv2',
                        'limit': 1,
                        'countrycodes': 'vn',
                        'addressdetails': 1,
                    })
                response.raise_for_status()
                results = response.json()
                result = results[0] if results else None
                if result:
                    address = result.get('address') or {}
                    result = {
                        'lat': float(result['lat']),
                        'lon': float(result['lon']),
                        'precision': 'address' if address.get('house_number') or result.get('type') in {
                            'house', 'building', 'apartments', 'residential'
                        } else 'approximate',
                        'display_name': str(result.get('display_name') or '')[:300],
                    }
            except (httpx.HTTPError, ValueError, KeyError, IndexError):
                result = None
            self._cache[key] = result
            if len(self._cache) > 300:
                self._cache.pop(next(iter(self._cache)))
            return result


nominatim_geocoder = NominatimGeocoder()
