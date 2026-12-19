"""Agent tool for reviewed, project-scoped housing FAQ evidence."""

import json

from langchain_core.tools import tool

from app.infrastructure.knowledge.faq_search import (
    HousingFaqSearch,
    _query_terms,
    _search_text,
    draft_preview_enabled,
)


_BROAD_FAQ_INTENTS = (
    'chinh sach', 'phap ly', 'thong tin', 'phi', 'chi phi',
    'tien do', 'thanh toan', 'quy hoach',
)


def _needs_clarification(query: str, match_count: int) -> bool:
    normalized = f' {_search_text(query)} '
    broad_intent = any(f' {intent} ' in normalized for intent in _BROAD_FAQ_INTENTS)
    term_count = len(_query_terms(query))
    return match_count > 1 and (term_count <= 1 or (broad_intent and term_count <= 3))


@tool
def search_project_faq(query: str, project_code: str) -> str:
    """Tra cứu FAQ đã được duyệt cho một dự án nhà ở cụ thể.

    Dùng cho câu hỏi về thông tin dự án, tiện ích, chính sách và quy trình.
    Chỉ nhận project_code từ danh sách:
    VINHOMES-GREEN-PARADISE, VINHOMES-HAI-VAN-BAY,
    VINHOMES-SAI-GON-PARK, QTOPIA-PHUOC-HAI, LA-PURA.
    Nếu khách chưa nói rõ dự án, hãy hỏi lại thay vì tự chọn.
    """
    try:
        matches = HousingFaqSearch().search(query, project_code, limit=3)
        preview = any(
            not match.verified or not match.public or match.document_status != 'approved'
            for match in matches
        )
        if preview and not draft_preview_enabled():
            return json.dumps({'status': 'no_verified_match', 'project_code': project_code.strip().upper(), 'results': []}, ensure_ascii=False)
        ambiguity = _needs_clarification(query, len(matches))
        return json.dumps(
            {
                'status': (
                    'ambiguous_preview' if ambiguity and preview else
                    'ambiguous' if ambiguity else
                    'preview_unverified' if preview else
                    'matched' if matches else 'no_verified_match'
                ),
                'project_code': project_code.strip().upper(),
                'warning': (
                    'Bản xem thử nội bộ; dữ liệu chưa được xác minh, không dùng làm căn cứ mua bán.'
                    if preview else None
                ),
                'clarify': (
                    [match.question for match in matches[:3]] if ambiguity else []
                ),
                'results': [
                    {
                        'faq_code': match.code,
                        'topic': match.topic,
                        'question': match.question,
                        'answer': match.answer,
                        'source': match.source_filename,
                        'source_version': match.source_version,
                        'source_locator': match.source_locator,
                        'score': round(match.score, 4),
                        'verified': match.verified,
                        'document_status': match.document_status,
                    }
                    for match in matches
                ],
            },
            ensure_ascii=False,
        )
    except ValueError as exc:
        return json.dumps({'status': 'invalid_request', 'message': str(exc)}, ensure_ascii=False)
    except Exception:
        return json.dumps(
            {
                'status': 'retrieval_error',
                'message': 'Chưa truy xuất được FAQ đã xác minh. Hãy hỏi lại hoặc chuyển nhân viên tư vấn.',
            },
            ensure_ascii=False,
        )
