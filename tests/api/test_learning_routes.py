"""Isolated boundary and regression tests for CCMG learning endpoints."""

from collections.abc import Iterator
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import BigInteger, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.infrastructure.db.models import (
    LearningAttemptRow,
    LearningLawChunkRow,
    LearningQuestionRow,
    LearningSessionRow,
)
from app.infrastructure.db.session import Base, get_db
from app.interfaces.api.learning import routes


@compiles(JSONB, 'sqlite')
def _compile_jsonb_for_sqlite(_type, _compiler, **_kw):
    return 'JSON'


@compiles(BigInteger, 'sqlite')
def _compile_bigint_for_sqlite(_type, _compiler, **_kw):
    # SQLite requires INTEGER for rowid-backed autoincrement primary keys.
    return 'INTEGER'


@pytest.fixture
def learning_client() -> Iterator[tuple[TestClient, sessionmaker]]:
    engine = create_engine(
        'sqlite://',
        connect_args={'check_same_thread': False},
        poolclass=StaticPool,
    )
    tables = [
        LearningQuestionRow.__table__,
        LearningLawChunkRow.__table__,
        LearningSessionRow.__table__,
        LearningAttemptRow.__table__,
    ]
    Base.metadata.create_all(engine, tables=tables)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    app = FastAPI()
    app.include_router(routes.router)

    def override_get_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            yield client, factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


@pytest.fixture
def seeded_learning_client(learning_client):
    client, factory = learning_client
    with factory() as db:
        for index in range(1, 61):
            db.add(_question(index, dataset_code='CD1' if index % 2 else 'CD2'))
        db.add(_question(99, is_active=False))
        db.commit()
    return client, factory


def _question(index: int, *, dataset_code: str = 'CD1', is_active: bool = True) -> LearningQuestionRow:
    return LearningQuestionRow(
        id=f'{dataset_code}_{index}',
        dataset_code=dataset_code,
        question=f'Fixture question {index}?',
        options=[
            {'label': 'A', 'text': f'Wrong answer A for {index}'},
            {'label': 'B', 'text': f'Correct answer {index}'},
            {'label': 'C', 'text': f'Wrong answer C for {index}'},
            {'label': 'D', 'text': f'Wrong answer D for {index}'},
        ],
        correct_label='B',
        correct_answer=f'Correct answer {index}',
        topic_raw='fixture topic',
        explanation=f'Explanation for {index}.',
        term='Điều 1',
        reference='Fixture source, section 1',
        duplicate_group=f'group-{index}',
        is_active=is_active,
        quality_flags=[],
        source_file='fixture.json',
    )


def _start(client: TestClient, *, mode='practice', question_count=1, dataset_code=None):
    payload = {'mode': mode, 'question_count': question_count}
    if dataset_code is not None:
        payload['dataset_code'] = dataset_code
    return client.post('/api/v1/learning/sessions', json=payload)


@pytest.mark.parametrize(('mode', 'count'), [('practice', 1), ('practice', 10), ('exam', 50)])
def test_start_session_supported_modes_and_count_boundaries(seeded_learning_client, mode, count):
    client, _ = seeded_learning_client
    response = _start(client, mode=mode, question_count=count)
    assert response.status_code == 201
    data = response.json()
    assert data['mode'] == mode
    assert data['total_questions'] == count
    assert data['answered_count'] == 0
    assert data['question']['question_id']
    assert len(data['question']['options']) == 4


def test_question_answer_returns_the_canonical_active_bank_answer(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client

    class Embedder:
        def encode(self, _texts):
            return [[0.1, 0.2, 0.3]]

    class Qdrant:
        def query_points(self, **kwargs):
            assert kwargs['query_filter'].must[0].key == 'is_active'
            return SimpleNamespace(points=[SimpleNamespace(score=0.91, payload={'question_id': 'CD1_1'})])

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post(
        '/api/v1/learning/questions/answer',
        json={'query': 'A paraphrase of fixture question 1'},
    )

    assert response.status_code == 200
    data = response.json()
    assert data['matched'] is True
    assert data['question_id'] == 'CD1_1'
    assert data['correct_label'] == 'B'
    assert data['correct_answer'] == 'Correct answer 1'
    assert data['source_reference'] == 'Fixture source, section 1'


def test_question_answer_lexically_matches_a_near_verbatim_exam_question(seeded_learning_client, monkeypatch):
    client, factory = seeded_learning_client
    with factory() as db:
        question = _question(37, dataset_code='CD8')
        question.question = (
            'Thời điểm tính thuế khi hợp đồng chuyển nhượng có thỏa thuận bên mua là người nộp thuế thay cho bên bán?'
        )
        question.correct_label = 'B'
        question.correct_answer = 'Thời điểm làm thủ tục đăng ký quyền sở hữu, quyền sử dụng bất động sản.'
        question.reference = 'Khoản 3 Điều 17 Thông tư 92/2015/TT-BTC'
        db.add(question)
        db.commit()

    monkeypatch.setattr(
        routes,
        '_learning_vector_adapters',
        lambda: pytest.fail('A near-verbatim exam question should be resolved from Postgres first'),
    )
    response = client.post(
        '/api/v1/learning/questions/answer',
        json={
            'query': (
                'CCMG: Thời điểm tính thuế khi hợp đồng chuyển nhượng có thỏa thuận bên mua '
                'là người nộp thuế thay cho bên bán là khi nào?'
            )
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data['matched'] is True
    assert data['match_method'] == 'lexical'
    assert data['question_id'] == 'CD8_37'
    assert data['correct_label'] == 'B'
    assert 'đăng ký quyền sở hữu' in data['correct_answer']


def test_question_answer_abstains_on_low_confidence(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client

    class Embedder:
        def encode(self, _texts):
            return [[0.1, 0.2, 0.3]]

    class Qdrant:
        def query_points(self, **kwargs):
            return SimpleNamespace(points=[SimpleNamespace(score=0.77, payload={'question_id': 'CD1_1'})])

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post('/api/v1/learning/questions/answer', json={'query': 'Unrelated question'})

    assert response.status_code == 200
    assert response.json() == {'matched': False, 'reason': 'no_confident_match'}


def test_question_answer_never_returns_an_inactive_bank_record(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client

    class Embedder:
        def encode(self, _texts):
            return [[0.1, 0.2, 0.3]]

    class Qdrant:
        def query_points(self, **_kwargs):
            return SimpleNamespace(points=[SimpleNamespace(score=0.99, payload={'question_id': 'CD1_99'})])

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post('/api/v1/learning/questions/answer', json={'query': 'Question 99'})

    assert response.status_code == 200
    assert response.json() == {'matched': False, 'reason': 'question_not_approved'}


def test_catalog_only_counts_active_questions_by_dataset(seeded_learning_client):
    client, _ = seeded_learning_client
    response = client.get('/api/v1/learning/catalog')
    assert response.status_code == 200
    data = response.json()
    assert data['total_questions'] == 60
    assert {row['code']: row['question_count'] for row in data['datasets']} == {'CD1': 30, 'CD2': 30}


def test_session_filters_by_dataset_and_excludes_inactive_rows(seeded_learning_client):
    client, _ = seeded_learning_client
    response = _start(client, question_count=50, dataset_code='CD2')
    assert response.status_code == 201
    data = response.json()
    assert data['total_questions'] == 30
    assert data['question']['dataset_code'] == 'CD2'


@pytest.mark.parametrize(
    'payload',
    [
        {'mode': 'unknown', 'question_count': 1},
        {'mode': 'practice', 'question_count': 0},
        {'mode': 'practice', 'question_count': 51},
        {'mode': 'practice', 'question_count': 1, 'dataset_code': 'CDX'},
        {'mode': 'practice', 'question_count': 1, 'dataset_code': 'CD100'},
    ],
)
def test_session_rejects_invalid_payloads(seeded_learning_client, payload):
    client, _ = seeded_learning_client
    response = client.post('/api/v1/learning/sessions', json=payload)
    assert response.status_code == 422


def test_session_with_no_matching_bank_returns_service_unavailable(seeded_learning_client):
    client, _ = seeded_learning_client
    response = _start(client, question_count=1, dataset_code='CD99')
    assert response.status_code == 503


def test_empty_question_bank_returns_service_unavailable(learning_client):
    client, _ = learning_client
    response = _start(client, question_count=1)
    assert response.status_code == 503


def test_correct_answer_is_normalized_and_returns_explanation_and_sources(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client).json()
    question = session['question']
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': question['question_id'], 'selected_label': 'b'},
    )
    assert response.status_code == 200
    data = response.json()
    assert data['result']['is_correct'] is True
    assert data['result']['correct_label'] == 'B'
    assert data['result']['correct_answer'].startswith('Correct answer')
    assert data['result']['explanation']
    assert data['result']['source_reference']
    assert data['completed'] is True
    assert data['next_question'] is None


def test_wrong_answer_is_marked_and_returns_the_correct_answer(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client).json()
    question = session['question']
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': question['question_id'], 'selected_label': 'A'},
    )
    assert response.status_code == 200
    result = response.json()['result']
    assert result['is_correct'] is False
    assert result['correct_label'] == 'B'
    assert result['explanation']


@pytest.mark.parametrize('selected_label', ['1', 'AA', ''])
def test_answer_rejects_invalid_option_label_shape(seeded_learning_client, selected_label):
    client, _ = seeded_learning_client
    session = _start(client).json()
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': session['question']['question_id'], 'selected_label': selected_label},
    )
    assert response.status_code == 422


def test_answer_rejects_well_shaped_but_unavailable_option(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client).json()
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': session['question']['question_id'], 'selected_label': 'H'},
    )
    assert response.status_code == 422


@pytest.mark.parametrize('session_id', ['not-a-uuid', '00000000-0000-0000-0000-000000000000'])
def test_answer_and_progress_return_not_found_for_unknown_session(seeded_learning_client, session_id):
    client, _ = seeded_learning_client
    answer = client.post(
        f'/api/v1/learning/sessions/{session_id}/answers',
        json={'question_id': 'CD1_1', 'selected_label': 'B'},
    )
    progress = client.get(f'/api/v1/learning/sessions/{session_id}/progress')
    assert answer.status_code == 404
    assert progress.status_code == 404


def test_answer_rejects_non_current_question(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client, question_count=2).json()
    different_question_id = 'CD1_1' if session['question']['question_id'] != 'CD1_1' else 'CD1_3'
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': different_question_id, 'selected_label': 'B'},
    )
    assert response.status_code == 409


def test_completed_session_rejects_another_answer(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client).json()
    answer_url = f"/api/v1/learning/sessions/{session['session_id']}/answers"
    payload = {'question_id': session['question']['question_id'], 'selected_label': 'B'}
    assert client.post(answer_url, json=payload).status_code == 200
    assert client.post(answer_url, json=payload).status_code == 409


def test_progress_persists_mixed_results_and_accuracy(seeded_learning_client):
    client, _ = seeded_learning_client
    session = _start(client, question_count=2).json()
    first = session['question']
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': first['question_id'], 'selected_label': 'B'},
    )
    assert response.status_code == 200
    second = response.json()['next_question']
    assert second
    response = client.post(
        f"/api/v1/learning/sessions/{session['session_id']}/answers",
        json={'question_id': second['question_id'], 'selected_label': 'A'},
    )
    assert response.status_code == 200
    progress = client.get(f"/api/v1/learning/sessions/{session['session_id']}/progress")
    assert progress.status_code == 200
    data = progress.json()
    assert data['status'] == 'completed'
    assert data['answered_count'] == 2
    assert data['correct_count'] == 1
    assert data['accuracy'] == 0.5
    assert data['current_question'] is None


def test_missing_question_referenced_by_session_returns_service_unavailable(learning_client):
    client, factory = learning_client
    with factory() as db:
        db.add(LearningSessionRow(id='00000000-0000-0000-0000-000000000123', question_ids=['missing-question']))
        db.commit()
    response = client.get('/api/v1/learning/sessions/00000000-0000-0000-0000-000000000123/progress')
    assert response.status_code == 503


@pytest.mark.parametrize('payload', [{'query': 'hi'}, {'query': 'valid law question', 'limit': 0}, {'query': 'valid law question', 'limit': 6}])
def test_law_search_rejects_invalid_payload_before_loading_model(seeded_learning_client, monkeypatch, payload):
    client, _ = seeded_learning_client

    def fail_if_loaded():
        raise AssertionError('Embedding adapters must not load for invalid input')

    monkeypatch.setattr(routes, '_learning_vector_adapters', fail_if_loaded)
    response = client.post('/api/v1/learning/law-search', json=payload)
    assert response.status_code == 422


def test_exact_article_search_uses_postgres_and_returns_all_clauses(seeded_learning_client, monkeypatch):
    client, factory = seeded_learning_client
    with factory() as db:
        for clause in range(1, 5):
            db.add(
                LearningLawChunkRow(
                    id=f'law-62-{clause}',
                    content=f'Điều 62 khoản {clause}. Nội dung kiểm thử khoản {clause}.',
                    law_id='land-law-2024',
                    law_no='31/2024/QH15',
                    law_title='Luật Đất đai 2024',
                    effective_date='2025-01-01',
                    expiry_date=None,
                    article_no=62,
                    exact_citation=f'Điều 62 khoản {clause}',
                    chunk_type='article',
                    metadata_json={},
                    source_file='law-fixture.json',
                )
            )
        db.commit()

    monkeypatch.setattr(
        routes,
        '_learning_vector_adapters',
        lambda: pytest.fail('Exact article lookup should not load the embedding model'),
    )
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'Điều 62 Luật Đất đai 2024 quy định gì?', 'limit': 3},
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data['sources']) == 1
    assert data['sources'][0]['exact_citation'] == 'Điều 62'
    assert data['sources'][0]['law_no'] == '31/2024/QH15'
    assert all(f'khoản {clause}' in data['sources'][0]['content'] for clause in range(1, 5))


def test_exact_article_not_found_abstains_without_vector_fallback(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client
    monkeypatch.setattr(
        routes,
        '_learning_vector_adapters',
        lambda: pytest.fail('An exact article miss must not fall back to unrelated semantic results'),
    )
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'Điều 62 Luật Đất đai 2024 quy định gì?', 'limit': 3},
    )
    assert response.status_code == 200
    assert response.json()['sources'] == []


def test_unknown_explicit_law_number_does_not_return_same_article_from_other_law(seeded_learning_client, monkeypatch):
    client, factory = seeded_learning_client
    with factory() as db:
        db.add(
            LearningLawChunkRow(
                id='housing-law-article-17',
                content='Điều 17. Phạm vi đối tượng được sở hữu nhà ở tại Việt Nam.',
                law_id='housing-law',
                law_no='27/2023/QH15',
                law_title='Luật Nhà ở 2023',
                effective_date='2024-01-01',
                expiry_date=None,
                article_no=17,
                exact_citation='Điều 17',
                chunk_type='article',
                metadata_json={},
                source_file='law-fixture.json',
            )
        )
        db.commit()

    monkeypatch.setattr(
        routes,
        '_learning_vector_adapters',
        lambda: pytest.fail('An explicit but unknown law number must not fall back to another law'),
    )
    response = client.post(
        '/api/v1/learning/law-search',
        json={
            'query': 'Khoản 3 Điều 17 Thông tư 92/2015/TT-BTC quy định gì?',
            'limit': 3,
        },
    )
    assert response.status_code == 200
    assert response.json()['sources'] == []


def test_keyword_search_ranks_a_coherent_clause_above_scattered_matches(seeded_learning_client, monkeypatch):
    client, factory = seeded_learning_client
    with factory() as db:
        db.add_all(
            [
                LearningLawChunkRow(
                    id='law-period-good',
                    content=(
                        'Thời kỳ kế hoạch sử dụng đất quốc gia, kế hoạch sử dụng đất cấp tỉnh là 05 năm.'
                    ),
                    law_id='land-law',
                    law_no='31/2024/QH15',
                    law_title='Luật Đất đai 2024',
                    effective_date='2025-01-01',
                    expiry_date=None,
                    article_no=62,
                    exact_citation='Điều 62 khoản 4',
                    chunk_type='article',
                    metadata_json={},
                    source_file='law-fixture.json',
                ),
                LearningLawChunkRow(
                    id='law-period-noise',
                    content=(
                        'Thời điểm thực hiện chính sách thuộc phạm vi quốc gia. '
                        'Kế hoạch về lĩnh vực khác được giao cho cấp tỉnh. '
                        'Việc sử dụng một khu đất đai được xem xét riêng.'
                    ),
                    law_id='other-law',
                    law_no='02/2026/QH15',
                    law_title='Luật Example',
                    effective_date='2026-01-01',
                    expiry_date=None,
                    article_no=8,
                    exact_citation='Điều 8',
                    chunk_type='article',
                    metadata_json={},
                    source_file='law-fixture.json',
                ),
            ]
        )
        db.commit()

    monkeypatch.setattr(
        routes,
        '_learning_vector_adapters',
        lambda: pytest.fail('Strong lexical matches should not load the embedding model'),
    )
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'Thời kỳ kế hoạch sử dụng đất quốc gia và cấp tỉnh được quy định thế nào?', 'limit': 3},
    )
    assert response.status_code == 200
    sources = response.json()['sources']
    assert sources[0]['exact_citation'] == 'Điều 62 khoản 4'
    assert sources[0]['law_no'] == '31/2024/QH15'


def test_vector_search_still_serves_non_exact_queries(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client
    point = SimpleNamespace(
        score=0.91,
        payload={
            'content': 'A cited legal source.',
            'law_id': 'example-law',
            'law_no': '01/2026/QH15',
            'law_title': 'Example law',
            'effective_date': '2026-01-01',
            'expiry_date': None,
            'exact_citation': 'Điều 8 khoản 1',
            'source_snapshot': 'fixture',
        },
    )

    class Embedder:
        def encode(self, _texts):
            return [[0.1, 0.2, 0.3]]

    class Qdrant:
        def query_points(self, **kwargs):
            assert kwargs['collection_name'] == 'law-test'
            assert kwargs['limit'] == 3
            return SimpleNamespace(points=[point])

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'Which provision regulates unusual parcel eligibility?', 'limit': 3},
    )
    assert response.status_code == 200
    assert response.json()['sources'][0]['exact_citation'] == 'Điều 8 khoản 1'


def test_embedding_failure_falls_back_to_ranked_postgres_keywords(seeded_learning_client, monkeypatch):
    client, factory = seeded_learning_client
    with factory() as db:
        db.add(
            LearningLawChunkRow(
                id='land-law-article-8',
                content='Quy hoạch và sử dụng đất đai cần tuân thủ quy định.',
                law_id='land-law',
                law_no='01/2026/QH15',
                law_title='Luật Đất đai',
                effective_date='2026-01-01',
                expiry_date=None,
                article_no=8,
                exact_citation='Điều 8',
                chunk_type='article',
                metadata_json={},
                source_file='law-fixture.json',
            )
        )
        db.commit()

    class Embedder:
        def encode(self, _texts):
            raise OSError('private model-loading detail')

    class Qdrant:
        def query_points(self, **_kwargs):
            raise AssertionError('Qdrant must not be queried after embedding fails')

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'quy hoạch kế hoạch sử dụng đất đai hiện nay', 'limit': 3},
    )
    assert response.status_code == 200
    assert response.json()['sources'][0]['exact_citation'] == 'Điều 8'
    assert 'private model-loading detail' not in response.text


def test_embedding_failure_without_relevant_keyword_abstains_cleanly(seeded_learning_client, monkeypatch):
    client, _ = seeded_learning_client

    class Embedder:
        def encode(self, _texts):
            raise OSError('private model-loading detail')

    class Qdrant:
        def query_points(self, **_kwargs):
            raise AssertionError('Qdrant must not be queried after embedding fails')

    monkeypatch.setattr(routes, '_learning_vector_adapters', lambda: (Embedder(), Qdrant(), 'law-test'))
    response = client.post(
        '/api/v1/learning/law-search',
        json={'query': 'Which provision governs unknown maritime tax obligations?', 'limit': 3},
    )
    assert response.status_code == 200
    assert response.json()['sources'] == []
    assert 'private model-loading detail' not in response.text
