from types import SimpleNamespace

from app.infrastructure.knowledge import faq_search
from app.application.agent.tools.faq_tools import _needs_clarification


def test_search_text_normalizes_vietnamese_accents():
    assert faq_search._search_text('Phí quản lý căn hộ') == 'phi quan ly can ho'


def test_location_intent_does_not_match_the_word_for_company_unit():
    query_terms = faq_search._query_terms('Vị trí Vinhomes Sài Gòn Park ở đâu?')
    legal_entity_terms = faq_search._query_terms('Chủ đầu tư pháp lý của dự án là đơn vị nào?')
    assert 'intent:location' in query_terms
    assert 'intent:location' not in legal_entity_terms
    assert not (query_terms & legal_entity_terms)


def test_faq_asks_clarification_only_for_broad_fee_or_policy_queries():
    assert _needs_clarification('Phí ở La Pura gồm những gì?', 3)
    assert _needs_clarification('Chính sách QTopia Phước Hải thế nào?', 3)
    assert not _needs_clarification('Mức phí quản lý vận hành dự kiến ở La Pura là bao nhiêu?', 3)


def test_search_returns_no_unreviewed_faq_without_loading_embedding_model(monkeypatch):
    class FakeSession:
        def scalar(self, _statement):
            return SimpleNamespace(id=7, code='LA-PURA', name='La Pura')

        def execute(self, _statement):
            return []

        def close(self):
            pass

    monkeypatch.setattr(faq_search, 'new_session', FakeSession)

    def fail_if_loaded():
        raise AssertionError('Embedding model must not load when there are no approved FAQs.')

    monkeypatch.setattr(faq_search, 'SentenceTransformerEmbedder', fail_if_loaded)
    assert faq_search.HousingFaqSearch().search('phí quản lý là bao nhiêu', 'LA-PURA') == []


def test_search_rejects_invalid_result_limit():
    try:
        faq_search.HousingFaqSearch().search('tiện ích', 'LA-PURA', limit=20)
    except ValueError as exc:
        assert 'between 1 and 5' in str(exc)
    else:
        raise AssertionError('Expected invalid FAQ result limit to be rejected.')


def test_draft_preview_requires_explicit_opt_in_and_local_environment(monkeypatch):
    monkeypatch.setattr(
        faq_search,
        'get_settings',
        lambda: SimpleNamespace(faq_draft_preview=True, env='production'),
    )
    assert not faq_search.draft_preview_enabled()

    monkeypatch.setattr(
        faq_search,
        'get_settings',
        lambda: SimpleNamespace(faq_draft_preview=True, env='dev'),
    )
    assert faq_search.draft_preview_enabled()
