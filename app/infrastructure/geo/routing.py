import json
import urllib.parse
import urllib.request

from app.domain.housing.routing import Route, decode_polyline

_UA = 'realtor-ai/0.1 (inventory map, low volume)'
_OSRM = {
    'drive': 'https://routing.openstreetmap.de/routed-car/route/v1/driving/',
    'walk': 'https://routing.openstreetmap.de/routed-foot/route/v1/driving/',
}


def _get(url: str, timeout: float) -> dict:
    req = urllib.request.Request(url, headers={'User-Agent': _UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class OsrmRouter:
    name = 'osrm'

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout

    def route(self, a: tuple[float, float], b: tuple[float, float], mode: str) -> Route | None:
        coords = f'{a[1]:.6f},{a[0]:.6f};{b[1]:.6f},{b[0]:.6f}'
        d = _get(_OSRM[mode] + coords + '?overview=full&geometries=geojson', self.timeout)
        if d.get('code') != 'Ok' or not d.get('routes'):
            return None
        r = d['routes'][0]
        path = [(float(lat), float(lng)) for lng, lat in r['geometry']['coordinates']]
        return Route(mode, int(round(r['distance'])), int(round(r['duration'])), self.name, path)


class GoongRouter:
    name = 'goong'
    _URL = 'https://rsapi.goong.io/Direction'

    def __init__(self, api_key: str, timeout: float = 15.0):
        self.api_key = api_key
        self.timeout = timeout

    def route(self, a: tuple[float, float], b: tuple[float, float], mode: str) -> Route | None:
        q = urllib.parse.urlencode(
            {
                'origin': f'{a[0]:.6f},{a[1]:.6f}',
                'destination': f'{b[0]:.6f},{b[1]:.6f}',
                'vehicle': 'car' if mode == 'drive' else 'bike',
                'api_key': self.api_key,
            }
        )
        d = _get(f'{self._URL}?{q}', self.timeout)
        routes = d.get('routes') or []
        if not routes:
            return None
        leg = routes[0]['legs'][0]
        path = decode_polyline(routes[0]['overview_polyline']['points'])
        return Route(mode, int(leg['distance']['value']), int(leg['duration']['value']), self.name, path)


def default_router(goong_key: str):
    return GoongRouter(goong_key) if goong_key else OsrmRouter()
