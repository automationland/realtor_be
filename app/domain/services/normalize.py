import re
import unicodedata
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from app.domain.enums import DIRECTIONS, LOW_RISE, PriceFlag, UnitStatus, UnitType

_SYNONYMS = {'SAI GON': 'SAIGON', 'HA NOI': 'HANOI', 'HA LONG': 'HALONG'}
_VN_TZ = timezone(timedelta(hours=7))
_DIR = {}
_STATUS = {}


def strip_accents(s: str) -> str:
    s = unicodedata.normalize('NFD', s)
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return s.replace('đ', 'd').replace('Đ', 'D')


def norm_text(s: str | None) -> str:
    s = strip_accents(str(s or '')).upper()
    return ' '.join(re.findall(r'[A-Z0-9]+', s))


def project_key(name: str | None) -> str:
    s = norm_text(name)
    for a, b in _SYNONYMS.items():
        s = re.sub(rf'\b{a}\b', b, s)
    return ' '.join(sorted(s.split()))


def project_code(name: str) -> str:
    return norm_text(name).replace(' ', '-')[:48]


def unit_type(raw: str | None) -> tuple[UnitType, int | None]:
    s = norm_text(raw)
    if not s:
        return UnitType.OTHER, None
    if 'DUPLEX' in s:
        m = re.search(r'(\d)\s*(?:PN|PHONG NGU|BR)', s)
        return UnitType.DUPLEX, int(m.group(1)) if m else None
    for key, t in (
        ('PENTHOUSE', UnitType.PENTHOUSE),
        ('SKY VILLA', UnitType.SKY_VILLA),
        ('OFFICETEL', UnitType.OFFICETEL),
        ('SHOP VILLA', UnitType.SHOP_VILLA),
        ('SHOPVILLA', UnitType.SHOP_VILLA),
        ('DON LAP', UnitType.DON_LAP),
        ('SONG LAP', UnitType.SONG_LAP),
        ('DAT NEN', UnitType.DAT_NEN),
    ):
        if key in s:
            return t, None
    if 'SHOP' in s or s in ('TMDV', 'THUONG MAI DICH VU'):
        return UnitType.SHOPHOUSE, None
    if 'LIEN KE' in s or 'TOWNHOUSE' in s or 'NHA PHO' in s:
        return (UnitType.LIEN_KE_GOC if 'GOC' in s else UnitType.LIEN_KE), None
    if 'BIET THU' in s or s == 'VILLA':
        return UnitType.DON_LAP, None
    if s.startswith('STU') or 'STUDIO' in s:
        return UnitType.STUDIO, 0
    m = re.search(r'(\d)\s*(?:PN|PHONG NGU|BR|BEDROOM)', s)
    if not m:
        return UnitType.OTHER, None
    n = int(m.group(1))
    plus = '+' in str(raw) or bool(re.search(r'\d\s*(?:PN|BR)\s*1\b|\bMR\b', s))
    name = f'{min(n, 4)}PN' + ('+' if plus and n <= 3 else '')
    return UnitType(name), n


def is_low_rise(t: UnitType, floor: int | None = None) -> bool:
    return t in LOW_RISE or (t == UnitType.SHOPHOUSE and floor is None)


def directions(raw: str | None) -> list[str]:
    if not _DIR:
        _DIR.update({norm_text(d): d for d in DIRECTIONS})
    out: list[str] = []
    for part in re.split(r'[-;,/]+', str(raw or '')):
        d = _DIR.get(norm_text(part))
        if d and d not in out:
            out.append(d)
    return out


def to_int(v) -> int | None:
    if v is None or str(v).strip() == '':
        return None
    try:
        return int(Decimal(str(v).replace(',', '').strip()))
    except (InvalidOperation, ValueError):
        return None


def to_dec(v) -> Decimal | None:
    if v is None or str(v).strip() == '':
        return None
    try:
        d = Decimal(str(v).replace(',', '.').strip())
    except InvalidOperation:
        return None
    return d if d > 0 else None


def to_text(v) -> str | None:
    s = str(v).strip() if v is not None else ''
    return s or None


def price_flag(list_price: int | None, early_price: int | None, area: Decimal | None) -> PriceFlag:
    if list_price is None:
        return PriceFlag.MISSING
    if list_price < 100_000_000:
        return PriceFlag.PLACEHOLDER
    if area:
        ppm = list_price / float(area)
        if ppm < 5_000_000 or ppm > 500_000_000:
            return PriceFlag.SUSPICIOUS
    if early_price and early_price > list_price:
        return PriceFlag.EARLY_GT_LIST
    return PriceFlag.OK


def excel_datetime(v) -> datetime | None:
    if v is None or v == '':
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=_VN_TZ)
    try:
        return (datetime(1899, 12, 30) + timedelta(days=float(v))).replace(tzinfo=_VN_TZ)
    except (TypeError, ValueError):
        pass
    # Text dates in the report: "06/12/2026", "06/12/2026 10:15", "2026-12-06 10:15:00".
    m = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?', str(v)) or re.search(
        r'(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{1,2}):(\d{2}))?', str(v)
    )
    if not m:
        return None
    a, b, c, hh, mm = m.groups()
    year, month, day = (int(a), int(b), int(c)) if len(a) == 4 else (int(c), int(b), int(a))
    try:
        return datetime(year, month, day, int(hh or 0), int(mm or 0), tzinfo=_VN_TZ)
    except ValueError:
        return None


def unit_status(raw: str | None) -> str:
    if not _STATUS:
        _STATUS.update({norm_text(s.value): s.value for s in UnitStatus})
    return _STATUS.get(norm_text(raw), UnitStatus.AVAILABLE.value)
