"""Persist an uploaded source and enqueue exactly one durable ingestion job."""

import hashlib
import re
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.infrastructure.config import get_settings
from app.infrastructure.db.models import KnowledgeDocumentRow, KnowledgeIngestJobRow, ProjectRow
from app.infrastructure.db.session import new_session

_DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
_ALLOWED = {'.pdf', '.docx', '.doc'}


@dataclass(frozen=True)
class UploadReceipt:
    document_id: int
    job_id: int | None
    status: str
    duplicate: bool


def _safe_filename(filename: str) -> str:
    name = Path(filename.replace('\\', '/')).name
    name = re.sub(r'[^\w.()-]+', '_', name, flags=re.UNICODE).strip('._')
    return (name or 'uploaded-document')[:180]


def _check_file(filename: str, content: bytes) -> tuple[str, str]:
    extension = Path(filename).suffix.lower()
    if extension not in _ALLOWED:
        raise ValueError('Only .doc, .docx, and .pdf files are accepted.')
    if extension == '.pdf':
        if not content.startswith(b'%PDF-'):
            raise ValueError('The uploaded file does not have a valid PDF signature.')
        return extension, 'application/pdf'
    if extension == '.doc':
        if not content.startswith(bytes.fromhex('D0CF11E0A1B11AE1')):
            raise ValueError('The uploaded file does not have a valid legacy Word signature.')
        return extension, 'application/msword'

    if not content.startswith(b'PK\x03\x04'):
        raise ValueError('The uploaded file does not have a valid DOCX ZIP signature.')
    try:
        with zipfile.ZipFile(BytesIO(content)) as archive:
            infos = archive.infolist()
            if len(infos) > 2_000 or sum(item.file_size for item in infos) > 100 * 1024 * 1024:
                raise ValueError('DOCX archive expands beyond the 100 MiB processing limit.')
            if 'word/document.xml' not in archive.namelist():
                raise ValueError('DOCX archive is missing word/document.xml.')
    except zipfile.BadZipFile as exc:
        raise ValueError('The uploaded DOCX archive is invalid.') from exc
    return extension, _DOCX_MIME


def enqueue_document_upload(
    *,
    filename: str,
    content: bytes,
    project_code: str,
    project_name: str,
    source_version: str,
) -> UploadReceipt:
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{0,47}', project_code):
        raise ValueError('project_code must contain 1-48 uppercase letters, digits, or hyphens.')
    if not project_name.strip() or len(project_name) > 160:
        raise ValueError('project_name is required and must be at most 160 characters.')
    if len(source_version) > 80:
        raise ValueError('source_version must be at most 80 characters.')
    if not content:
        raise ValueError('The uploaded file is empty.')

    safe_name = _safe_filename(filename)
    extension, content_type = _check_file(safe_name, content)
    digest = hashlib.sha256(content).hexdigest()
    settings = get_settings()
    relative_path = Path('knowledge') / project_code / digest / safe_name
    absolute_path = Path(settings.media_dir) / relative_path

    session = new_session()
    try:
        session.execute(
            insert(ProjectRow)
            .values(code=project_code, name=project_name.strip(), is_public=False)
            .on_conflict_do_nothing(index_elements=['code'])
        )
        project = session.scalar(select(ProjectRow).where(ProjectRow.code == project_code).with_for_update())

        document = session.scalar(
            select(KnowledgeDocumentRow).where(
                KnowledgeDocumentRow.project_id == project.id,
                KnowledgeDocumentRow.source_sha256 == digest,
            )
        )
        if document and document.storage_path:
            existing_path = Path(settings.media_dir) / Path(document.storage_path)
            if not existing_path.is_file():
                existing_path.parent.mkdir(parents=True, exist_ok=True)
                temp_path = existing_path.with_name(f'.{digest}.uploading')
                temp_path.write_bytes(content)
                temp_path.replace(existing_path)
            job = session.scalar(
                select(KnowledgeIngestJobRow).where(KnowledgeIngestJobRow.document_id == document.id)
            )
            if job is None:
                job = KnowledgeIngestJobRow(document_id=document.id, status='queued', attempts=0)
                session.add(job)
            elif job.status == 'dead_letter':
                job.status = 'queued'
                job.attempts = 0
                job.available_at = datetime.now(timezone.utc)
                job.lease_until = None
                job.last_error = None
            if document.status not in ('approved', 'superseded', 'rejected') and job.status == 'queued':
                document.status = 'queued'
                document.processing_error = None
            session.commit()
            return UploadReceipt(
                document_id=document.id,
                job_id=job.id if job else None,
                status=job.status if job else document.status,
                duplicate=True,
            )

        absolute_path.parent.mkdir(parents=True, exist_ok=True)
        if not absolute_path.exists():
            temp_path = absolute_path.with_name(f'.{digest}.uploading')
            temp_path.write_bytes(content)
            temp_path.replace(absolute_path)

        if document is None:
            document = KnowledgeDocumentRow(
                project_id=project.id,
                source_filename=safe_name,
                source_sha256=digest,
                source_version=source_version or 'unversioned',
                status='queued',
                storage_path=relative_path.as_posix(),
                file_ext=extension,
                content_type=content_type,
                parser_version='faq-parser-v1',
                expected_faq_count=None,
                extracted_faq_count=0,
                review_notes=[],
            )
            session.add(document)
            session.flush()
        else:
            document.storage_path = relative_path.as_posix()
            document.file_ext = extension
            document.content_type = content_type
            document.parser_version = 'faq-parser-v1'
            if document.status not in ('approved', 'superseded', 'rejected'):
                document.status = 'queued'
            document.processing_error = None

        job = session.scalar(
            select(KnowledgeIngestJobRow).where(KnowledgeIngestJobRow.document_id == document.id)
        )
        if job is None:
            job = KnowledgeIngestJobRow(document_id=document.id, status='queued', attempts=0)
            session.add(job)
        elif job.status != 'completed':
            job.status = 'queued'
            job.available_at = datetime.now(timezone.utc)
            job.lease_until = None
            job.last_error = None
        session.commit()
        return UploadReceipt(document_id=document.id, job_id=job.id, status=job.status, duplicate=False)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
