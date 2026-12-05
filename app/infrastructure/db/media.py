from sqlalchemy import select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import MediaFileRow, ProjectRow

PHOTO = 'photo'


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
        if r is None or r.kind != PHOTO or not r.is_public or r.status != 'ready':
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
