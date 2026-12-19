import logging
import time
from collections.abc import Callable
from typing import Protocol

from app.domain.housing.poi import CATEGORIES, Poi
from app.domain.housing.routing import straight_m
from app.domain.repositories import UnitOfWork

log = logging.getLogger(__name__)

NOTE = (
    'Khoảng cách đường chim bay, tính từ vị trí dự án (gần đúng, chưa xác minh). '
    'Dữ liệu tiện ích © OpenStreetMap (ODbL), có thể thiếu hoặc chưa cập nhật tên phường mới.'
)


class PoiSource(Protocol):
    def around(self, lat: float, lng: float, radius_m: int) -> list[Poi]: ...


class NearbyUnavailable(RuntimeError):
    pass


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

    def for_point(
        self,
        lat: float,
        lng: float,
        source: PoiSource,
        fallback_source: PoiSource | None = None,
        radius_m: int | None = None,
        per_category: int | None = None,
    ) -> dict:
        radius = radius_m or self.radius_m
        source_name = 'OpenStreetMap Overpass'
        primary_succeeded = False
        try:
            pois = source.around(lat, lng, radius)
            primary_succeeded = True
        except Exception as exc:
            log.warning('Overpass nearby lookup failed: %s', exc)
            pois = []
        if fallback_source is not None and (not primary_succeeded or not pois):
            source_name = 'Nominatim'
            try:
                pois = fallback_source.around(lat, lng, radius)
            except Exception as exc:
                log.warning('Nominatim nearby lookup failed: %s', exc)
                if not primary_succeeded:
                    raise NearbyUnavailable('Nguồn OpenStreetMap tiện ích đang bận.') from exc
                source_name = 'OpenStreetMap Overpass'
        valid_refs = {poi.source_ref for poi in pois}
        image_by_ref = {poi.source_ref: poi.image_url for poi in pois if poi.image_url}
        try:
            with self.uow_factory() as uow:
                uow.poi.upsert_many(pois)
                uow.commit()
                items = uow.poi.nearby(lat, lng, radius, per_category or self.per_category)
            items = [item for item in items if item.get('source_ref') in valid_refs]
            for item in items:
                item['image_url'] = image_by_ref.get(item.get('source_ref'))
        except Exception as exc:
            # Public listing maps must still show live OpenStreetMap amenities
            # when the optional PostGIS cache is offline.
            log.warning('nearby cache unavailable; returning live POIs: %s', exc)
            grouped: dict[str, list[dict]] = {}
            for poi in pois:
                distance = straight_m((lat, lng), (poi.lat, poi.lng))
                if distance > radius:
                    continue
                grouped.setdefault(poi.category, []).append(
                    {
                        'id': int(''.join(char for char in poi.source_ref if char.isdigit()) or 0),
                        'source_ref': poi.source_ref,
                        'category': poi.category,
                        'name': poi.name,
                        'address': poi.address,
                        'lat': poi.lat,
                        'lng': poi.lng,
                        'distance_m': distance,
                        'image_url': poi.image_url,
                    }
                )
            limit = per_category or self.per_category
            items = [item for category_items in grouped.values() for item in sorted(category_items, key=lambda x: x['distance_m'])[:limit]]
        groups: dict[str, list[dict]] = {}
        for item in items:
            groups.setdefault(item['category'], []).append(item)
        return {
            'project': {
                'id': 0,
                'name': 'Vị trí căn trên tin đăng',
                'location': {'lat': lat, 'lng': lng, 'source': 'listing'},
                'scan': None,
            },
            'radius_m': radius,
            'categories': [
                {'category': category, 'label': label, 'items': groups[category]}
                for category, label in CATEGORIES.items()
                if category in groups
            ],
            'note': (
                NOTE + ' Kết quả Nominatim là danh sách tham khảo, có thể chưa bao quát hết tiện ích.'
                if source_name == 'Nominatim'
                else NOTE
            ),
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
