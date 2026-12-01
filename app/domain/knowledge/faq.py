"""Normalized FAQ source data and embedding content contracts."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedFaq:
    code: str
    project_code: str
    project_name: str
    section_no: int
    section: str
    question_no: int
    ordinal: int
    raw_question: str
    raw_answer: str
    question: str
    answer: str
    embedding_text: str
    content_sha256: str
    source_locator: dict[str, int | str]


@dataclass(frozen=True)
class ParsedFaqDocument:
    project_code: str
    project_name: str
    source_filename: str
    source_sha256: str
    source_version: str
    expected_count: int | None
    faqs: tuple[ParsedFaq, ...]
    warnings: tuple[str, ...]
