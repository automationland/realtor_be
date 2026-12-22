"""Study and deterministic quiz endpoints for the CCMG certification flow."""

from datetime import datetime, timezone
from functools import lru_cache
import re
import unicodedata
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session

from app.infrastructure.db.models import (
    LearningAttemptRow,
    LearningLawChunkRow,
    LearningQuestionRow,
    LearningSessionRow,
)
from app.infrastructure.db.session import get_db

router = APIRouter(prefix='/api/v1/learning', tags=['learning'])


class LawSearchRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)
    limit: int = Field(default=3, ge=1, le=5)


class QuestionAnswerRequest(BaseModel):
    query: str = Field(min_length=3, max_length=1000)


class StartSessionRequest(BaseModel):
    mode: str = Field(default='practice', pattern='^(practice|exam)$')
    question_count: int = Field(default=10, ge=1, le=50)
    dataset_code: str | None = Field(default=None, min_length=2, max_length=12, pattern='^CD[0-9]{1,2}$')


class SubmitAnswerRequest(BaseModel):
    question_id: str = Field(min_length=1, max_length=120)
    selected_label: str = Field(min_length=1, max_length=8, pattern='^[A-Ha-h]$')


@lru_cache(maxsize=1)
def _learning_vector_adapters():
    from qdrant_client import QdrantClient

    from app.infrastructure.config import get_settings
    from app.infrastructure.embeddings.sentence_transformer import SentenceTransformerEmbedder

    settings = get_settings()
    return (
        SentenceTransformerEmbedder(),
        QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key or None, timeout=15),
        settings.qdrant_learning_laws_collection,
    )


def _public_question(row: LearningQuestionRow) -> dict:
    return {
        'question_id': row.id,
        'dataset_code': row.dataset_code,
        'question': row.question,
        'options': row.options,
        'topic': row.topic_raw,
    }


def _current_question(db: Session, session: LearningSessionRow) -> dict | None:
    if session.cursor >= len(session.question_ids):
        return None
    question_id = session.question_ids[session.cursor]
    question = db.get(LearningQuestionRow, question_id)
    if not question:
        raise HTTPException(status_code=503, detail='Question bank is incomplete; contact the administrator.')
    return _public_question(question)


@router.get('/catalog')
def catalog(db: Session = Depends(get_db)) -> dict:
    rows = db.execute(
        select(LearningQuestionRow.dataset_code, func.count())
        .where(LearningQuestionRow.is_active.is_(True))
        .group_by(LearningQuestionRow.dataset_code)
        .order_by(LearningQuestionRow.dataset_code)
    ).all()
    return {'datasets': [{'code': code, 'question_count': count} for code, count in rows], 'total_questions': sum(x[1] for x in rows)}


@router.post('/questions/answer')
def answer_question(payload: QuestionAnswerRequest, db: Session = Depends(get_db)) -> dict:
    """Return a canonical answer only when the active exam bank has a confident match."""
    from qdrant_client import models

    from app.infrastructure.config import get_settings
    from app.infrastructure.logging import get_logger

    logger = get_logger(__name__)
    query_terms = _exam_question_terms(payload.query)
    question_text_rows = db.execute(
        select(LearningQuestionRow.id, LearningQuestionRow.question)
        .where(LearningQuestionRow.is_active.is_(True), LearningQuestionRow.correct_label.is_not(None))
    ).all()
    lexical = []
    for question_id, question_text in question_text_rows:
        candidate_terms = _exam_question_terms(question_text or '')
        if not candidate_terms:
            continue
        overlap = len(query_terms & candidate_terms)
        score = (2 * overlap / (len(query_terms) + len(candidate_terms))) if query_terms else 0.0
        lexical.append((score, str(question_id)))
    lexical.sort(reverse=True)
    if lexical and lexical[0][0] >= 0.82 and (len(lexical) == 1 or lexical[0][0] - lexical[1][0] >= 0.08):
        question = db.get(LearningQuestionRow, lexical[0][1])
        if question:
            return _question_answer_response(question, lexical[0][0], 'lexical')

    try:
        embedder, client, _ = _learning_vector_adapters()
        settings = get_settings()
        vector = embedder.encode([payload.query])[0]
        response = client.query_points(
            collection_name=settings.qdrant_learning_questions_collection,
            query=vector,
            query_filter=models.Filter(
                must=[models.FieldCondition(key='is_active', match=models.MatchValue(value=True))]
            ),
            limit=5,
            with_payload=True,
            with_vectors=False,
        )
    except Exception as exc:
        logger.warning('Question-bank retrieval failed; abstaining: %s', type(exc).__name__)
        return {'matched': False, 'reason': 'retrieval_unavailable'}

    ranked = []
    for point in response.points:
        question_id = str((point.payload or {}).get('question_id') or '')
        if question_id:
            ranked.append((float(point.score or 0), question_id))
    ranked.sort(reverse=True)
    if not ranked or ranked[0][0] < 0.78:
        return {'matched': False, 'reason': 'no_confident_match'}
    if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.025:
        return {'matched': False, 'reason': 'ambiguous_match'}

    score, question_id = ranked[0]
    question = db.get(LearningQuestionRow, question_id)
    if not question or not question.is_active or not question.correct_label:
        return {'matched': False, 'reason': 'question_not_approved'}

    return _question_answer_response(question, score, 'vector')


def _question_answer_response(question: LearningQuestionRow, score: float, match_method: str) -> dict:
    return {
        'matched': True,
        'match_score': score,
        'match_method': match_method,
        'question_id': question.id,
        'dataset_code': question.dataset_code,
        'question': question.question,
        'correct_label': question.correct_label,
        'correct_answer': question.correct_answer,
        'explanation': question.explanation,
        'legal_reference': question.term,
        'source_reference': question.reference,
        'source_snapshot': question.source_snapshot,
    }


def _exam_question_terms(value: str) -> set[str]:
    stop_words = {
        'anh', 'bao', 'cac', 'cho', 'co', 'cua', 'duoc', 'em', 'gi', 'hay', 'khi', 'la', 'nao',
        'nguoi', 'nhu', 'o', 'the', 'theo', 'thi', 'toi', 'trong', 'tu', 'va', 've', 'vay',
    }
    return {
        token
        for token in re.findall(r'[\w]+', _fold_search_text(value), flags=re.UNICODE)
        if len(token) > 2 and not token.isdigit() and token not in stop_words
    }


@router.post('/law-search')
def search_law_sources(payload: LawSearchRequest, db: Session = Depends(get_db)) -> dict:
    """Retrieve legal source excerpts with citations; this endpoint does not generate legal advice."""
    from app.infrastructure.logging import get_logger

    logger = get_logger(__name__)
    exact_article_sources = _exact_law_article_sources(payload.query, db, payload.limit)
    if exact_article_sources is not None:
        return _law_search_response(payload.query, exact_article_sources)

    keyword_sources = _lexical_law_sources(payload.query, db, payload.limit)
    if keyword_sources and keyword_sources[0]['score'] >= 0.75:
        return _law_search_response(payload.query, keyword_sources)

    try:
        embedder, client, collection = _learning_vector_adapters()
        vector = embedder.encode([payload.query])[0]
        response = client.query_points(
            collection_name=collection,
            query=vector,
            limit=payload.limit,
            with_payload=True,
            with_vectors=False,
        )
    except Exception as exc:
        logger.warning('Vector law retrieval failed; using PostgreSQL keyword results: %s', type(exc).__name__)
        return _law_search_response(payload.query, keyword_sources)

    if response.points:
        sources = [
            {
                'score': point.score,
                'content': point.payload.get('content', ''),
                'law_id': point.payload.get('law_id'),
                'law_no': point.payload.get('law_no'),
                'law_title': point.payload.get('law_title'),
                'effective_date': point.payload.get('effective_date'),
                'expiry_date': point.payload.get('expiry_date'),
                'exact_citation': point.payload.get('exact_citation'),
                'source_snapshot': point.payload.get('source_snapshot'),
            }
            for point in response.points
        ]
        return _law_search_response(payload.query, sources)
    return _law_search_response(payload.query, keyword_sources)


def _law_search_response(query: str, sources: list[dict]) -> dict:
    return {
        'query': query,
        'sources': sources,
        'disclaimer': 'Trích đoạn theo snapshot nguồn; cần đối chiếu hiệu lực pháp luật hiện hành trước khi áp dụng.',
    }


def _law_source_from_row(row: LearningLawChunkRow, score: float) -> dict:
    return {
        'score': score,
        'content': row.content or '',
        'law_id': row.law_id,
        'law_no': row.law_no,
        'law_title': row.law_title,
        'effective_date': row.effective_date,
        'expiry_date': row.expiry_date,
        'exact_citation': row.exact_citation,
        'source_snapshot': row.source_snapshot,
    }


def _exact_law_article_scope(query: str, db: Session) -> tuple[int, str | None] | None:
    match = re.search(r'\bdieu\s*(\d+)\b', _fold_search_text(query))
    if not match:
        return None
    article_no = int(match.group(1))
    folded_query = _fold_search_text(query)
    candidates = db.execute(
        select(LearningLawChunkRow.law_id, LearningLawChunkRow.law_title, LearningLawChunkRow.law_no)
        .distinct()
    ).all()
    named_laws = []
    for law_id, law_title, law_no in candidates:
        for label in (law_title, law_no):
            folded_label = _fold_search_text(label or '')
            if folded_label and folded_label in folded_query:
                named_laws.append((len(folded_label), law_id))
    law_id = max(named_laws)[1] if named_laws else None
    return article_no, law_id


def _exact_law_article_sources(query: str, db: Session, limit: int) -> list[dict] | None:
    scope = _exact_law_article_scope(query, db)
    if scope is None:
        return None
    article_no, law_id = scope
    explicit_law_number = re.search(r'\b\d{1,3}/\d{4}/[a-z0-9-]+\b', _fold_search_text(query))
    if law_id is None and explicit_law_number:
        # If the user cites a specific act that is not in the source catalog,
        # do not return a different act merely because it has the same article number.
        return []
    statement = select(LearningLawChunkRow).where(LearningLawChunkRow.article_no == article_no)
    if law_id:
        statement = statement.where(LearningLawChunkRow.law_id == law_id)
    rows = list(db.scalars(statement))
    grouped: dict[str, list[LearningLawChunkRow]] = {}
    for row in rows:
        grouped.setdefault(row.law_id or row.law_no or row.id, []).append(row)

    sources = []
    for article_rows in grouped.values():
        article_rows.sort(key=_law_clause_order)
        first = article_rows[0]
        source = _law_source_from_row(first, 1.0)
        source['exact_citation'] = f'Điều {article_no}'
        source['content'] = '\n'.join(row.content for row in article_rows if row.content)
        sources.append(source)
    return sources[:limit]


def _law_clause_order(row: LearningLawChunkRow) -> tuple[int, str]:
    match = re.search(r'\bkhoan\s*(\d+)\b', _fold_search_text(row.exact_citation or ''))
    return (int(match.group(1)) if match else 0, row.id)


def _lexical_law_sources(query: str, db: Session, limit: int) -> list[dict]:
    stop_words = {
        'anh', 'bao', 'cac', 'cho', 'co', 'cua', 'duoc', 'giai', 'gi', 'hay', 'khoan', 'la', 'luat',
        'nao', 'noi', 'quy', 'tai', 'the', 'theo', 'thich', 'toi', 'trong', 'va', 've', 'y', 'dieu', 'dinh',
    }
    terms = []
    ordered_terms = []
    for term in re.findall(r'[\w]+', query, flags=re.UNICODE):
        folded = _fold_search_text(term)
        if len(folded) <= 2 or folded.isdigit() or folded in stop_words:
            continue
        if not ordered_terms or ordered_terms[-1] != folded:
            ordered_terms.append(folded)
        if all(existing[1] != folded for existing in terms):
            terms.append((term, folded))
    if not terms:
        return []

    searchable = (LearningLawChunkRow.content, LearningLawChunkRow.law_title, LearningLawChunkRow.exact_citation)
    conditions = []
    term_conditions = []
    for raw_term, _ in terms:
        escaped = raw_term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        matches = [column.ilike(f'%{escaped}%', escape='\\') for column in searchable]
        conditions.extend(matches)
        term_conditions.append(case((or_(*matches), 1), else_=0))
    lexical_rank = sum(term_conditions)
    rows = list(
        db.scalars(
            select(LearningLawChunkRow)
            .where(or_(*conditions))
            .order_by(lexical_rank.desc(), LearningLawChunkRow.id)
            .limit(1000)
        )
    )

    folded_terms = [folded for _, folded in terms]
    ranked = []
    for row in rows:
        title_text = _fold_search_text(f'{row.law_title or ""} {row.exact_citation or ""}')
        content_text = _fold_search_text(row.content or '')
        matched = [term for term in folded_terms if term in title_text or term in content_text]
        if not matched:
            continue
        coverage = len(matched) / len(folded_terms)
        ordered_coverage = _ordered_token_coverage(ordered_terms, content_text)
        if coverage < 0.34 or ordered_coverage < 0.5:
            continue
        score = coverage * 0.4 + ordered_coverage * 0.6
        ranked.append((score, ordered_coverage, row))

    ranked.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [_law_source_from_row(row, score) for score, _, row in ranked[:limit]]


def _ordered_token_coverage(query_terms: list[str], document_text: str, max_gap: int = 6) -> float:
    if not query_terms:
        return 0.0
    document_terms = document_text.split()
    best = 0
    for start, token in enumerate(document_terms):
        if token != query_terms[0]:
            continue
        matched = 1
        previous = start
        for query_term in query_terms[1:]:
            end = min(len(document_terms), previous + max_gap + 1)
            match_index = next(
                (index for index in range(previous + 1, end) if document_terms[index] == query_term),
                None,
            )
            if match_index is None:
                break
            matched += 1
            previous = match_index
        best = max(best, matched)
        if best == len(query_terms):
            return 1.0
    return best / len(query_terms)


def _fold_search_text(value: str) -> str:
    decomposed = unicodedata.normalize('NFD', value.casefold())
    plain = ''.join(char for char in decomposed if unicodedata.category(char) != 'Mn')
    return ' '.join(plain.replace('đ', 'd').split())


@router.post('/sessions', status_code=status.HTTP_201_CREATED)
def start_session(payload: StartSessionRequest, db: Session = Depends(get_db)) -> dict:
    statement = select(LearningQuestionRow.id).where(LearningQuestionRow.is_active.is_(True))
    if payload.dataset_code:
        statement = statement.where(LearningQuestionRow.dataset_code == payload.dataset_code)
    ids = list(db.scalars(statement.order_by(func.random()).limit(payload.question_count)))
    if not ids:
        raise HTTPException(status_code=503, detail='The CCMG question bank is not loaded yet.')
    session = LearningSessionRow(id=str(uuid4()), mode=payload.mode, status='active', question_ids=ids, cursor=0)
    db.add(session)
    db.commit()
    db.refresh(session)
    return {
        'session_id': session.id,
        'mode': session.mode,
        'total_questions': len(ids),
        'answered_count': 0,
        'question': _current_question(db, session),
    }


@router.post('/sessions/{session_id}/answers')
def submit_answer(session_id: str, payload: SubmitAnswerRequest, db: Session = Depends(get_db)) -> dict:
    try:
        canonical_id = str(UUID(session_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail='Study session was not found.') from exc
    session = db.get(LearningSessionRow, canonical_id)
    if not session:
        raise HTTPException(status_code=404, detail='Study session was not found.')
    if session.status != 'active':
        raise HTTPException(status_code=409, detail='Study session is already complete.')
    current = _current_question(db, session)
    if not current or current['question_id'] != payload.question_id:
        raise HTTPException(status_code=409, detail='This is not the current question in the session.')

    question = db.get(LearningQuestionRow, payload.question_id)
    selected = payload.selected_label.upper()
    option_by_label = {item['label']: item for item in question.options}
    if selected not in option_by_label:
        raise HTTPException(status_code=422, detail='Selected option is not part of this question.')
    is_correct = selected == question.correct_label
    db.add(LearningAttemptRow(
        session_id=session.id,
        question_id=question.id,
        selected_label=selected,
        is_correct=is_correct,
    ))
    session.cursor += 1
    completed = session.cursor >= len(session.question_ids)
    if completed:
        session.status = 'completed'
        session.completed_at = datetime.now(timezone.utc)
    db.commit()

    result = {
        'question_id': question.id,
        'selected_label': selected,
        'selected_text': option_by_label[selected]['text'],
        'is_correct': is_correct,
        'correct_label': question.correct_label,
        'correct_answer': question.correct_answer,
        'explanation': question.explanation,
        'legal_reference': question.term,
        'source_reference': question.reference,
        'legal_snapshot': '2026-11-24',
    }
    return {
        'result': result,
        'answered_count': session.cursor,
        'total_questions': len(session.question_ids),
        'completed': completed,
        'next_question': None if completed else _current_question(db, session),
    }


@router.get('/sessions/{session_id}/progress')
def session_progress(session_id: str, db: Session = Depends(get_db)) -> dict:
    try:
        canonical_id = str(UUID(session_id))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail='Study session was not found.') from exc
    session = db.get(LearningSessionRow, canonical_id)
    if not session:
        raise HTTPException(status_code=404, detail='Study session was not found.')
    attempts = list(db.scalars(select(LearningAttemptRow).where(LearningAttemptRow.session_id == session.id)))
    correct = sum(attempt.is_correct for attempt in attempts)
    return {
        'session_id': session.id,
        'mode': session.mode,
        'status': session.status,
        'answered_count': len(attempts),
        'total_questions': len(session.question_ids),
        'correct_count': correct,
        'accuracy': round(correct / len(attempts), 4) if attempts else 0,
        'current_question': _current_question(db, session),
    }
