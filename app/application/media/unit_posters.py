"""Pick each unit's info poster (the image showing its code, prices and layout) from its Drive folder.

A folder mixes posters with price tables, policy pages, project renders and floor plans. Price tables
also print the unit code, so OCR alone is not enough; what tells them apart cheaply is the page: tables
and documents are mostly white, posters are photos and colour. So, per unit:

1. drop images that are mostly white page;
2. take the image whose OCR text has the unit code or a poster keyword ("Giá TTS", "Layout", ...);
3. only when OCR is unsure about the remaining colour images, ask a vision model yes/no.
"""

import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

WHITE_MAX = 0.2
IMAGE_EXT = ('.jpg', '.jpeg', '.png', '.webp')
KEYWORDS = (
    'TONG GIA',
    'GIA TTS',
    'GIA VAY',
    'GIA FULL',
    'GIA TTTD',
    'GIA THANH TOAN',
    'LAYOUT',
    'DT THONG THUY',
    'DTTT',
    'DT TIM TUONG',
    'LOAI CAN',
)
MAX_FILES = 12
MAX_AI_CHECKS = 3


@dataclass(frozen=True)
class ImageFacts:
    width: int
    height: int
    white: float  # share of near-white pixels: pages and tables are high, posters and photos low
    text: str | None  # OCR text, None when OCR did not run


class Drive(Protocol):
    def list_files(self, folder_id: str) -> list[tuple[str, str]]: ...

    def image(self, file_id: str, width: int = 1600) -> bytes: ...


@dataclass(frozen=True)
class UnitTarget:
    unit_id: int
    project_id: int
    code: str
    folder_id: str | None
    main_file_id: str | None


@dataclass
class Candidate:
    file_id: str
    name: str
    data: bytes
    facts: ImageFacts


@dataclass
class PosterResult:
    target: UnitTarget
    status: str  # poster | none | error
    poster: Candidate | None = None
    via: str | None = None  # ocr | ai
    files_seen: int = 0
    error: str | None = None
    notes: list[str] = field(default_factory=list)


def fold(text: str) -> str:
    """Upper case without Vietnamese accents ("Giá TTĐ" -> "GIA TTD")."""
    text = unicodedata.normalize('NFD', text.replace('Đ', 'D').replace('đ', 'd'))
    return ''.join(c for c in text if unicodedata.category(c) != 'Mn').upper()


def _alnum(text: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', fold(text))


def ocr_signal(facts: ImageFacts, code: str) -> tuple[bool, int]:
    """(unit code printed on it, how many poster keywords)."""
    if not facts.text:
        return False, 0
    text = fold(facts.text)
    wanted = _alnum(code)
    return bool(wanted) and wanted in _alnum(text), sum(k in text for k in KEYWORDS)


def judge(candidates: list[Candidate], code: str) -> tuple[Candidate | None, list[Candidate]]:
    """The poster OCR is sure of, else the colour images worth asking the vision model about."""
    colour = [c for c in candidates if c.facts.white <= WHITE_MAX]
    sure = []
    for c in colour:
        has_code, hits = ocr_signal(c.facts, code)
        if has_code or hits:
            sure.append(((has_code, min(hits, 3), -c.facts.white), c))
    if sure:
        return max(sure, key=lambda s: s[0])[1], []
    # Portrait first: most posters are tall, renders and floor plans are wide.
    unsure = sorted(colour, key=lambda c: (c.facts.height < c.facts.width, c.facts.white))
    return None, unsure


def _files(drive: Drive, t: UnitTarget, notes: list[str]) -> list[tuple[str, str]]:
    files: list[tuple[str, str]] = []
    if t.folder_id:
        try:
            files = [(i, n) for i, n in drive.list_files(t.folder_id) if n.lower().endswith(IMAGE_EXT)]
        except Exception as e:  # noqa: BLE001 - one unreadable folder must not stop the run
            notes.append(f'folder: {e}')
    if t.main_file_id and t.main_file_id not in {i for i, _ in files}:
        files.append((t.main_file_id, 'File nội bộ'))
    return files[:MAX_FILES]


def find_poster(
    t: UnitTarget,
    drive: Drive,
    read_facts: Callable[[bytes], ImageFacts],
    ai_check: Callable[[bytes, str], bool] | None = None,
) -> PosterResult:
    notes: list[str] = []
    files = _files(drive, t, notes)
    if not files:
        return PosterResult(t, 'error' if notes else 'none', error='; '.join(notes) or None, notes=notes)
    candidates = []
    for file_id, name in files:
        try:
            data = drive.image(file_id)
            candidates.append(Candidate(file_id, name, data, read_facts(data)))
        except Exception as e:  # noqa: BLE001 - skip one broken file, keep the rest
            notes.append(f'{file_id}: {e}')
    if not candidates:
        return PosterResult(t, 'error', files_seen=len(files), error='; '.join(notes)[:500], notes=notes)
    poster, unsure = judge(candidates, t.code)
    if poster:
        return PosterResult(t, 'poster', poster, 'ocr', len(files), notes=notes)
    if ai_check:
        for c in unsure[:MAX_AI_CHECKS]:
            try:
                if ai_check(c.data, t.code):
                    return PosterResult(t, 'poster', c, 'ai', len(files), notes=notes)
            except Exception as e:  # noqa: BLE001 - treat a failed check as "no"
                notes.append(f'ai: {e}')
    return PosterResult(t, 'none', files_seen=len(files), notes=notes)
