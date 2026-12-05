"""Idempotent DOCX FAQ ingestion into PostgreSQL and Qdrant."""

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.domain.knowledge.faq import ParsedFaqDocument
from app.infrastructure.config import get_settings
from app.infrastructure.db.models import FaqRow, KnowledgeDocumentRow, ProjectRow
from app.infrastructure.db.session import new_session
from app.infrastructure.embeddings.sentence_transformer import SentenceTransformerEmbedder
from app.infrastructure.knowledge.docx_faq_parser import parse_faq_docx
from app.infrastructure.vector.qdrant_faq import QdrantFaqIndex


SOURCES = {
    'FAQ_Vinhomes_Green_Paradise_84_Cau_Hoi_Tra_Loi.docx': (
        'VINHOMES-GREEN-PARADISE', 'Vinhomes Green Paradise'
    ),
    'FAQ_Vinhomes_Hai_Van_Bay_84_Cau_Hoi_Tra_Loi.docx': (
        'VINHOMES-HAI-VAN-BAY', 'Vinhomes Hải Vân Bay'
    ),
    'FAQ_Vinhomes_Sai_Gon_Park_84_Cau_Hoi_Tra_Loi.docx': (
        'VINHOMES-SAI-GON-PARK', 'Vinhomes Sài Gòn Park'
    ),
    'FAQ_QTopia_Phuoc_Hai_84_Cau_Hoi_Tra_Loi.docx': ('QTOPIA-PHUOC-HAI', 'QTopia Phước Hải'),
    'FAQ_La_Pura_84_Cau_Hoi_Tra_Loi.docx': ('LA-PURA', 'La Pura'),
}
SOURCE_REVIEW_NOTES = {
    'QTOPIA-PHUOC-HAI': ['Tài liệu nguồn tự ghi là bản nháp; cần đối chiếu trước khi duyệt nội dung.'],
}


def read_sources(source_dir: str | Path) -> list[ParsedFaqDocument]:
    root = Path(source_dir)
    parsed: list[ParsedFaqDocument] = []
    for filename, (code, name) in SOURCES.items():
        path = root / filename
        if not path.is_file():
            raise FileNotFoundError(f'Required FAQ DOCX was not found: {path}')
        document = parse_faq_docx(path, code, name)
        structural = [warning for warning in document.warnings if not warning.startswith('Filename declares ')]
        if structural:
            raise ValueError(f'{filename} has parser warnings that need review before import: {structural}')
        parsed.append(document)
    return parsed


def _embedding_text(project_name: str, topic: str, question: str, answer: str) -> str:
    return f'Project: {project_name}\nTopic: {topic}\nQuestion: {question}\nAnswer: {answer}'


def _review_notes(document: ParsedFaqDocument) -> list[str]:
    return [*document.warnings, *SOURCE_REVIEW_NOTES.get(document.project_code, [])]


def import_faq_documents(
    source_dir: str | Path,
    *,
    apply: bool = False,
    stage_only: bool = False,
    parsed_documents: list[ParsedFaqDocument] | None = None,
) -> dict:
    """Preview by default; stage canonical rows or persist rows and index vectors."""
    documents = parsed_documents if parsed_documents is not None else read_sources(source_dir)
    summary = {
        'documents': len(documents),
        'faq_count': sum(len(document.faqs) for document in documents),
        'document_reports': [
            {
                'project_code': document.project_code,
                'source_filename': document.source_filename,
                'source_sha256': document.source_sha256,
                'source_version': document.source_version,
                'expected_count': document.expected_count,
                'extracted_count': len(document.faqs),
                'warnings': list(document.warnings),
            }
            for document in documents
        ],
        'mode': 'stage-only' if stage_only else ('apply' if apply else 'dry-run'),
        'verify_status': 'Chưa xác minh',
        'is_public': False,
    }
    if not apply and not stage_only:
        return summary

    settings = get_settings()
    revision = settings.embedding_model_revision or 'unresolved'

    session = new_session()
    indexed_rows: list[dict] = []
    try:
        for document in documents:
            project = session.scalar(select(ProjectRow).where(ProjectRow.code == document.project_code))
            if project is None:
                project = ProjectRow(code=document.project_code, name=document.project_name, is_public=False)
                session.add(project)
                session.flush()

            db_document = session.scalar(
                select(KnowledgeDocumentRow).where(
                    KnowledgeDocumentRow.project_id == project.id,
                    KnowledgeDocumentRow.source_sha256 == document.source_sha256,
                )
            )
            if db_document is None:
                db_document = KnowledgeDocumentRow(
                    project_id=project.id,
                    source_filename=document.source_filename,
                    source_sha256=document.source_sha256,
                    source_version=document.source_version,
                    status='pending_review',
                    expected_faq_count=document.expected_count,
                    extracted_faq_count=len(document.faqs),
                    review_notes=_review_notes(document),
                )
                session.add(db_document)
                session.flush()
            elif db_document.extracted_faq_count != len(document.faqs):
                raise ValueError(f'Existing document record count differs for {document.source_filename}.')
            else:
                db_document.review_notes = _review_notes(document)

            for faq in document.faqs:
                row = session.scalar(select(FaqRow).where(FaqRow.code == faq.code))
                if row is None:
                    row = FaqRow(
                        code=faq.code,
                        project_id=project.id,
                        topic=faq.section,
                        question=faq.question,
                        answer=faq.answer,
                        source_doc=document.source_filename,
                        domain='housing',
                        document_id=db_document.id,
                        section_no=faq.section_no,
                        question_no=faq.question_no,
                        raw_question=faq.raw_question,
                        raw_answer=faq.raw_answer,
                        source_locator=faq.source_locator,
                        content_sha256=faq.content_sha256,
                        verify_status='Chưa xác minh',
                        is_public=False,
                    )
                    session.add(row)
                    session.flush()
                elif row.content_sha256 != faq.content_sha256:
                    raise ValueError(f'FAQ code {faq.code} exists with different normalized content.')

                row.qdrant_point_id = QdrantFaqIndex.point_id(row.code)
                row.embedding_model = settings.embedding_model
                row.embedding_revision = revision
                row.embedding_status = 'pending'
                row.embedding_error = None
                indexed_rows.append(
                    {
                        'row': row,
                        'point_id': row.qdrant_point_id,
                        'text': _embedding_text(document.project_name, row.topic, row.question, row.answer),
                        'payload': {
                            'faq_id': row.id,
                            'faq_code': row.code,
                            'project_id': project.id,
                            'project_code': document.project_code,
                            'domain': row.domain,
                            'topic': row.topic,
                            'document_id': db_document.id,
                            'source_filename': document.source_filename,
                            'source_sha256': document.source_sha256,
                            'source_version': document.source_version,
                            'source_locator': row.source_locator,
                            'content_sha256': row.content_sha256,
                            'verify_status': row.verify_status,
                            'is_public': row.is_public,
                            'embedding_model': settings.embedding_model,
                            'embedding_revision': revision,
                        },
                    }
                )

        session.commit()
        if stage_only:
            summary['staged_rows'] = len(indexed_rows)
            summary['embedding_status'] = 'pending'
            return summary

        embedder = SentenceTransformerEmbedder()
        dimension = embedder.dimension
        revision = embedder.revision
        vector_index = QdrantFaqIndex(dimension)
        vector_index.ensure_collection()

        for item in indexed_rows:
            row = item['row']
            row.embedding_revision = revision
            item['payload']['embedding_revision'] = revision

        texts = [item['text'] for item in indexed_rows]
        vectors: list[list[float]] = []
        batch_size = settings.embedding_batch_size
        for start in range(0, len(texts), batch_size):
            vectors.extend(embedder.encode(texts[start : start + batch_size]))

        batch_size = 64
        for start in range(0, len(indexed_rows), batch_size):
            batch = indexed_rows[start : start + batch_size]
            vector_index.upsert(
                [{'point_id': item['point_id'], 'payload': item['payload']} for item in batch],
                vectors[start : start + len(batch)],
            )

        now = datetime.now(timezone.utc)
        for item in indexed_rows:
            row = item['row']
            row.embedding_status = 'indexed'
            row.embedding_error = None
            row.embedded_at = now
        session.commit()
        summary.update(
            {
                'qdrant_collection': settings.qdrant_faq_collection,
                'embedding_model': settings.embedding_model,
                'embedding_revision': revision,
                'embedding_dimension': dimension,
                'indexed_points': len(indexed_rows),
            }
        )
        return summary
    except Exception as exc:
        session.rollback()
        raise RuntimeError(
            f'FAQ ingestion failed. PostgreSQL records committed before vectorization remain pending for retry: {exc}'
        ) from exc
    finally:
        session.close()
