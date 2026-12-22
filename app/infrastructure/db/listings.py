from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.entities import UnitFilter, WebHit
from app.domain.enums import ACTIVE_STATUSES, PriceFlag, UnitStatus, category_of
from app.infrastructure.db.media import UNIT_POSTER, SqlMediaRepository
from app.infrastructure.db.models import MediaFileRow, ProjectAliasRow, ProjectRow, SearchLogRow, UnitRow, WebSourceRow

_PRICED = (PriceFlag.OK.value, PriceFlag.EARLY_GT_LIST.value)
_AREA = func.coalesce(UnitRow.area_net, UnitRow.area_gross, UnitRow.land_area)
_SORT = {
    'price': UnitRow.list_price.asc().nulls_last(),
    '-price': UnitRow.list_price.desc().nulls_last(),
    'area': _AREA.asc().nulls_last(),
    '-area': _AREA.desc().nulls_last(),
    'price_per_m2': UnitRow.price_per_m2.asc().nulls_last(),
}


def _f(v) -> float | None:
    return float(v) if v is not None else None


def _unit_conditions(f: UnitFilter) -> list:
    c = [UnitRow.is_public.is_(True), UnitRow.status.in_(f.statuses or ACTIVE_STATUSES)]
    if f.project_ids:
        c.append(UnitRow.project_id.in_(f.project_ids))
    if f.unit_types:
        c.append(UnitRow.unit_type.in_(f.unit_types))
    if f.bedrooms is not None and not f.unit_types:
        c.append(UnitRow.bedrooms == f.bedrooms)
    if f.price_min is not None or f.price_max is not None:
        c.append(UnitRow.price_flag.in_(_PRICED))
    if f.price_min is not None:
        c.append(UnitRow.list_price >= f.price_min)
    if f.price_max is not None:
        c.append(UnitRow.list_price <= f.price_max)
    if f.area_min is not None:
        c.append(_AREA >= f.area_min)
    if f.area_max is not None:
        c.append(_AREA <= f.area_max)
    if f.directions:
        c.append(UnitRow.directions.overlap(f.directions))
    if f.with_poster:
        c.append(
            exists().where(
                MediaFileRow.unit_id == UnitRow.id,
                MediaFileRow.kind == UNIT_POSTER,
                MediaFileRow.is_public.is_(True),
                MediaFileRow.status == 'ready',
            )
        )
    return c


def _unit_dict(u: UnitRow, project_name: str) -> dict:
    return {
        'id': u.id,
        'code': u.code,
        'project': {'id': u.project_id, 'name': project_name},
        'unit_type': u.unit_type,
        'category': category_of(u.unit_type).value,
        'bedrooms': u.bedrooms,
        'zone': u.zone,
        'block': u.block,
        'floor': u.floor,
        'directions': u.directions or [],
        'area_net': _f(u.area_net),
        'area_gross': _f(u.area_gross),
        'land_area': _f(u.land_area),
        'list_price': u.list_price,
        'early_price': u.early_price,
        'price_per_m2': u.price_per_m2,
        'price_flag': u.price_flag,
        'status': u.status,
        'handover': u.handover,
        'policy': u.policy,
        'doc_link': u.doc_link,
        'source': u.source,
        'updated_at': u.updated_at,
    }


class SqlListingRepository:
    def __init__(self, s: Session):
        self.s = s

    def project_names(self) -> list[tuple[int, str]]:
        names = self.s.execute(select(ProjectRow.id, ProjectRow.name).where(ProjectRow.is_public.is_(True))).all()
        aliases = self.s.execute(
            select(ProjectAliasRow.project_id, ProjectAliasRow.alias)
            .join(ProjectRow, ProjectRow.id == ProjectAliasRow.project_id)
            .where(ProjectRow.is_public.is_(True))
        ).all()
        return [(int(i), str(n)) for i, n in [*names, *aliases]]

    def find_units(self, f: UnitFilter) -> tuple[list[dict], int]:
        cond = _unit_conditions(f)
        total = self.s.scalar(select(func.count()).select_from(UnitRow).where(*cond)) or 0
        rows = self.s.execute(
            select(UnitRow, ProjectRow.name)
            .join(ProjectRow, ProjectRow.id == UnitRow.project_id)
            .where(*cond, ProjectRow.is_public.is_(True))
            .order_by(_SORT.get(f.sort, _SORT['price']), UnitRow.id)
            .limit(f.limit)
            .offset(f.offset)
        ).all()
        return self._with_posters([_unit_dict(u, n) for u, n in rows]), total

    def _with_posters(self, units: list[dict]) -> list[dict]:
        posters = SqlMediaRepository(self.s).unit_posters([u['id'] for u in units])
        for u in units:
            u['poster_url'] = posters.get(u['id'])
        return units

    def count_projects(self, f: UnitFilter) -> int:
        q = select(func.count(func.distinct(UnitRow.project_id))).where(*_unit_conditions(f))
        return self.s.scalar(q) or 0

    def get_unit(self, unit_id: int) -> dict | None:
        row = self.s.execute(
            select(UnitRow, ProjectRow.name)
            .join(ProjectRow, ProjectRow.id == UnitRow.project_id)
            .where(UnitRow.id == unit_id, UnitRow.is_public.is_(True), ProjectRow.is_public.is_(True))
        ).first()
        return self._with_posters([_unit_dict(*row)])[0] if row else None

    def _projects(self, ids: list[int]) -> dict[int, dict]:
        if not ids:
            return {}
        rows = self.s.execute(
            select(
                ProjectRow,
                func.ST_Y(ProjectRow.location).label('lat'),
                func.ST_X(ProjectRow.location).label('lng'),
            ).where(ProjectRow.id.in_(ids), ProjectRow.is_public.is_(True))
        ).all()
        photos = SqlMediaRepository(self.s).project_photos(ids)
        out = {}
        for p, lat, lng in rows:
            out[p.id] = {
                'images': [x['url'] for x in photos.get(p.id, [])],
                'id': p.id,
                'code': p.code,
                'name': p.name,
                'developer': p.developer,
                'address': p.address,
                'province': p.province,
                'location': {'lat': lat, 'lng': lng} if lat is not None else None,
                'website': p.website,
                'map_url': p.map_url,
                'updated_at': p.updated_at,
            }
        return out

    def project_stats(self, f: UnitFilter | None, project_ids: list[int] | None, limit: int) -> list[dict]:
        cond = _unit_conditions(f) if f else [UnitRow.is_public.is_(True)]
        if project_ids:
            cond.append(UnitRow.project_id.in_(project_ids))
        priced = UnitRow.price_flag.in_(_PRICED)
        rows = self.s.execute(
            select(
                UnitRow.project_id,
                func.count().label('units'),
                func.count().filter(UnitRow.status == UnitStatus.AVAILABLE.value).label('available'),
                func.min(UnitRow.list_price).filter(priced),
                func.max(UnitRow.list_price).filter(priced),
                func.percentile_cont(0.5).within_group(UnitRow.list_price).filter(priced),
                func.min(_AREA),
                func.max(_AREA),
            )
            .where(*cond)
            .group_by(UnitRow.project_id)
            .order_by(func.count().desc(), UnitRow.project_id)
            .limit(limit)
        ).all()
        ids = [r[0] for r in rows]
        by_type: dict[int, dict[str, int]] = {i: {} for i in ids}
        if ids:
            for pid, t, n in self.s.execute(
                select(UnitRow.project_id, UnitRow.unit_type, func.count())
                .where(*cond, UnitRow.project_id.in_(ids))
                .group_by(UnitRow.project_id, UnitRow.unit_type)
                .order_by(func.count().desc())
            ).all():
                by_type[pid][t] = n
        projects = self._projects(ids)
        out = []
        for pid, units, available, pmin, pmax, pmed, amin, amax in rows:
            if pid not in projects:
                continue
            out.append(
                {
                    **projects[pid],
                    'stats': {
                        'units': units,
                        'available': available,
                        'price_min': pmin,
                        'price_max': pmax,
                        'price_median': int(pmed) if pmed is not None else None,
                        'area_min': _f(amin),
                        'area_max': _f(amax),
                        'by_type': by_type[pid],
                    },
                }
            )
        return out

    def list_projects(self, project_ids: list[int] | None, limit: int, offset: int) -> tuple[list[dict], int]:
        cond = [ProjectRow.is_public.is_(True)]
        if project_ids is not None:
            cond.append(ProjectRow.id.in_(project_ids))
        total = self.s.scalar(select(func.count()).select_from(ProjectRow).where(*cond)) or 0
        ids = list(
            self.s.scalars(select(ProjectRow.id).where(*cond).order_by(ProjectRow.name).limit(limit).offset(offset))
        )
        stats = {p['id']: p for p in self.project_stats(None, ids, len(ids) or 1)} if ids else {}
        base = self._projects(ids)
        empty = {
            'units': 0,
            'available': 0,
            'price_min': None,
            'price_max': None,
            'price_median': None,
            'area_min': None,
            'area_max': None,
            'by_type': {},
        }
        return [stats.get(i) or {**base[i], 'stats': empty} for i in ids if i in base], total

    def projects_in_bbox(self, bbox: tuple[float, float, float, float]) -> list[int]:
        q = select(ProjectRow.id).where(
            ProjectRow.is_public.is_(True),
            ProjectRow.location.is_not(None),
            func.ST_Intersects(ProjectRow.location, func.ST_MakeEnvelope(*bbox, 4326)),
        )
        return [int(i) for i in self.s.scalars(q)]

    def projects_without_location(self) -> list[tuple[int, str]]:
        rows = self.s.execute(
            select(ProjectRow.id, ProjectRow.name).where(ProjectRow.location.is_(None)).order_by(ProjectRow.id)
        ).all()
        return [(int(i), str(n)) for i, n in rows]

    def set_project_address(
        self, project_id: int, *, address: str | None, ward: str | None, province: str | None
    ) -> None:
        """Fill only empty address fields: an address someone typed in stays."""
        self.s.execute(
            update(ProjectRow)
            .where(ProjectRow.id == project_id)
            .values(
                address=func.coalesce(ProjectRow.address, address),
                ward=func.coalesce(ProjectRow.ward, ward),
                province=func.coalesce(ProjectRow.province, province),
            )
        )

    def set_location(self, project_id: int, lat: float, lng: float, source: str) -> None:
        self.s.execute(
            update(ProjectRow)
            .where(ProjectRow.id == project_id)
            .values(
                location=func.ST_SetSRID(func.ST_MakePoint(lng, lat), 4326),
                location_source=source,
                location_checked=False,
            )
        )

    def map_features(self, bbox: tuple[float, float, float, float] | None) -> list[dict]:
        cond = [ProjectRow.is_public.is_(True), ProjectRow.location.is_not(None)]
        if bbox:
            cond.append(func.ST_Intersects(ProjectRow.location, func.ST_MakeEnvelope(*bbox, 4326)))
        ids = list(self.s.scalars(select(ProjectRow.id).where(and_(*cond))))
        return self.project_stats(None, ids, len(ids)) if ids else []


class SqlWebCacheRepository:
    def __init__(self, s: Session):
        self.s = s

    def get(self, query_norm: str, max_age_days: int) -> list[WebHit] | None:
        since = datetime.now(timezone.utc) - timedelta(days=max_age_days)
        rows = self.s.scalars(
            select(WebSourceRow)
            .where(
                WebSourceRow.query_norm == query_norm,
                WebSourceRow.fetched_at >= since,
                WebSourceRow.status != 'rejected',
            )
            .order_by(WebSourceRow.rank)
        ).all()
        if not rows:
            return None
        return [
            WebHit(
                title=r.title or '',
                url=r.url,
                snippet=r.snippet or '',
                domain=r.domain or '',
                project_id=r.project_id,
                fetched_at=r.fetched_at,
                verified=r.status == 'approved',
            )
            for r in rows
        ]

    def put(self, query_norm: str, provider: str, hits: list[WebHit]) -> None:
        for rank, h in enumerate(hits):
            stmt = insert(WebSourceRow).values(
                query_norm=query_norm,
                project_id=h.project_id,
                provider=provider,
                rank=rank,
                url=h.url,
                domain=h.domain,
                title=h.title,
                snippet=h.snippet,
            )
            self.s.execute(
                stmt.on_conflict_do_update(
                    index_elements=['query_norm', 'url'],
                    set_={'title': h.title, 'snippet': h.snippet, 'rank': rank, 'fetched_at': func.now()},
                )
            )


class SqlSearchLogRepository:
    def __init__(self, s: Session):
        self.s = s

    def add(self, entry: dict) -> None:
        self.s.add(SearchLogRow(**entry))
