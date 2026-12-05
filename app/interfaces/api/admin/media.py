import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.interfaces.api.admin.jobs import require_admin

_MAX_BYTES = 8 * 1024 * 1024
_MAX_PER_REQUEST = 10


def _sniff(head: bytes) -> tuple[str, str] | None:
    if head.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg', 'jpg'
    if head.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png', 'png'
    if head[:4] == b'RIFF' and head[8:12] == b'WEBP':
        return 'image/webp', 'webp'
    return None


def _root() -> Path:
    return Path(get_settings().media_dir).resolve()


admin = APIRouter(prefix='/api/v1/admin', tags=['media'], dependencies=[Depends(require_admin)])
public = APIRouter(prefix='/api/v1/media', tags=['media'])


@admin.post('/projects/{project_id}/photos', status_code=201)
async def upload_project_photos(
    project_id: int,
    files: Annotated[list[UploadFile], File(description='JPG, PNG hoặc WebP, tối đa 8 MB mỗi ảnh')],
    unit_id: Annotated[int | None, Form()] = None,
):
    if not files or len(files) > _MAX_PER_REQUEST:
        raise HTTPException(status_code=422, detail=f'Gửi 1–{_MAX_PER_REQUEST} ảnh mỗi lần.')
    with SqlUnitOfWork() as uow:
        if not uow.media.project_exists(project_id):
            raise HTTPException(status_code=404, detail='Không có dự án này.')
    folder = _root() / 'photos' / 'project' / str(project_id)
    folder.mkdir(parents=True, exist_ok=True)
    saved: list[tuple[Path, str, str, int]] = []
    try:
        for f in files:
            data = await f.read(_MAX_BYTES + 1)
            if len(data) > _MAX_BYTES:
                raise HTTPException(status_code=413, detail=f'{f.filename}: ảnh lớn hơn 8 MB.')
            kind = _sniff(data[:16])
            if kind is None:
                raise HTTPException(status_code=415, detail=f'{f.filename}: chỉ nhận JPG, PNG, WebP.')
            path = folder / f'{uuid.uuid4().hex}.{kind[1]}'
            path.write_bytes(data)
            saved.append((path, (f.filename or path.name)[:200], kind[0], len(data)))
        with SqlUnitOfWork() as uow:
            ids = [uow.media.add_photo(project_id, unit_id, name, mime, size, str(p)) for p, name, mime, size in saved]
            uow.commit()
    except BaseException:
        for p, *_ in saved:
            p.unlink(missing_ok=True)
        raise
    return {'project_id': project_id, 'photos': [{'id': i, 'url': f'/api/v1/media/{i}'} for i in ids]}


@admin.delete('/photos/{media_id}', status_code=204)
def delete_photo(media_id: int):
    with SqlUnitOfWork() as uow:
        path = uow.media.delete_photo(media_id)
        if path is None:
            raise HTTPException(status_code=404, detail='Không có ảnh này.')
        uow.commit()
    p = Path(path).resolve()
    if p.is_relative_to(_root()):
        p.unlink(missing_ok=True)


@public.get('/{media_id}')
def get_photo(media_id: int):
    with SqlUnitOfWork() as uow:
        m = uow.media.get_photo(media_id)
    if m is None or not m['path']:
        raise HTTPException(status_code=404, detail='Không có ảnh.')
    p = Path(m['path']).resolve()
    if not p.is_relative_to(_root()) or not p.is_file():
        raise HTTPException(status_code=404, detail='Không có ảnh.')
    return FileResponse(
        p,
        media_type=m['mime'],
        headers={'Cache-Control': 'public, max-age=86400', 'X-Content-Type-Options': 'nosniff'},
    )
