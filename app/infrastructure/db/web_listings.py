import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.entities import WebListingDraft, WebListingFilter
from app.domain.housing.cadastral import Parcel
from app.infrastructure.db.models import JobRunRow, ProjectRow, WebListingParcelRow, WebListingRow

_UPDATABLE = (
    'domain',
    'title',
    'snippet',
    'kind',
    'price_vnd',
    'price_text',
    'area_m2',
    'bedrooms',
    'category',
    'unit_types',
    'directions',
    'provider',
    'query',
)


def _f(v) -> float | None:
    return float(v) if v is not None else None


class SqlWebListingRepository:
    def __init__(self, s: Session):
        self.s = s

    def upsert_many(self, drafts: list[WebListingDraft], ttl_days: int) -> int:
        now = datetime.now(timezone.utc)
        n = 0
        for d in drafts:
            values = {
                'url': d.url,
                'domain': d.domain,
                'title': d.title,
                'snippet': d.snippet,
                'image_urls': d.image_urls,
                'kind': d.kind,
                'project_id': d.project_id,
                'price_vnd': d.price_vnd,
                'price_text': d.price_text,
                'area_m2': d.area_m2,
                'bedrooms': d.bedrooms,
                'category': d.category,
                'unit_types': d.unit_types,
                'directions': d.directions,
                'address': d.address,
                'location': func.ST_SetSRID(func.ST_MakePoint(d.lng, d.lat), 4326) if d.lat is not None else None,
                'location_source': d.location_source,
                'provider': d.provider,
                'query': d.query,
                'status': 'unverified',
                'fetched_at': now,
                'expires_at': now + timedelta(days=ttl_days),
            }
            stmt = insert(WebListingRow).values(**values)
            ex = stmt.excluded
            keep = {c: getattr(ex, c) for c in _UPDATABLE}
            keep.update(
                fetched_at=ex.fetched_at,
                expires_at=ex.expires_at,
                status=func.coalesce(func.nullif(WebListingRow.status, 'stale'), 'unverified'),
                image_urls=case((func.cardinality(ex.image_urls) > 0, ex.image_urls), else_=WebListingRow.image_urls),
                project_id=func.coalesce(ex.project_id, WebListingRow.project_id),
                address=func.coalesce(ex.address, WebListingRow.address),
                location=func.coalesce(ex.location, WebListingRow.location),
                location_source=func.coalesce(ex.location_source, WebListingRow.location_source),
            )
            self.s.execute(stmt.on_conflict_do_update(index_elements=['url'], set_=keep))
            n += 1
        return n

    def mark_stale(self) -> int:
        res = self.s.execute(
            update(WebListingRow)
            .where(WebListingRow.status == 'unverified', WebListingRow.expires_at < func.now())
            .values(status='stale')
        )
        return res.rowcount or 0

    def find(self, f: WebListingFilter) -> tuple[list[dict], int]:
        c = [WebListingRow.kind == 'listing', WebListingRow.status != 'stale', WebListingRow.status != 'rejected']
        if f.project_ids:
            c.append(WebListingRow.project_id.in_(f.project_ids))
        if f.unit_types:
            c.append(WebListingRow.unit_types.overlap(f.unit_types))
        elif f.category:
            c.append(WebListingRow.category == f.category)
        if f.bedrooms is not None:
            c.append(or_(WebListingRow.bedrooms == f.bedrooms, WebListingRow.bedrooms.is_(None)))
        if f.price_min is not None:
            c.append(WebListingRow.price_vnd >= f.price_min)
        if f.price_max is not None:
            c.append(WebListingRow.price_vnd <= f.price_max)
        if f.area_min is not None:
            c.append(or_(WebListingRow.area_m2 >= f.area_min, WebListingRow.area_m2.is_(None)))
        if f.area_max is not None:
            c.append(or_(WebListingRow.area_m2 <= f.area_max, WebListingRow.area_m2.is_(None)))
        if f.bbox:
            c.append(func.ST_Intersects(WebListingRow.location, func.ST_MakeEnvelope(*f.bbox, 4326)))
        total = self.s.scalar(select(func.count()).select_from(WebListingRow).where(*c)) or 0
        rows = self.s.execute(
            select(
                WebListingRow,
                ProjectRow.name,
                func.ST_Y(WebListingRow.location),
                func.ST_X(WebListingRow.location),
            )
            .outerjoin(ProjectRow, ProjectRow.id == WebListingRow.project_id)
            .where(*c)
            .order_by(WebListingRow.bedrooms.is_(None), WebListingRow.price_vnd.asc().nulls_last())
            .limit(f.limit)
        ).all()
        items = [
            {
                'id': r.id,
                'title': r.title,
                'url': r.url,
                'domain': r.domain,
                'snippet': r.snippet or '',
                'image_urls': r.image_urls or [],
                'project': {'id': r.project_id, 'name': pname} if r.project_id else None,
                'price_vnd': r.price_vnd,
                'price_text': r.price_text,
                'area_m2': _f(r.area_m2),
                'bedrooms': r.bedrooms,
                'unit_types': r.unit_types or [],
                'directions': r.directions or [],
                'address': r.address,
                'location': {'lat': lat, 'lng': lng, 'source': r.location_source} if lat is not None else None,
                'status': r.status,
                'fetched_at': r.fetched_at,
            }
            for r, pname, lat, lng in rows
        ]
        return items, total

    def random_candidates_for_area(self, terms: list[str], limit: int) -> list[dict]:
        """Sample fresh, photo-backed listings whose saved text mentions the area."""
        terms = list(dict.fromkeys(term.strip() for term in terms if len(term.strip()) >= 3))
        if not terms or limit < 1:
            return []
        columns = (WebListingRow.query, WebListingRow.address, WebListingRow.title, WebListingRow.snippet)
        match = []
        for term in terms:
            escaped = term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
            match.extend(column.ilike(f'%{escaped}%', escape='\\') for column in columns)
        rows = self.s.execute(
            select(
                WebListingRow,
                func.ST_Y(WebListingRow.location),
                func.ST_X(WebListingRow.location),
            )
            .where(
                WebListingRow.kind == 'listing',
                WebListingRow.status.not_in(('stale', 'rejected')),
                WebListingRow.expires_at > func.now(),
                func.cardinality(WebListingRow.image_urls) > 0,
                or_(*match),
            )
            .order_by(func.random())
            .limit(min(limit, 250))
        ).all()
        return [
            {
                'id': row.id,
                'title': row.title,
                'url': row.url,
                'domain': row.domain,
                'snippet': row.snippet or '',
                'image_urls': row.image_urls or [],
                'price_vnd': row.price_vnd,
                'price_text': row.price_text,
                'area_m2': _f(row.area_m2),
                'bedrooms': row.bedrooms,
                'category': row.category,
                'address': row.address,
                'location': {'lat': float(lat), 'lng': float(lng), 'source': row.location_source}
                if lat is not None and lng is not None
                else None,
                'fetched_at': row.fetched_at,
            }
            for row, lat, lng in rows
        ]

    def id_by_url(self, url: str) -> int | None:
        return self.s.scalar(select(WebListingRow.id).where(WebListingRow.url == url))

    def project_location(self, project_id: int) -> tuple[float, float] | None:
        row = self.s.execute(
            select(func.ST_Y(ProjectRow.location), func.ST_X(ProjectRow.location)).where(
                ProjectRow.id == project_id, ProjectRow.location.is_not(None)
            )
        ).first()
        return (float(row[0]), float(row[1])) if row else None


class SqlJobRunRepository:
    def __init__(self, s: Session):
        self.s = s

    def start(self, name: str, trigger: str) -> int:
        row = JobRunRow(name=name, trigger=trigger, status='running')
        self.s.add(row)
        self.s.flush()
        return row.id

    def finish(self, run_id: int, status: str, stats: dict, error: str | None = None) -> None:
        self.s.execute(
            update(JobRunRow)
            .where(JobRunRow.id == run_id)
            .values(status=status, stats=stats, error=error, finished_at=func.now())
        )

    def _dict(self, r: JobRunRow) -> dict:
        return {
            'id': r.id,
            'name': r.name,
            'trigger': r.trigger,
            'status': r.status,
            'stats': r.stats,
            'error': r.error,
            'started_at': r.started_at,
            'finished_at': r.finished_at,
        }

    def last_started(self, name: str) -> dict | None:
        r = self.s.scalar(
            select(JobRunRow).where(JobRunRow.name == name).order_by(JobRunRow.started_at.desc()).limit(1)
        )
        return self._dict(r) if r else None

    def recent(self, name: str | None, limit: int) -> list[dict]:
        q = select(JobRunRow).order_by(JobRunRow.started_at.desc()).limit(limit)
        if name:
            q = q.where(JobRunRow.name == name)
        return [self._dict(r) for r in self.s.scalars(q)]


class SqlParcelRepository:
    def __init__(self, s: Session):
        self.s = s

    def upsert(self, web_listing_id: int, p: Parcel, source_image: str | None) -> int:
        wkt = 'POLYGON((' + ','.join(f'{lng:.8f} {lat:.8f}' for lat, lng in p.ring) + '))'
        values = {
            'web_listing_id': web_listing_id,
            'method': p.method,
            'sheet_no': p.sheet_no,
            'parcel_no': p.parcel_no,
            'area_m2': p.area_m2,
            'geom': func.ST_GeomFromText(wkt, 4326),
            'source_image': source_image,
            'note': p.note or None,
            'meta': p.meta,
        }
        stmt = insert(WebListingParcelRow).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=['web_listing_id'],
            set_={k: getattr(stmt.excluded, k) for k in values if k != 'web_listing_id'},
        )
        return self.s.execute(stmt.returning(WebListingParcelRow.id)).scalar_one()

    def features(self, bbox: tuple[float, float, float, float] | None, urls: list[str] | None = None) -> list[dict]:
        q = (
            select(
                WebListingParcelRow,
                WebListingRow.title,
                WebListingRow.url,
                WebListingRow.domain,
                WebListingRow.price_text,
                WebListingRow.address,
                func.ST_AsGeoJSON(WebListingParcelRow.geom, 7),
            )
            .join(WebListingRow, WebListingRow.id == WebListingParcelRow.web_listing_id)
            .where(WebListingRow.status != 'rejected')
            .order_by(WebListingParcelRow.id)
            .limit(500)
        )
        if bbox:
            q = q.where(func.ST_Intersects(WebListingParcelRow.geom, func.ST_MakeEnvelope(*bbox, 4326)))
        if urls is not None:
            q = q.where(WebListingRow.url.in_(urls))
        return [
            {
                'type': 'Feature',
                'geometry': json.loads(geo),
                'properties': {
                    'id': p.id,
                    'web_listing_id': p.web_listing_id,
                    'method': p.method,
                    'sheet_no': p.sheet_no,
                    'parcel_no': p.parcel_no,
                    'area_m2': _f(p.area_m2),
                    'note': p.note,
                    'source_image': p.source_image,
                    'title': title,
                    'url': url,
                    'domain': domain,
                    'price_text': price_text,
                    'address': address,
                },
            }
            for p, title, url, domain, price_text, address, geo in self.s.execute(q).all()
        ]
