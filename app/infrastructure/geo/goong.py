import asyncio

import httpx

from app.infrastructure.config import get_settings


def _result_precision(result: dict) -> str:
    raw_types = result.get('types')
    types = {str(item).casefold() for item in raw_types} if isinstance(raw_types, list) else set()
    return 'address' if types & {'house_number', 'building'} else 'approximate'


class GoongGeocoder:
    endpoint = 'https://rsapi.goong.io/geocode'

    def __init__(self, api_key: str, min_interval: float = 0.25):
        self.api_key = api_key
        self.min_interval = min_interval

    async def geocode(self, query: str) -> dict[str, object] | None:
        if not query.strip():
            return None
        await asyncio.sleep(self.min_interval)
        async with httpx.AsyncClient(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
            r = await client.get(self.endpoint, params={'address': query, 'api_key': self.api_key})
        r.raise_for_status()
        results = r.json().get('results') or []
        if not results:
            return None
        top = results[0]
        loc = top['geometry']['location']
        return {
            'lat': float(loc['lat']),
            'lon': float(loc['lng']),
            'precision': _result_precision(top),
            'display_name': str(top.get('formatted_address') or '')[:300],
        }


def goong_geocoder() -> GoongGeocoder | None:
    key = get_settings().goong_api_key
    return GoongGeocoder(key) if key else None


def default_geocoder():
    g = goong_geocoder()
    if g is not None:
        return g, 'goong'
    from app.infrastructure.geo.nominatim import nominatim_geocoder

    return nominatim_geocoder, 'nominatim'
