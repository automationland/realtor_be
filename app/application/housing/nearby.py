import logging
import time
from collections.abc import Callable
from typing import Protocol

from app.domain.housing.poi import CATEGORIES, Poi
from app.domain.repositories import UnitOfWork

log = logging.getLogger(__name__)

NOTE = (
    'Khoảng cách đường chim bay, tính từ vị trí dự án (gần đúng, chưa xác minh). '
    'Dữ liệu tiện ích © OpenStreetMap (ODbL), có thể thiếu hoặc chưa cập nhật tên phường mới.'
)


class PoiSource(Protocol):
    def around(self, lat: float, lng: float, radius_m: int) -> list[Poi]: ...


class NearbyService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], radius_m: int = 3000, per_category: int = 3):
        self.uow_factory = uow_factory
        self.radius_m = radius_m
        self.per_category = per_category

    def for_project(self, project_id: int, radius_m: int | None = None, per_category: int | None = None) -> dict | None:
        radius = radius_m or self.radius_m
        with self.uow_factory() as uow:
            project = uow.poi.project_point(project_id)
            if project is None:
                return None
            items = []
            if project['location']:
                loc = project['location']
                items = uow.poi.nearby(loc['lat'], loc['lng'], radius, per_category or self.per_category)
        groups: dict[str, list[dict]] = {}
        for it in items:
            groups.setdefault(it['category'], []).append(it)
        categories = [
            {'category': c, 'label': label, 'items': groups[c]} for c, label in CATEGORIES.items() if c in groups
        ]
        return {
            'project': project,
            'radius_m': radius,
            'categories': categories,
            'note': NOTE if project['location'] else 'Dự án chưa có tọa độ nên chưa tính được khoảng cách.',
        }

    def scan(self, source: PoiSource, max_age_days: int, limit: int | None, pause: float) -> dict:
        with self.uow_factory() as uow:
            todo = uow.poi.projects_to_scan(max_age_days, limit)
        stats = {'projects': 0, 'pois': 0, 'errors': 0}
        for pid, name, lat, lng in todo:
            try:
                pois = source.around(lat, lng, self.radius_m)
                status = 'ok'
            except Exception as e:
                log.warning('nearby scan failed for %s: %s', name, e)
                pois, status = [], 'error'
                stats['errors'] += 1
            with self.uow_factory() as uow:
                uow.poi.upsert_many(pois)
                uow.poi.mark_scan(pid, self.radius_m, len(pois), status)
                uow.commit()
            stats['projects'] += 1
            stats['pois'] += len(pois)
            time.sleep(pause)
        return stats
