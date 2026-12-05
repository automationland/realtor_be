from datetime import datetime, timedelta, timezone

from geoalchemy2 import Geography
from sqlalchemy import Float, cast, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.housing.poi import Poi
from app.infrastructure.db.models import PoiRow, PoiScanRow, ProjectRow

_GEOG = Geography(srid=4326)


class SqlPoiRepository:
    def __init__(self, s: Session):
        self.s = s

    def upsert_many(self, pois: list[Poi]) -> int:
        for p in pois:
            stmt = insert(PoiRow).values(
                source_ref=p.source_ref,
                category=p.category,
                name=p.name,
                address=p.address,
                location=func.ST_SetSRID(func.ST_MakePoint(p.lng, p.lat), 4326),
                source='osm',
                fetched_at=func.now(),
            )
            ex = stmt.excluded
            self.s.execute(
                stmt.on_conflict_do_update(
                    index_elements=['source_ref'],
                    set_={
                        'category': ex.category,
                        'name': ex.name,
                        'address': ex.address,
                        'location': ex.location,
                        'fetched_at': ex.fetched_at,
                    },
                )
            )
        return len(pois)

    def mark_scan(self, project_id: int, radius_m: int, found: int, status: str) -> None:
        stmt = insert(PoiScanRow).values(
            project_id=project_id, radius_m=radius_m, found=found, status=status, scanned_at=func.now()
        )
        ex = stmt.excluded
        self.s.execute(
            stmt.on_conflict_do_update(
                index_elements=['project_id'],
                set_={'radius_m': ex.radius_m, 'found': ex.found, 'status': ex.status, 'scanned_at': ex.scanned_at},
            )
        )

    def projects_to_scan(self, max_age_days: int, limit: int | None) -> list[tuple[int, str, float, float]]:
        cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        q = (
            select(ProjectRow.id, ProjectRow.name, func.ST_Y(ProjectRow.location), func.ST_X(ProjectRow.location))
            .outerjoin(PoiScanRow, PoiScanRow.project_id == ProjectRow.id)
            .where(
                ProjectRow.location.is_not(None),
                ProjectRow.is_public.is_(True),
                or_(PoiScanRow.project_id.is_(None), PoiScanRow.scanned_at < cutoff, PoiScanRow.status != 'ok'),
            )
            .order_by(PoiScanRow.scanned_at.asc().nulls_first(), ProjectRow.id)
        )
        if limit:
            q = q.limit(limit)
        return [(i, n, float(lat), float(lng)) for i, n, lat, lng in self.s.execute(q).all()]

    def project_point(self, project_id: int) -> dict | None:
        row = self.s.execute(
            select(
                ProjectRow.id,
                ProjectRow.name,
                func.ST_Y(ProjectRow.location),
                func.ST_X(ProjectRow.location),
                ProjectRow.location_source,
                PoiScanRow.scanned_at,
                PoiScanRow.radius_m,
                PoiScanRow.status,
            )
            .outerjoin(PoiScanRow, PoiScanRow.project_id == ProjectRow.id)
            .where(ProjectRow.id == project_id, ProjectRow.is_public.is_(True))
        ).first()
        if row is None:
            return None
        pid, name, lat, lng, src, scanned_at, radius, status = row
        return {
            'id': pid,
            'name': name,
            'location': {'lat': float(lat), 'lng': float(lng), 'source': src} if lat is not None else None,
            'scan': {'scanned_at': scanned_at, 'radius_m': radius, 'status': status} if scanned_at else None,
        }

    def nearby(self, lat: float, lng: float, radius_m: int, per_category: int) -> list[dict]:
        here = cast(func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326), _GEOG)
        dist = func.ST_Distance(cast(PoiRow.location, _GEOG), here)
        ranked = (
            select(
                PoiRow.id,
                PoiRow.category,
                PoiRow.name,
                PoiRow.address,
                func.ST_Y(PoiRow.location).label('lat'),
                func.ST_X(PoiRow.location).label('lng'),
                cast(dist, Float).label('d'),
                func.row_number().over(partition_by=PoiRow.category, order_by=dist).label('rn'),
            )
            .where(func.ST_DWithin(cast(PoiRow.location, _GEOG), here, radius_m))
            .subquery()
        )
        rows = self.s.execute(
            select(ranked).where(ranked.c.rn <= per_category).order_by(ranked.c.category, ranked.c.d)
        ).all()
        return [
            {
                'id': r.id,
                'category': r.category,
                'name': r.name,
                'address': r.address,
                'lat': float(r.lat),
                'lng': float(r.lng),
                'distance_m': int(round(r.d)),
            }
            for r in rows
        ]
