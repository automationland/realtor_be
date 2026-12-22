import json

from app.application.agent import sales_agent


def test_project_faq_question_is_answered_without_calling_gemini(monkeypatch):
    def fake_faq_tool(arguments):
        assert arguments['project_code'] == 'VINHOMES-GREEN-PARADISE'
        assert 'tiện ích' in arguments['query'].casefold()
        return '{"status":"matched","results":[{"answer":"Nguồn FAQ nêu hồ sơ tiện ích của dự án.","source":"green.docx","topic":"Tiện ích","faq_code":"FAQ-1","source_version":"2026-11-09"}]}'

    monkeypatch.setattr(
        sales_agent,
        '_lookup_project_faq',
        lambda query, project_code: json.loads(
            fake_faq_tool({'query': query, 'project_code': project_code})
        ),
    )
    agent = sales_agent.SalesAgent.__new__(sales_agent.SalesAgent)
    answer = agent.handle_message('Tiện ích Vinhomes Green Paradise có gì?')
    assert answer.startswith('Nguồn FAQ nêu hồ sơ tiện ích')
    assert 'green.docx' in answer


def test_project_faq_no_match_abstains_without_calling_gemini(monkeypatch):
    monkeypatch.setattr(
        sales_agent,
        '_lookup_project_faq',
        lambda _query, _project_code: {'status': 'no_verified_match', 'results': []},
    )
    agent = sales_agent.SalesAgent.__new__(sales_agent.SalesAgent)
    answer = agent.handle_message('Pháp lý La Pura thế nào?')
    assert 'không suy đoán' in answer


def test_learning_and_listing_questions_do_not_route_to_project_faq():
    assert sales_agent._project_faq_request('Ôn thi CCMG: phí môi giới?') is None
    assert sales_agent._project_faq_request('Tìm căn ở La Pura dưới 3 tỷ') is None


def test_broad_project_policy_question_asks_user_to_choose(monkeypatch):
    monkeypatch.setattr(
        sales_agent,
        '_lookup_project_faq',
        lambda _query, _project_code: {
            'status': 'ambiguous_preview',
            'clarify': [
                'Chính sách thanh toán ra sao?',
                'Chính sách ưu đãi gồm những gì?',
            ],
            'results': [],
        },
    )
    agent = sales_agent.SalesAgent.__new__(sales_agent.SalesAgent)
    answer = agent.handle_message('Chính sách QTopia Phước Hải thế nào?')
    assert 'muốn hỏi mục nào' in answer
    assert 'Chính sách thanh toán' in answer
    assert 'Chính sách ưu đãi' in answer
