from dataclasses import asdict

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.domain.entities import ImportReport, ProjectDraft, UnitDraft
from app.domain.services.normalize import project_code
from app.infrastructure.db.listings import SqlListingRepository, SqlSearchLogRepository, SqlWebCacheRepository
from app.infrastructure.db.media import SqlMediaRepository
from app.infrastructure.db.models import (
    DriveRootRow,
    ImportBatchRow,
    MediaFileRow,
    PriceSheetRow,
    ProjectAliasRow,
    ProjectRow,
    UnitRow,
)
from app.infrastructure.db.poi import SqlPoiRepository, SqlRouteCacheRepository
from app.infrastructure.db.session import new_session
from app.infrastructure.db.web_listings import SqlJobRunRepository, SqlParcelRepository, SqlWebListingRepository

_BATCH = 2000


class SqlProjectRepository:
    def __init__(self, s: Session):
        self.s = s

    def resolve(self, draft: ProjectDraft) -> int:
        alias = self.s.get(ProjectAliasRow, draft.key)
        if alias and alias.project_id:
            return alias.project_id
        code = project_code(draft.name)
        row = self.s.scalar(select(ProjectRow).where(ProjectRow.code == code))
        if row is None:
            name = draft.name.title() if draft.name.isupper() else draft.name
            row = ProjectRow(code=code, name=name)
            self.s.add(row)
            self.s.flush()
        self.s.execute(
            insert(ProjectAliasRow)
            .values(alias_norm=draft.key, alias=draft.aliases[0], project_id=row.id, source=draft.source)
            .on_conflict_do_nothing()
        )
        return row.id


class SqlUnitRepository:
    def __init__(self, s: Session):
        self.s = s

    def upsert_many(self, units: list[tuple[int, UnitDraft]]) -> None:
        payload = []
        for project_id, u in units:
            d = asdict(u)
            d.pop('project_key')
            payload.append({**d, 'project_id': project_id})
        if not payload:
            return
        cols = [c for c in payload[0] if c not in ('project_id', 'code')]
        # Postgres allows at most 65,535 bind parameters per statement: one per column per row.
        batch = min(_BATCH, 60_000 // len(payload[0]))
        for i in range(0, len(payload), batch):
            stmt = insert(UnitRow).values(payload[i : i + batch])
            self.s.execute(
                stmt.on_conflict_do_update(
                    index_elements=['project_id', 'code'], set_={c: stmt.excluded[c] for c in cols}
                )
            )

    def hide_except(self, keep: list[tuple[int, str]]) -> int:
        """Hide public units that are not in ``keep`` (project id, code); returns how many were hidden."""
        if not keep:
            return 0
        result = self.s.execute(
            text(
                # Exact codes as written by this import: an older row differing only in case is a stale twin.
                'UPDATE unit SET is_public = false WHERE is_public AND (project_id, code) NOT IN '
                '(SELECT * FROM unnest(CAST(:pids AS bigint[]), CAST(:codes AS text[])))'
            ),
            {'pids': [p for p, _ in keep], 'codes': [c for _, c in keep]},
        )
        return result.rowcount


class SqlImportBatchRepository:
    def __init__(self, s: Session):
        self.s = s

    def add(self, report: ImportReport, started_by: str) -> None:
        data = asdict(report)
        data['errors'] = data['errors'][:500]
        self.s.add(
            ImportBatchRow(
                kind=report.kind,
                file_name=report.file_name,
                started_by=started_by,
                rows_ok=report.units,
                rows_error=len(report.errors),
                report=data,
            )
        )


class SqlStatsRepository:
    def __init__(self, s: Session):
        self.s = s

    def _group(self, col) -> dict:
        return {str(k): v for k, v in self.s.execute(select(col, func.count()).group_by(col)).all()}

    def summary(self) -> dict:
        return {
            'projects': self.s.scalar(select(func.count()).select_from(ProjectRow)),
            'units': self.s.scalar(select(func.count()).select_from(UnitRow)),
            'unit_price_flag': self._group(UnitRow.price_flag),
            'unit_type': self._group(UnitRow.unit_type),
            'unit_source': self._group(UnitRow.source),
            'drive_root_status': self._group(DriveRootRow.status),
            'media_status': self._group(MediaFileRow.status),
            'price_sheet_check': self._group(PriceSheetRow.check_status),
        }


class SqlUnitOfWork:
    def __enter__(self) -> 'SqlUnitOfWork':
        self.session = new_session()
        self.projects = SqlProjectRepository(self.session)
        self.units = SqlUnitRepository(self.session)
        self.batches = SqlImportBatchRepository(self.session)
        self.stats = SqlStatsRepository(self.session)
        self.listings = SqlListingRepository(self.session)
        self.web_cache = SqlWebCacheRepository(self.session)
        self.search_logs = SqlSearchLogRepository(self.session)
        self.web_listings = SqlWebListingRepository(self.session)
        self.parcels = SqlParcelRepository(self.session)
        self.job_runs = SqlJobRunRepository(self.session)
        self.media = SqlMediaRepository(self.session)
        self.poi = SqlPoiRepository(self.session)
        self.routes = SqlRouteCacheRepository(self.session)
        return self

    def __exit__(self, *exc) -> None:
        if exc[0] is not None:
            self.session.rollback()
        self.session.close()

    def commit(self) -> None:
        self.session.commit()
