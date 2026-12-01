"""Extract question-answer pairs from DOCX without changing their meaning."""

import hashlib
import re
import unicodedata
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from app.domain.knowledge.faq import ParsedFaq, ParsedFaqDocument

_WORD_NS = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_QUESTION = re.compile(r'^\s*(?:Câu\s*)?(\d+)[.:]\s+(.+?)\s*$')
_ANSWER = re.compile(r'^\s*Trả\s*lời\s*:\s*(.*)$', re.IGNORECASE)
_PART_HEADING = re.compile(r'^\s*PHẦN\s+(\d+)[.:]\s*(.+?)\s*$', re.IGNORECASE)
_NUMBERED_HEADING = re.compile(r'^\s*(\d{1,2})\.\s+(.+?)\s*$')
_DATE = re.compile(r'(\d{1,2}/\d{1,2}/\d{4})')


def normalize_faq_text(value: str) -> str:
    """Normalize Unicode and spacing only; do not paraphrase or edit facts."""
    value = unicodedata.normalize('NFC', value)
    return re.sub(r'\s+', ' ', value).strip()


def _read_docx_paragraphs(path: Path) -> list[tuple[int, str, dict[str, int]]]:
    if path.stat().st_size > 25 * 1024 * 1024:
        raise ValueError(f'DOCX is too large to parse safely: {path.name}')

    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > 2_000 or sum(entry.file_size for entry in infos) > 100 * 1024 * 1024:
            raise ValueError(f'DOCX archive expands beyond safe limits: {path.name}')
        try:
            document_xml = archive.read('word/document.xml')
        except KeyError as exc:
            raise ValueError(f'DOCX is missing word/document.xml: {path.name}') from exc

    root = ElementTree.fromstring(document_xml)
    parents = {child: parent for parent in root.iter() for child in parent}
    table_indexes = {table: index for index, table in enumerate(root.iter(f'{_WORD_NS}tbl'), start=1)}
    row_indexes: dict[ElementTree.Element, int] = {}
    cell_indexes: dict[ElementTree.Element, int] = {}
    for table in table_indexes:
        for row_index, row in enumerate(table.findall(f'{_WORD_NS}tr'), start=1):
            row_indexes[row] = row_index
            for cell_index, cell in enumerate(row.findall(f'{_WORD_NS}tc'), start=1):
                cell_indexes[cell] = cell_index

    paragraphs: list[tuple[int, str, dict[str, int]]] = []
    for paragraph_index, paragraph in enumerate(root.iter(f'{_WORD_NS}p')):
        parts: list[str] = []
        for node in paragraph.iter():
            if node.tag == f'{_WORD_NS}t':
                parts.append(node.text or '')
            elif node.tag == f'{_WORD_NS}tab':
                parts.append('\t')
            elif node.tag in (f'{_WORD_NS}br', f'{_WORD_NS}cr'):
                parts.append('\n')
        text = ''.join(parts).strip()
        if text:
            locator = {'paragraph': paragraph_index}
            ancestor = parents.get(paragraph)
            table = row = cell = None
            while ancestor is not None:
                if cell is None and ancestor.tag == f'{_WORD_NS}tc':
                    cell = ancestor
                elif row is None and ancestor.tag == f'{_WORD_NS}tr':
                    row = ancestor
                elif table is None and ancestor.tag == f'{_WORD_NS}tbl':
                    table = ancestor
                ancestor = parents.get(ancestor)
            if table in table_indexes:
                locator['table'] = table_indexes[table]
                if row in row_indexes:
                    locator['row'] = row_indexes[row]
                if cell in cell_indexes:
                    locator['cell'] = cell_indexes[cell]
            paragraphs.append((paragraph_index, text, locator))
    return paragraphs


def _source_version(paragraphs: list[tuple[int, str]]) -> str:
    for _, text in paragraphs[:20]:
        match = _DATE.search(text)
        if match and any(word in text.casefold() for word in ('cập nhật', 'ngày', 'đến')):
            day, month, year = match.group(1).split('/')
            return f'{year}-{int(month):02d}-{int(day):02d}'
        month_match = re.search(r'tháng\s+(\d{1,2})/(\d{4})', text, re.IGNORECASE)
        if month_match:
            return f'{month_match.group(2)}-{int(month_match.group(1)):02d}'
    return 'unversioned'


def _section_heading(text: str) -> tuple[int, str] | None:
    part = _PART_HEADING.match(text)
    if part:
        return int(part.group(1)), normalize_faq_text(part.group(2))

    numbered = _NUMBERED_HEADING.match(text)
    if numbered:
        title = normalize_faq_text(numbered.group(2))
        if title.isupper() and '?' not in title:
            return int(numbered.group(1)), title
    return None


def _parse_faq_blocks(
    *,
    source_filename: str,
    source_sha256: str,
    blocks: list[tuple[int, str, dict[str, int]]],
    project_code: str,
    project_name: str,
    source_version: str,
    expected_count: int | None,
) -> ParsedFaqDocument:
    current_section_no = 0
    current_section = 'Chưa phân loại'
    faqs: list[ParsedFaq] = []
    warnings: list[str] = []
    seen_numbers: set[tuple[int, int]] = set()

    for index, (paragraph_index, raw_answer, answer_source_locator) in enumerate(blocks):
        answer_match = _ANSWER.match(raw_answer)
        heading = _section_heading(raw_answer)
        if heading:
            current_section_no, current_section = heading
        if not answer_match:
            continue
        if index == 0:
            warnings.append(f'Answer at paragraph {paragraph_index} has no preceding question.')
            continue

        question_paragraph_index, raw_question, question_source_locator = blocks[index - 1]
        question_match = _QUESTION.match(raw_question)
        if not question_match:
            warnings.append(f'Answer at paragraph {paragraph_index} is not immediately preceded by a numbered question.')
            continue

        question_no = int(question_match.group(1))
        question = normalize_faq_text(question_match.group(2))
        answer = normalize_faq_text(answer_match.group(1))
        if not question.endswith('?'):
            warnings.append(f'Question {question_no} at paragraph {question_paragraph_index} does not end in a question mark.')
        if not answer:
            warnings.append(f'Question {question_no} at paragraph {paragraph_index} has an empty answer.')
        if current_section_no == 0:
            warnings.append(f'Question {question_no} at paragraph {question_paragraph_index} has no section heading.')

        number_key = (current_section_no, question_no)
        if number_key in seen_numbers:
            warnings.append(f'Duplicate question number {question_no} in section {current_section_no}.')
        seen_numbers.add(number_key)

        ordinal = len(faqs) + 1
        code = f'{project_code}-S{current_section_no:02d}-Q{question_no:02d}-{source_sha256[:10]}'
        embedding_text = (
            f'Project: {project_name}\n'
            f'Topic: {current_section}\n'
            f'Question: {question}\n'
            f'Answer: {answer}'
        )
        content_sha256 = hashlib.sha256(embedding_text.encode('utf-8')).hexdigest()
        locator = {
            'section_no': current_section_no,
            'section': current_section,
            'question_no': question_no,
            'ordinal': ordinal,
            'question_paragraph': question_paragraph_index,
            'answer_paragraph': paragraph_index,
        }
        for key in ('page', 'table', 'row', 'cell'):
            if key in question_source_locator:
                locator[f'question_{key}'] = question_source_locator[key]
            if key in answer_source_locator:
                locator[f'answer_{key}'] = answer_source_locator[key]
        faqs.append(
            ParsedFaq(
                code=code,
                project_code=project_code,
                project_name=project_name,
                section_no=current_section_no,
                section=current_section,
                question_no=question_no,
                ordinal=ordinal,
                raw_question=raw_question,
                raw_answer=raw_answer,
                question=question,
                answer=answer,
                embedding_text=embedding_text,
                content_sha256=content_sha256,
                source_locator=locator,
            )
        )

    if expected_count is not None and len(faqs) != expected_count:
        warnings.append(f'Filename declares {expected_count} Q/A pairs but extracted {len(faqs)}.')
    if not faqs:
        raise ValueError(f'No Q/A pairs found in {source_filename}')

    return ParsedFaqDocument(
        project_code=project_code,
        project_name=project_name,
        source_filename=source_filename,
        source_sha256=source_sha256,
        source_version=source_version,
        expected_count=expected_count,
        faqs=tuple(faqs),
        warnings=tuple(warnings),
    )


def _expected_count(filename: str) -> int | None:
    expected_match = re.search(r'_(\d+)_Cau_Hoi_Tra_Loi', filename, re.IGNORECASE)
    return int(expected_match.group(1)) if expected_match else None


def _join_wrapped_pdf_blocks(
    blocks: list[tuple[int, str, dict[str, int]]],
) -> list[tuple[int, str, dict[str, int]]]:
    """Join PDF line wraps inside question/answer blocks without crossing the next record."""
    merged: list[tuple[int, str, dict[str, int]]] = []
    index = 0
    while index < len(blocks):
        paragraph, text, source_locator = blocks[index]
        is_question = bool(_QUESTION.match(text))
        is_answer = bool(_ANSWER.match(text))
        if not (is_question or is_answer):
            merged.append(blocks[index])
            index += 1
            continue

        parts = [text]
        cursor = index + 1
        while cursor < len(blocks):
            next_text = blocks[cursor][1]
            if _QUESTION.match(next_text) or _ANSWER.match(next_text) or _section_heading(next_text):
                break
            parts.append(next_text)
            cursor += 1
        merged.append((paragraph, ' '.join(parts), source_locator))
        index = cursor
    return merged


def parse_faq_docx(path: str | Path, project_code: str, project_name: str) -> ParsedFaqDocument:
    source_path = Path(path)
    source_bytes = source_path.read_bytes()
    paragraphs = _read_docx_paragraphs(source_path)
    return _parse_faq_blocks(
        source_filename=source_path.name,
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
        blocks=paragraphs,
        project_code=project_code,
        project_name=project_name,
        source_version=_source_version([(paragraph_index, text) for paragraph_index, text, _ in paragraphs]),
        expected_count=_expected_count(source_path.name),
    )


def parse_faq_pdf(
    path: str | Path,
    project_code: str,
    project_name: str,
    source_version: str = 'unversioned',
) -> ParsedFaqDocument:
    """Extract born-digital PDF text with page locators; scanned PDFs require OCR."""
    from pypdf import PdfReader

    source_path = Path(path)
    source_bytes = source_path.read_bytes()
    reader = PdfReader(source_path, strict=True)
    if reader.is_encrypted:
        raise ValueError('Encrypted PDFs are not accepted by the FAQ ingestion worker.')
    if len(reader.pages) > 500:
        raise ValueError('PDF exceeds the 500-page processing limit.')

    blocks: list[tuple[int, str, dict[str, int]]] = []
    paragraph_index = 0
    text_chars = 0
    pages_with_text = 0
    page_texts: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        contents = page.get_contents()
        content_size = len(contents.get_data()) if contents else 0
        if content_size > 50 * 1024 * 1024:
            raise ValueError(f'PDF page {page_number} content stream exceeds the 50 MiB limit.')
        text = page.extract_text() or ''
        page_texts.append(text)
        if len(normalize_faq_text(text)) >= 20:
            pages_with_text += 1
        for line in text.splitlines():
            line = line.strip()
            if line:
                blocks.append((paragraph_index, line, {'page': page_number}))
                paragraph_index += 1
                text_chars += len(line)

    if not blocks or text_chars < 80 or pages_with_text == 0:
        raise ValueError('PDF has no usable text layer; OCR is required before FAQ extraction.')
    blocks = _join_wrapped_pdf_blocks(blocks)
    detected_version = source_version
    if detected_version == 'unversioned':
        detected_version = _source_version([(index, text) for index, text in enumerate(page_texts)])
    return _parse_faq_blocks(
        source_filename=source_path.name,
        source_sha256=hashlib.sha256(source_bytes).hexdigest(),
        blocks=blocks,
        project_code=project_code,
        project_name=project_name,
        source_version=detected_version,
        expected_count=_expected_count(source_path.name),
    )
