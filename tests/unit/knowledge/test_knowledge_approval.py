from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.interfaces.api.admin import knowledge_upload


def test_approval_requires_explicit_human_review():
    with pytest.raises(HTTPException) as exc_info:
        knowledge_upload.approve_knowledge_document(
            1,
            knowledge_upload.ApproveDocumentRequest(reviewed_by='Reviewer'),
            None,
        )
    assert exc_info.value.status_code == 422


def test_approval_blocks_documents_with_unresolved_source_notes(monkeypatch):
    document = SimpleNamespace(
        id=1,
        status='pending_review',
        review_notes=['Source declares 84 FAQs but parser found 85.'],
        expected_faq_count=84,
        extracted_faq_count=85,
    )

    class FakeSession:
        rolled_back = False

        def get(self, _model, _document_id):
            return document

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    fake_session = FakeSession()
    monkeypatch.setattr(knowledge_upload, 'new_session', lambda: fake_session)
    with pytest.raises(HTTPException) as exc_info:
        knowledge_upload.approve_knowledge_document(
            1,
            knowledge_upload.ApproveDocumentRequest(
                reviewed_by='Reviewer', confirm_source_reviewed=True
            ),
            None,
        )
    assert exc_info.value.status_code == 409
    assert document.status == 'pending_review'
    assert fake_session.rolled_back


def test_approval_never_overrides_source_count_mismatch(monkeypatch):
    document = SimpleNamespace(
        id=1,
        status='pending_review',
        review_notes=[],
        expected_faq_count=84,
        extracted_faq_count=85,
    )

    class FakeSession:
        def get(self, _model, _document_id):
            return document

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(knowledge_upload, 'new_session', FakeSession)
    with pytest.raises(HTTPException) as exc_info:
        knowledge_upload.approve_knowledge_document(
            1,
            knowledge_upload.ApproveDocumentRequest(
                reviewed_by='Reviewer',
                confirm_source_reviewed=True,
                confirm_review_notes_resolved=True,
            ),
            None,
        )
    assert exc_info.value.status_code == 409
    assert document.status == 'pending_review'
