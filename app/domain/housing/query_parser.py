import re
from collections.abc import Iterable

from app.domain.entities import ParsedQuery
from app.domain.enums import CATEGORY_TYPES, Category, UnitType
from app.domain.services.normalize import norm_text, strip_accents

_NUM = r'(\d+(?:[.,]\d+)?)'
_MONEY_UNIT = {'ty': 1_000_000_000, 'ti': 1_000_000_000, 'trieu': 1_000_000, 'tr': 1_000_000, 'cu': 1_000_000}
_PU = r'(ty|ti|trieu|tr|cu)\b'
_AU = r'(?:m2|m²|met vuong|met|m)\b'
_MAX = r'duoi|toi da|khong qua|khong vuot|re hon|nho hon|it hon|<=?|max'
_MIN = r'tren|hon|toi thieu|it nhat|lon hon|>=?|min|tu'
_ABOUT = r'tam|khoang|quanh|co|chung|~'
_ABOUT_RATIO = 0.15

_DIRS = [
    ('dong bac', 'Đông Bắc'),
    ('dong nam', 'Đông Nam'),
    ('tay bac', 'Tây Bắc'),
    ('tay nam', 'Tây Nam'),
    ('dong', 'Đông'),
    ('tay', 'Tây'),
    ('nam', 'Nam'),
    ('bac', 'Bắc'),
    ('db', 'Đông Bắc'),
    ('dn', 'Đông Nam'),
    ('tb', 'Tây Bắc'),
    ('tn', 'Tây Nam'),
]

_TYPE_WORDS: list[tuple[str, Category | None, tuple[UnitType, ...]]] = [
    (r'shop ?villa', Category.LOW_RISE, (UnitType.SHOP_VILLA,)),
    (r'shop ?house|nha pho thuong mai', Category.SHOPHOUSE, (UnitType.SHOPHOUSE,)),
    (r'sky ?villa', Category.APARTMENT, (UnitType.SKY_VILLA,)),
    (r'song lap', Category.LOW_RISE, (UnitType.SONG_LAP,)),
    (r'don lap', Category.LOW_RISE, (UnitType.DON_LAP,)),
    (r'biet thu|villa', Category.LOW_RISE, (UnitType.DON_LAP, UnitType.SONG_LAP)),
    (r'lien ke|nha pho|townhouse', Category.LOW_RISE, (UnitType.LIEN_KE, UnitType.LIEN_KE_GOC)),
    (r'dat nen|lo dat|dat o', Category.LOW_RISE, (UnitType.DAT_NEN,)),
    (r'thap tang|nha dat|nha dat nen', Category.LOW_RISE, ()),
    (r'penthouse', Category.APARTMENT, (UnitType.PENTHOUSE,)),
    (r'duplex', Category.APARTMENT, (UnitType.DUPLEX,)),
    (r'officetel', Category.APARTMENT, (UnitType.OFFICETEL,)),
    (r'studio', Category.APARTMENT, (UnitType.STUDIO,)),
    (r'chung cu|can ho|apartment|\bcc\b', Category.APARTMENT, ()),
]

_LOCATION = re.compile(
    r'\b(?:(?:quan|q\.?)\s*(\d{1,2})\b'
    r'|(thu duc|binh duong|ha noi|hn|hcm|tp hcm|tphcm|sai gon|da nang|hai phong|nha trang|vung tau|ha long'
    r'|quang ninh|khanh hoa|dong nai|long an|ba ria|phu quoc|hung yen|thanh hoa|nghe an|hue))\b'
)

_PLACES = {
    'thu duc': 'Thủ Đức',
    'binh duong': 'Bình Dương',
    'ha noi': 'Hà Nội',
    'hn': 'Hà Nội',
    'hcm': 'TP.HCM',
    'tp hcm': 'TP.HCM',
    'tphcm': 'TP.HCM',
    'sai gon': 'Sài Gòn',
    'da nang': 'Đà Nẵng',
    'hai phong': 'Hải Phòng',
    'nha trang': 'Nha Trang',
    'vung tau': 'Vũng Tàu',
    'ha long': 'Hạ Long',
    'quang ninh': 'Quảng Ninh',
    'khanh hoa': 'Khánh Hòa',
    'dong nai': 'Đồng Nai',
    'long an': 'Long An',
    'ba ria': 'Bà Rịa',
    'phu quoc': 'Phú Quốc',
    'hung yen': 'Hưng Yên',
    'thanh hoa': 'Thanh Hóa',
    'nghe an': 'Nghệ An',
    'hue': 'Huế',
}

_STOP = {
    'can',
    'tim',
    'mua',
    'ban',
    'cho',
    'toi',
    'minh',
    'em',
    'anh',
    'chi',
    'muon',
    'gia',
    'o',
    'tai',
    'khu',
    'vuc',
    'gan',
    'co',
    'nao',
    'khong',
    'nhe',
    'a',
    'voi',
    'va',
    'hoac',
    'loai',
    'du',
    'an',
    'nha',
    'huong',
    'dien',
    'tich',
    'tam',
    'khoang',
    'tren',
    'duoi',
    'tu',
    'den',
    'the',
    'phong',
    'ngu',
    'cac',
    'nhung',
    'list',
    'show',
    'xem',
    'giup',
    'goi',
    'y',
    're',
    'dep',
    'tot',
    'con',
    'hang',
    'quy',
    'ho',
}

_GENERIC = {'VINHOMES', 'THE', 'KHU', 'DO', 'THI', 'CAN', 'HO', 'DU', 'AN', 'NHA', 'O', 'CITY', 'PARK', 'GREEN'}


def _fold(q: str) -> str:
    s = strip_accents(q).lower().replace('²', '2')
    s = re.sub(r'(\d)\s*k\b', r'\g<1>000', s)
    return re.sub(r'\s+', ' ', s).strip()


def _num(s: str) -> float:
    return float(s.replace(',', '.'))


def _money(num: str, unit: str, tail: str | None = None) -> int:
    v = _num(num)
    if tail and unit in ('ty', 'ti'):
        v += float(f'0.{tail}')
    return int(round(v * _MONEY_UNIT[unit]))


def _cut(s: str, m: re.Match) -> str:
    return s[: m.start()] + ' ' + s[m.end() :]


def _apply_range(pq: ParsedQuery, kind: str, qual: str | None, value: float) -> None:
    lo, hi = f'{kind}_min', f'{kind}_max'
    if qual and re.fullmatch(_MAX, qual):
        setattr(pq, hi, value)
    elif qual and re.fullmatch(_MIN, qual):
        setattr(pq, lo, value)
    else:
        setattr(pq, lo, value * (1 - _ABOUT_RATIO))
        setattr(pq, hi, value * (1 + _ABOUT_RATIO))


def _parse_price(s: str, pq: ParsedQuery) -> str:
    rng = re.compile(rf'(?:tu\s+)?{_NUM}\s*(?:{_PU})?\s*(?:-|den|toi|~)\s*{_NUM}\s*{_PU}')
    m = rng.search(s)
    if m:
        unit_b = m.group(4)
        pq.price_min = _money(m.group(1), m.group(2) or unit_b)
        pq.price_max = _money(m.group(3), unit_b)
        return _cut(s, m)
    one = re.compile(rf'(?:({_MAX}|{_MIN}|{_ABOUT})\s*)?{_NUM}\s*{_PU}(?:\s*(\d{{1,3}})\b(?!\s*(?:pn|m|phong)))?')
    m = one.search(s)
    if m:
        value = _money(m.group(2), m.group(3), m.group(4))
        _apply_range(pq, 'price', m.group(1), value)
        pq.price_min = int(pq.price_min) if pq.price_min is not None else None
        pq.price_max = int(pq.price_max) if pq.price_max is not None else None
        return _cut(s, m)
    return s


def _parse_area(s: str, pq: ParsedQuery) -> str:
    rng = re.compile(rf'(?:tu\s+)?{_NUM}\s*(?:{_AU})?\s*(?:-|den|toi|~)\s*{_NUM}\s*{_AU}')
    m = rng.search(s)
    if m:
        pq.area_min, pq.area_max = _num(m.group(1)), _num(m.group(2))
        return _cut(s, m)
    one = re.compile(rf'(?:({_MAX}|{_MIN}|{_ABOUT})\s*)?{_NUM}\s*{_AU}')
    m = one.search(s)
    if m:
        _apply_range(pq, 'area', m.group(1), _num(m.group(2)))
        return _cut(s, m)
    return s


def _parse_bedrooms(s: str, pq: ParsedQuery) -> str:
    m = re.search(r'\b(\d)\s*(?:\+\s*1\s*)?(?:pn|phong ngu|ngu|br|bedrooms?)\b', s)
    if m:
        pq.bedrooms = int(m.group(1))
        pq.category = pq.category or Category.APARTMENT.value
        return _cut(s, m)
    return s


def _parse_types(s: str, pq: ParsedQuery) -> str:
    for pattern, cat, types in _TYPE_WORDS:
        m = re.search(rf'\b(?:{pattern})\b', s)
        if not m:
            continue
        if cat and not pq.category:
            pq.category = cat.value
        pq.unit_types.extend(t.value for t in types if t.value not in pq.unit_types)
        s = _cut(s, m)
    return s


def _parse_directions(s: str, pq: ParsedQuery) -> str:
    words = '|'.join(re.escape(k) for k, _ in _DIRS)
    lookup = dict(_DIRS)
    pat = re.compile(rf'\b(?:huong|view|ban cong)\s+((?:{words})(?:\s*(?:,|/|-|va|hoac)\s*(?:{words}))*)\b')
    m = pat.search(s)
    if not m:
        return s
    for part in re.split(r'\s*(?:,|/|-|\bva\b|\bhoac\b)\s*', m.group(1)):
        d = lookup.get(part.strip())
        if d and d not in pq.directions:
            pq.directions.append(d)
    return _cut(s, m)


def _parse_location(s: str, pq: ParsedQuery) -> str:
    m = _LOCATION.search(s)
    if not m:
        return s
    pq.location_text = f'quận {m.group(1)}' if m.group(1) else _PLACES[m.group(2)]
    return _cut(s, m)


def _tokens(s: str) -> list[str]:
    t = norm_text(s)
    t = re.sub(r'\bSAI GON\b', 'SAIGON', t)
    t = re.sub(r'\bHA NOI\b', 'HANOI', t)
    return t.split()


def _best_run(q: list[str], name: list[str]) -> tuple[int, int, int]:
    best = (0, 0, 0)
    for i in range(len(q)):
        for j in range(len(name)):
            k = 0
            while i + k < len(q) and j + k < len(name) and q[i + k] == name[j + k]:
                k += 1
            if k > best[0]:
                best = (k, i, j)
    return best


def match_projects(s: str, projects: Iterable[tuple[int, str]]) -> tuple[list[tuple[int, str]], str]:
    q = _tokens(s)
    if not q:
        return [], s
    scored: dict[int, tuple[int, str, tuple[int, int]]] = {}
    for pid, name in projects:
        nt = _tokens(name)
        if not nt:
            continue
        k, i, _ = _best_run(q, nt)
        meaningful = [t for t in q[i : i + k] if t not in _GENERIC and not t.isdigit()]
        if not meaningful:
            continue
        ok = k >= 2 or (k == len(nt)) or (k == 1 and len(meaningful[0]) >= 5 and len(nt) <= 3)
        if ok and (pid not in scored or k > scored[pid][0]):
            scored[pid] = (k, name, (i, i + k))
    if not scored:
        return [], s
    top = max(v[0] for v in scored.values())
    hits = [(pid, v[1]) for pid, v in scored.items() if v[0] == top]
    spans = {v[2] for v in scored.values() if v[0] == top}
    used = {idx for a, b in spans for idx in range(a, b)}
    rest = ' '.join(t.lower() for n, t in enumerate(q) if n not in used)
    return hits, rest


def parse_query(q: str, projects: Iterable[tuple[int, str]] = ()) -> ParsedQuery:
    pq = ParsedQuery()
    s = _fold(q)
    for step in (_parse_price, _parse_area, _parse_bedrooms, _parse_types, _parse_directions, _parse_location):
        s = step(s, pq)
    hits, s = match_projects(s, projects)
    seen: set[int] = set()
    for pid, name in hits:
        if pid not in seen:
            seen.add(pid)
            pq.project_ids.append(pid)
            pq.project_names.append(name)
    if pq.category and not pq.unit_types and pq.bedrooms is None:
        pq.unit_types = sorted(t.value for t in CATEGORY_TYPES[Category(pq.category)])
    pq.rest = ' '.join(w for w in re.findall(r'[a-z0-9]+', s.lower()) if w not in _STOP)
    return pq


def bedroom_types(n: int) -> list[str]:
    if n <= 0:
        return [UnitType.STUDIO.value]
    if n >= 4:
        return [UnitType.PN4.value]
    return [f'{n}PN', f'{n}PN+']
