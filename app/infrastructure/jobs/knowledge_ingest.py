"""Durable worker for one-document FAQ parsing and vector indexing."""

import hashlib
import shutil
import subprocess
import tempfile
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import and_, or_, select

from app.infrastructure.config import get_settings
from app.infrastructure.db.models import KnowledgeDocumentRow, KnowledgeIngestJobRow, ProjectRow
from app.infrastructure.db.session import new_session
from app.infrastructure.knowledge.docx_faq_parser import parse_faq_docx, parse_faq_pdf

_MAX_ATTEMPTS = 3
_LEASE = timedelta(hours=4)


def _claim_job() -> int | None:
    now = datetime.now(timezone.utc)
    session = new_session()
    try:
        eligible = or_(
            and_(KnowledgeIngestJobRow.status.in_(('queued', 'retry_wait')), KnowledgeIngestJobRow.available_at <= now),
            and_(KnowledgeIngestJobRow.status == 'running', KnowledgeIngestJobRow.lease_until < now),
        )
        job = session.scalar(
            select(KnowledgeIngestJobRow)
            .where(eligible)
            .order_by(KnowledgeIngestJobRow.available_at, KnowledgeIngestJobRow.id)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if job is None:
            return None
        job.status = 'running'
        job.attempts += 1
        job.lease_until = now + _LEASE
        document = session.get(KnowledgeDocumentRow, job.document_id)
        if document and document.status not in ('approved', 'rejected', 'superseded'):
            document.status = 'processing'
            document.processing_error = None
        job_id = job.id
        session.commit()
        return job_id
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def _parse_document(path: Path, document: KnowledgeDocumentRow, project: ProjectRow):
    extension = (document.file_ext or path.suffix).lower()
    original_hash = document.source_sha256
    original_name = document.source_filename
    source_version = document.source_version

    if extension == '.docx':
        parsed = parse_faq_docx(path, project.code, project.name)
    elif extension == '.pdf':
        try:
            parsed = parse_faq_pdf(path, project.code, project.name, source_version)
        except ValueError as exc:
            if 'OCR is required' not in str(exc) and 'No Q/A pairs found' not in str(exc):
                raise
            ocrmypdf = shutil.which('ocrmypdf')
            if not ocrmypdf:
                raise ValueError(
                    'Scanned PDF needs OCR, but ocrmypdf/Tesseract is not installed in the worker image.'
                ) from exc
            with tempfile.TemporaryDirectory(prefix='realtor-faq-ocr-') as temp_dir:
                ocr_path = Path(temp_dir) / 'ocr-output.pdf'
                subprocess.run(
                    [ocrmypdf, '--skip-text', '--language', 'vie+eng', str(path), str(ocr_path)],
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=900,
                )
                parsed = parse_faq_pdf(ocr_path, project.code, project.name, source_version)
                parsed = replace(
                    parsed,
                    warnings=(*parsed.warnings, 'OCR: text must be visually checked against the source PDF.'),
                )
    elif extension == '.doc':
        soffice = shutil.which('soffice')
        if not soffice:
            raise ValueError('Legacy .doc conversion needs LibreOffice (soffice) in the worker image.')
        with tempfile.TemporaryDirectory(prefix='realtor-faq-doc-') as temp_dir:
            converted_dir = Path(temp_dir)
            converted_input = converted_dir / original_name
            shutil.copyfile(path, converted_input)
            subprocess.run(
                [soffice, '--headless', '--convert-to', 'docx', '--outdir', str(converted_dir), str(converted_input)],
                check=True,
                capture_output=True,
                text=True,
                timeout=180,
            )
            converted = converted_dir / f'{converted_input.stem}.docx'
            if not converted.is_file():
                raise ValueError('LibreOffice did not produce a DOCX file for the uploaded .doc.')
            parsed = parse_faq_docx(converted, project.code, project.name)
    else:
        raise ValueError(f'Unsupported uploaded document format: {extension}')

    parsed_faqs = tuple(
        replace(
            faq,
            code=f'{project.code}-S{faq.section_no:02d}-Q{faq.question_no:02d}-{original_hash[:10]}',
        )
        for faq in parsed.faqs
    )
    parsed = replace(
        parsed,
        source_filename=original_name,
        source_sha256=original_hash,
        source_version=source_version if source_version != 'unversioned' else parsed.source_version,
        faqs=parsed_faqs,
    )
    return parsed


def _process_job(job_id: int) -> None:
    session = new_session()
    try:
        job = session.get(KnowledgeIngestJobRow, job_id)
        if job is None:
            return
        document = session.get(KnowledgeDocumentRow, job.document_id)
        if document is None or not document.storage_path:
            raise ValueError('Ingestion job has no stored source document.')
        project = session.get(ProjectRow, document.project_id)
        if project is None:
            raise ValueError('Uploaded document is missing its project record.')
        source_path = Path(get_settings().media_dir) / Path(document.storage_path)
        if not source_path.is_file():
            raise FileNotFoundError('The stored source file is missing; upload the document again.')

        parsed = _parse_document(source_path, document, project)
        structural = [
            warning
            for warning in parsed.warnings
            if not warning.startswith(('Filename declares ', 'OCR:'))
        ]
        if structural:
            raise ValueError(f'FAQ structure needs correction or manual review: {structural}')

        document.expected_faq_count = parsed.expected_count
        document.extracted_faq_count = len(parsed.faqs)
        document.review_notes = list(parsed.warnings)
        document.status = 'pending_review'
        session.commit()

        from app.infrastructure.knowledge.faq_ingestion import import_faq_documents

        import_faq_documents('', apply=True, parsed_documents=[parsed])

        session.refresh(job)
        session.refresh(document)
        job.status = 'completed'
        job.lease_until = None
        job.last_error = None
        document.status = 'pending_review'
        document.processing_error = None
        document.processed_at = datetime.now(timezone.utc)
        session.commit()
    except Exception as exc:
        session.rollback()
        job = session.get(KnowledgeIngestJobRow, job_id)
        if job is not None:
            document = session.get(KnowledgeDocumentRow, job.document_id)
            message = str(exc)[:2_000]
            permanent = any(
                text in message
                for text in (
                    'needs OCR, but ocrmypdf/Tesseract is not installed',
                    'Encrypted PDFs are not accepted',
                    'needs LibreOffice (soffice)',
                    'Unsupported uploaded document format',
                    'FAQ structure needs correction or manual review',
                    'No Q/A pairs found',
                )
            )
            if permanent or job.attempts >= _MAX_ATTEMPTS:
                job.status = 'dead_letter'
                if document and document.status not in ('approved', 'rejected', 'superseded'):
                    document.status = 'failed'
            else:
                job.status = 'retry_wait'
                job.available_at = datetime.now(timezone.utc) + timedelta(seconds=30 * (2 ** (job.attempts - 1)))
                if document and document.status not in ('approved', 'rejected', 'superseded'):
                    document.status = 'queued'
            job.lease_until = None
            job.last_error = message
            if document:
                document.processing_error = message
            session.commit()
    finally:
        session.close()


def run_knowledge_worker(*, once: bool = False, poll_seconds: float = 3.0) -> int:
    """Run one durable queue worker. Returns the number of jobs attempted."""
    processed = 0
    while True:
        job_id = _claim_job()
        if job_id is None:
            if once:
                return processed
            time.sleep(poll_seconds)
            continue
        _process_job(job_id)
        processed += 1
        if once:
            return processed
