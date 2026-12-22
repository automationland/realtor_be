"""Project-scoped FAQ retrieval with publication checks in PostgreSQL."""

import logging
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache

from sqlalchemy import select

from app.domain.enums import VerifyStatus
from app.infrastructure.config import get_settings
from app.infrastructure.db.models import FaqRow, KnowledgeDocumentRow, ProjectRow
from app.infrastructure.db.session import new_session
from app.infrastructure.embeddings.sentence_transformer import SentenceTransformerEmbedder
from app.infrastructure.knowledge.faq_ingestion import _embedding_text
from app.infrastructure.vector.qdrant_faq import QdrantFaqIndex

logger = logging.getLogger(__name__)
_QUERY_STOPWORDS = {
    'anh', 'bao', 'cac', 'cho', 'co', 'cua', 'duoc', 'em', 'gi', 'hay', 'khi',
    'la', 'nao', 'nhu', 'o', 'the', 'theo', 'thi', 'toi', 'trong', 'tu', 'va',
    've', 'vay', 'nhung', 'gom', 'the nao', 'du an', 'du', 'an', 'la gi', 'o dau',
}
_PROJECT_STOPWORDS = {
    'vinhomes', 'green', 'paradise', 'hai', 'van', 'bay', 'sai', 'gon', 'park',
    'qtopia', 'phuoc', 'la', 'pura', 'lapura',
}
_LOCATION_TERMS = {'vi tri', 'o dau', 'toa lac', 'dia diem', 'nam o'}


@lru_cache(maxsize=1)
def _get_embedder() -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder()


@lru_cache(maxsize=1)
def _get_vector_index(dimension: int) -> QdrantFaqIndex:
    return QdrantFaqIndex(dimension)


@dataclass(frozen=True)
class HousingFaqMatch:
    code: str
    project_code: str
    project_name: str
    topic: str
    question: str
    answer: str
    source_filename: str
    source_version: str
    source_locator: dict | None
    score: float
    document_status: str
    verified: bool
    public: bool


def draft_preview_enabled() -> bool:
    settings = get_settings()
    return settings.faq_draft_preview and settings.env.strip().casefold() in {
        'dev', 'development', 'local', 'test'
    }


def _search_text(value: str) -> str:
    normalized = unicodedata.normalize('NFD', value.casefold().replace('đ', 'd'))
    plain = ''.join(char for char in normalized if unicodedata.category(char) != 'Mn')
    return re.sub(r'[^a-z0-9]+', ' ', plain).strip()


def _query_terms(value: str) -> set[str]:
    normalized = _search_text(value)
    tokens = {
        token
        for token in normalized.split()
        if len(token) > 1 and token not in _QUERY_STOPWORDS and token not in _PROJECT_STOPWORDS
    }
    tokens.difference_update({'vi', 'tri', 'dau', 'toa', 'lac', 'dia', 'diem', 'nam'})
    if any(f' {term} ' in f' {normalized} ' for term in _LOCATION_TERMS):
        tokens.add('intent:location')
    return tokens


class HousingFaqSearch:
    """Retrieve project FAQ evidence under strict or local-preview policy."""

    def search(self, query: str, project_code: str, limit: int = 3) -> list[HousingFaqMatch]:
        query = query.strip()
        project_code = project_code.strip().upper()
        if not query or len(query) > 1200:
            return []
        if not 1 <= limit <= 5:
            raise ValueError('FAQ result limit must be between 1 and 5.')

        session = new_session()
        try:
            project = session.scalar(select(ProjectRow).where(ProjectRow.code == project_code))
            if project is None:
                return []

            # Keep the joined document beside each FAQ for source version citation.
            preview = draft_preview_enabled()
            conditions = [FaqRow.project_id == project.id, FaqRow.domain == 'housing']
            if preview:
                conditions.append(KnowledgeDocumentRow.status.in_(('pending_review', 'approved')))
            else:
                conditions.extend(
                    [
                        FaqRow.is_public.is_(True),
                        FaqRow.verify_status == VerifyStatus.VERIFIED.value,
                        KnowledgeDocumentRow.status == 'approved',
                    ]
                )
            eligible = list(
                session.execute(
                    select(FaqRow, KnowledgeDocumentRow)
                    .join(KnowledgeDocumentRow, FaqRow.document_id == KnowledgeDocumentRow.id)
                    .where(*conditions)
                )
            )
            by_code = {row.code: (row, document) for row, document in eligible}
            if not eligible:
                return []

            # Vector payloads are only candidate pointers. Publication is always
            # checked against PostgreSQL, and a topic term must also occur in FAQ text.
            point_scores: dict[str, float] = {}
            try:
                embedder = _get_embedder()
                query_text = _embedding_text(project.name, '', query, '')
                index = _get_vector_index(embedder.dimension)
                for point in index.search(embedder.encode([query_text])[0], project_code, limit=32):
                    payload = point.payload or {}
                    code = payload.get('faq_code')
                    if code:
                        point_scores[str(code)] = float(point.score)
            except Exception:
                logger.exception('FAQ vector retrieval failed; trying approved FAQ text fallback.')

            query_terms = _query_terms(query)
            ranked: list[tuple[int, float, FaqRow, KnowledgeDocumentRow]] = []
            for code, score in point_scores.items():
                if code not in by_code:
                    continue
                row, document = by_code[code]
                # Match the user's intent against the FAQ heading and question.
                # Terms found only by coincidence in a long answer must not
                # surface an unrelated FAQ in chat or clarification choices.
                faq_terms = _query_terms(f'{row.topic} {row.question}')
                overlap = len(query_terms & faq_terms)
                if overlap:
                    ranked.append((overlap, score, row, document))
            if not ranked:
                query_normalized = _search_text(query)
                for row, document in eligible:
                    question = _search_text(row.question)
                    # Without vectors, answer only an exact source question (or
                    # the exact question embedded in a longer user message).
                    if query_normalized == question or (len(question) >= 32 and question in query_normalized):
                        ranked.append((len(query_terms), 1.0, row, document))

            ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
            output: list[HousingFaqMatch] = []
            for overlap, score, row, document in ranked[:limit]:
                output.append(
                    HousingFaqMatch(
                        code=row.code,
                        project_code=project.code,
                        project_name=project.name,
                        topic=row.topic,
                        question=row.question,
                        answer=row.answer,
                        source_filename=row.source_doc or '',
                        source_version=document.source_version,
                        source_locator=row.source_locator,
                        score=score,
                        document_status=document.status,
                        verified=row.verify_status == VerifyStatus.VERIFIED.value,
                        public=bool(row.is_public),
                    )
                )
            return output
        finally:
            session.close()
