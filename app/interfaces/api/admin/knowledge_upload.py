"""Authenticated admin upload endpoint for knowledge source documents."""

import hmac

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.infrastructure.config import get_settings
from app.infrastructure.db.models import FaqRow, KnowledgeDocumentRow, KnowledgeIngestJobRow
from app.infrastructure.db.session import new_session
from app.infrastructure.knowledge.upload_repository import enqueue_document_upload
from app.domain.enums import VerifyStatus

router = APIRouter(prefix='/api/v1/admin/knowledge', tags=['admin-knowledge'])
_UPLOAD_CHUNK_BYTES = 1024 * 1024
_MULTIPART_OVERHEAD_BYTES = 1024 * 1024


class UploadAccepted(BaseModel):
    document_id: int
    job_id: int | None
    status: str
    duplicate: bool
    message: str


class DocumentStatus(BaseModel):
    document_id: int
    source_filename: str
    source_sha256: str
    status: str
    job_id: int | None
    job_status: str | None
    attempts: int | None
    expected_faq_count: int | None
    extracted_faq_count: int
    indexed_faq_count: int
    processing_error: str | None
    review_notes: list[str] | None


class ApproveDocumentRequest(BaseModel):
    reviewed_by: str = Field(min_length=2, max_length=120)
    confirm_source_reviewed: bool = False
    confirm_review_notes_resolved: bool = False


def _require_admin_upload_key(provided: str | None = Header(default=None, alias='X-Admin-Upload-Key')) -> None:
    configured = get_settings().knowledge_ingest_api_key
    if not configured:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail='Admin upload is not configured.')
    if not provided or not hmac.compare_digest(provided, configured):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid admin upload key.')


@router.post('/documents', response_model=UploadAccepted, status_code=status.HTTP_202_ACCEPTED)
async def upload_knowledge_document(
    request: Request,
    file: UploadFile = File(...),
    project_code: str = Form(..., min_length=1, max_length=48),
    project_name: str = Form(..., min_length=1, max_length=160),
    source_version: str = Form(default='unversioned', max_length=80),
    _: None = Depends(_require_admin_upload_key),
) -> UploadAccepted:
    settings = get_settings()
    content_length = request.headers.get('content-length')
    if content_length and content_length.isdigit():
        if int(content_length) > settings.knowledge_upload_max_bytes + _MULTIPART_OVERHEAD_BYTES:
            raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail='Upload exceeds the configured size limit.')

    try:
        data = bytearray()
        while chunk := await file.read(_UPLOAD_CHUNK_BYTES):
            data.extend(chunk)
            if len(data) > settings.knowledge_upload_max_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail='Upload exceeds the configured size limit.',
                )
        receipt = enqueue_document_upload(
            filename=file.filename or 'uploaded-document',
            content=bytes(data),
            project_code=project_code.strip().upper(),
            project_name=project_name.strip(),
            source_version=source_version.strip() or 'unversioned',
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    finally:
        await file.close()

    message = 'Already accepted; returned existing document/job.' if receipt.duplicate else 'Upload accepted for background processing.'
    return UploadAccepted(
        document_id=receipt.document_id,
        job_id=receipt.job_id,
        status=receipt.status,
        duplicate=receipt.duplicate,
        message=message,
    )


@router.get('/documents/{document_id}', response_model=DocumentStatus)
def get_document_status(document_id: int, _: None = Depends(_require_admin_upload_key)) -> DocumentStatus:
    session = new_session()
    try:
        document = session.get(KnowledgeDocumentRow, document_id)
        if document is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Document was not found.')
        job = session.scalar(
            select(KnowledgeIngestJobRow).where(KnowledgeIngestJobRow.document_id == document_id)
        )
        indexed = session.scalar(
            select(func.count()).select_from(FaqRow).where(
                FaqRow.document_id == document_id,
                FaqRow.embedding_status == 'indexed',
            )
        ) or 0
        return DocumentStatus(
            document_id=document.id,
            source_filename=document.source_filename,
            source_sha256=document.source_sha256,
            status=document.status,
            job_id=job.id if job else None,
            job_status=job.status if job else None,
            attempts=job.attempts if job else None,
            expected_faq_count=document.expected_faq_count,
            extracted_faq_count=document.extracted_faq_count,
            indexed_faq_count=indexed,
            processing_error=document.processing_error,
            review_notes=document.review_notes,
        )
    finally:
        session.close()


@router.post('/documents/{document_id}/retry', response_model=DocumentStatus)
def retry_document(document_id: int, _: None = Depends(_require_admin_upload_key)) -> DocumentStatus:
    session = new_session()
    try:
        document = session.get(KnowledgeDocumentRow, document_id)
        if document is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Document was not found.')
        if document.status in ('approved', 'rejected', 'superseded'):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='This document version cannot be retried.')
        job = session.scalar(
            select(KnowledgeIngestJobRow)
            .where(KnowledgeIngestJobRow.document_id == document_id)
            .with_for_update()
        )
        if job is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='No ingestion job exists for this document.')
        if job.status == 'running':
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='The ingestion job is already running.')
        job.status = 'queued'
        job.attempts = 0
        job.available_at = datetime.now(timezone.utc)
        job.lease_until = None
        job.last_error = None
        document.status = 'queued'
        document.processing_error = None
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    return get_document_status(document_id)


@router.post('/documents/{document_id}/approve', response_model=DocumentStatus)
def approve_knowledge_document(
    document_id: int,
    request: ApproveDocumentRequest,
    _: None = Depends(_require_admin_upload_key),
) -> DocumentStatus:
    """Publish FAQs only after an explicit human review and clean source checks."""
    if not request.confirm_source_reviewed:
        raise HTTPException(
            status_code=422,
            detail='Confirm that the source content was reviewed before approving it.',
        )

    session = new_session()
    try:
        document = session.get(KnowledgeDocumentRow, document_id)
        if document is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Document was not found.')
        if document.status != 'pending_review':
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f'Document cannot be approved from status {document.status}.',
            )
        if document.review_notes and not request.confirm_review_notes_resolved:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    'message': 'Review and explicitly resolve the source notes before approval.',
                    'review_notes': document.review_notes,
                },
            )
        if document.expected_faq_count != document.extracted_faq_count:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    'message': 'Expected and extracted FAQ counts differ.',
                    'expected': document.expected_faq_count,
                    'extracted': document.extracted_faq_count,
                },
            )

        rows = list(
            session.scalars(select(FaqRow).where(FaqRow.document_id == document.id))
        )
        if len(rows) != document.extracted_faq_count or any(
            not row.question.strip() or not row.answer.strip() for row in rows
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='FAQ rows are incomplete or do not match the extracted count.',
            )
        if any(row.embedding_status != 'indexed' for row in rows):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='FAQ vectors are not fully indexed; retry ingestion before approval.',
            )

        reviewed_at = datetime.now(timezone.utc)
        if document.review_notes:
            document.review_notes = [
                *document.review_notes,
                f'Review notes resolved by {request.reviewed_by.strip()} at {reviewed_at.isoformat()}.',
            ]
        document.status = 'approved'
        for row in rows:
            row.verify_status = VerifyStatus.VERIFIED.value
            row.verified_by = request.reviewed_by.strip()
            row.verified_at = reviewed_at
            row.is_public = True
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    return get_document_status(document_id, None)
