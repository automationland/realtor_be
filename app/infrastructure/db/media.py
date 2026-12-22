from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.infrastructure.db.models import DriveRootRow, MediaFileRow, ProjectRow, UnitRow

PHOTO = 'photo'
# A unit's info poster (code, prices, layout) picked from its Drive folder by sync-unit-posters.
UNIT_POSTER = 'unit_poster'
UNIT_FOLDER = 'unit_folder'
_SERVED = (PHOTO, UNIT_POSTER)


class SqlMediaRepository:
    def __init__(self, s: Session):
        self.s = s

    def project_exists(self, project_id: int) -> bool:
        return self.s.get(ProjectRow, project_id) is not None

    def add_photo(self, project_id: int, unit_id: int | None, name: str, mime: str, size: int, path: str) -> int:
        row = MediaFileRow(
            project_id=project_id,
            unit_id=unit_id,
            name=name,
            mime=mime,
            size=size,
            storage_path=path,
            kind=PHOTO,
            status='ready',
            is_public=True,
        )
        self.s.add(row)
        self.s.flush()
        return row.id

    def get_photo(self, media_id: int) -> dict | None:
        r = self.s.get(MediaFileRow, media_id)
        if r is None or r.kind not in _SERVED or not r.is_public or r.status != 'ready':
            return None
        return {'id': r.id, 'mime': r.mime, 'path': r.storage_path, 'project_id': r.project_id}

    def delete_photo(self, media_id: int) -> str | None:
        r = self.s.get(MediaFileRow, media_id)
        if r is None or r.kind != PHOTO:
            return None
        path = r.storage_path
        self.s.delete(r)
        return path

    def project_photos(self, project_ids: list[int]) -> dict[int, list[dict]]:
        out: dict[int, list[dict]] = {}
        if not project_ids:
            return out
        rows = self.s.execute(
            select(MediaFileRow.id, MediaFileRow.project_id, MediaFileRow.name)
            .where(
                MediaFileRow.project_id.in_(project_ids),
                MediaFileRow.kind == PHOTO,
                MediaFileRow.is_public.is_(True),
                MediaFileRow.status == 'ready',
            )
            .order_by(MediaFileRow.id)
        ).all()
        for mid, pid, name in rows:
            out.setdefault(pid, []).append({'id': mid, 'url': f'/api/v1/media/{mid}', 'name': name})
        return out

    def unit_poster_targets(self, limit: int | None = None, *, retry_errors: bool = False) -> list[dict]:
        """Public units with Drive media whose folder has not been checked for a poster yet."""
        done = ['poster', 'none'] if retry_errors else ['poster', 'none', 'error']
        checked = (
            select(DriveRootRow.root_id)
            .where(DriveRootRow.link_type == UNIT_FOLDER, DriveRootRow.status.in_(done))
            .scalar_subquery()
        )
        root = func.coalesce(UnitRow.drive_folder_id, UnitRow.drive_file_id)
        q = (
            select(UnitRow.id, UnitRow.project_id, UnitRow.code, UnitRow.drive_folder_id, UnitRow.drive_file_id)
            .where(
                UnitRow.is_public.is_(True),
                root.is_not(None),
                (UnitRow.drive_file_id.is_not(None)) | UnitRow.drive_status.ilike('%SUCCESS%'),
                root.not_in(checked),
            )
            .order_by(UnitRow.id)
            .limit(limit)
        )
        return [
            {'unit_id': i, 'project_id': p, 'code': c, 'folder_id': f, 'main_file_id': m}
            for i, p, c, f, m in self.s.execute(q).all()
        ]

    def save_unit_poster(
        self, unit_id: int, root_id: str, status: str, files_seen: int, poster: dict | None, error: str | None
    ) -> int | None:
        """Record a checked folder and, when found, the unit's poster (replacing an older one)."""
        stmt = insert(DriveRootRow).values(
            root_id=root_id,
            link_type=UNIT_FOLDER,
            unit_id=unit_id,
            status=status,
            file_count=files_seen,
            synced_at=func.now(),
        )
        self.s.execute(
            stmt.on_conflict_do_update(
                index_elements=['root_id'],
                set_={c: stmt.excluded[c] for c in ('unit_id', 'status', 'file_count', 'synced_at')},
            )
        )
        if poster is None:
            return None
        self.s.execute(
            delete(MediaFileRow).where(
                MediaFileRow.unit_id == unit_id,
                MediaFileRow.kind == UNIT_POSTER,
                MediaFileRow.drive_file_id != poster['drive_file_id'],
            )
        )
        values = {
            **poster,
            'root_id': root_id,
            'unit_id': unit_id,
            'kind': UNIT_POSTER,
            'status': 'ready',
            'is_public': True,
            'error': error,
        }
        stmt = insert(MediaFileRow).values(values)
        return self.s.execute(
            stmt.on_conflict_do_update(
                index_elements=['drive_file_id'], set_={c: stmt.excluded[c] for c in values if c != 'drive_file_id'}
            ).returning(MediaFileRow.id)
        ).scalar_one()

    def unit_posters(self, unit_ids: list[int]) -> dict[int, str]:
        """unit id -> its poster's public URL."""
        if not unit_ids:
            return {}
        rows = self.s.execute(
            select(MediaFileRow.unit_id, MediaFileRow.id).where(
                MediaFileRow.unit_id.in_(unit_ids),
                MediaFileRow.kind == UNIT_POSTER,
                MediaFileRow.is_public.is_(True),
                MediaFileRow.status == 'ready',
            )
        ).all()
        return {u: f'/api/v1/media/{m}' for u, m in rows}
