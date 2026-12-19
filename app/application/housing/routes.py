import logging
from collections.abc import Callable
from typing import Protocol

from app.domain.housing.poi import CATEGORIES
from app.domain.housing.routing import Route, nearest_center, straight_m, typical_s
from app.domain.repositories import UnitOfWork

log = logging.getLogger(__name__)


class Router(Protocol):
    name: str

    def route(self, a: tuple[float, float], b: tuple[float, float], mode: str) -> Route | None: ...


class RouteUnavailable(RuntimeError):
    pass


class RouteService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], router: Router, cache_days: int = 30):
        self.uow_factory = uow_factory
        self.router = router
        self.cache_days = cache_days

    def project_to_poi(self, project_id: int, poi_id: int, mode: str) -> dict | None:
        with self.uow_factory() as uow:
            project = uow.poi.project_point(project_id)
            poi = uow.poi.get(poi_id)
        if project is None or poi is None or project['location'] is None:
            return None
        return self._route(project, {**poi, 'label': CATEGORIES.get(poi['category'], poi['category'])}, mode)

    def project_to_center(self, project_id: int, mode: str) -> dict | None:
        with self.uow_factory() as uow:
            project = uow.poi.project_point(project_id)
        if project is None or project['location'] is None:
            return None
        c = nearest_center((project['location']['lat'], project['location']['lng']))
        if c is None:
            raise RouteUnavailable('Dự án nằm xa các trung tâm thành phố đã biết.')
        poi = {'id': 0, 'category': 'center', 'name': c[0], 'lat': c[1], 'lng': c[2], 'label': 'Trung tâm'}
        return self._route(project, poi, mode)

    def point_to_poi(self, lat: float, lng: float, poi_id: int, mode: str) -> dict | None:
        with self.uow_factory() as uow:
            poi = uow.poi.get(poi_id)
        if poi is None:
            return None
        origin = {'id': 0, 'name': 'Vị trí căn trên tin đăng', 'location': {'lat': lat, 'lng': lng}}
        return self._route(origin, {**poi, 'label': CATEGORIES.get(poi['category'], poi['category'])}, mode)

    def point_to_center(self, lat: float, lng: float, mode: str) -> dict:
        center = nearest_center((lat, lng))
        if center is None:
            raise RouteUnavailable('Vị trí này nằm xa các trung tâm thành phố đã biết.')
        origin = {'id': 0, 'name': 'Vị trí căn trên tin đăng', 'location': {'lat': lat, 'lng': lng}}
        poi = {'id': 0, 'category': 'center', 'name': center[0], 'lat': center[1], 'lng': center[2], 'label': 'Trung tâm'}
        return self._route(origin, poi, mode)

    def _route(self, project: dict, poi: dict, mode: str) -> dict:
        a = (project['location']['lat'], project['location']['lng'])
        b = (poi['lat'], poi['lng'])
        with self.uow_factory() as uow:
            route = uow.routes.get(mode, a, b, self.cache_days)
        cached = route is not None
        if route is None:
            try:
                route = self.router.route(a, b, mode)
            except Exception as e:
                log.warning('routing failed: %s', e)
                raise RouteUnavailable('Dịch vụ chỉ đường đang bận, thử lại sau.') from e
            if route is None:
                raise RouteUnavailable('Không tìm được đường đi giữa hai điểm này.')
            with self.uow_factory() as uow:
                uow.routes.put(a, b, route)
                uow.commit()
        return {
            'project': {'id': project['id'], 'name': project['name'], 'lat': a[0], 'lng': a[1]},
            'poi': poi,
            'mode': mode,
            'distance_m': route.distance_m,
            'duration_s': route.duration_s,
            'typical_s': typical_s(route),
            'straight_m': straight_m(a, b),
            'provider': route.provider,
            'cached': cached,
            'path': [[lat, lng] for lat, lng in route.path],
            'note': (
                'Đường đi theo bản đồ OpenStreetMap (OSRM). Thời gian tính theo tốc độ trung bình trong phố '
                '(xe ~20 km/h, đi bộ ~4,5 km/h), chưa tính kẹt xe giờ cao điểm. Điểm đầu là vị trí dự án gần đúng.'
                if route.provider == 'osrm'
                else 'Đường đi theo Goong, thời gian ước tính. Điểm đầu là vị trí dự án gần đúng.'
            ),
        }
