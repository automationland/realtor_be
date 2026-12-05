import re
from dataclasses import dataclass, field

from app.domain.housing.query_parser import parse_query
from app.domain.services.normalize import strip_accents

_MONEY = re.compile(r'(\d+(?:[.,]\d+)?)\s*(ty|ti|trieu|tr)\b(?:\s*(\d{1,3})\b(?!\s*(?:m|pn|phong)))?')
_AREA = re.compile(r'(\d+(?:[.,]\d+)?)\s*(?:m2|m²|met vuong)\b')
_BEDS = re.compile(r'\b(\d)\s*(?:\+\s*1\s*)?(?:pn|phong ngu|ngu|bedrooms?)\b')
_RANGE = re.compile(r'\d+(?:[.,]\d+)?\s*(?:ty|trieu|tr)?\s*(?:-|den|toi)\s*\d+(?:[.,]\d+)?\s*(?:ty|trieu|tr)\b')
_LIST_PAGE = re.compile(
    r'^\s*(?:mua ban|ban|cho thue)\s+(?:can ho|chung cu|nha|dat|biet thu)[^|]*(?:gia (?:tot|re)|tai|o)\b'
)
_OVERVIEW = re.compile(
    r'bang gia|mua ban|cap nhat|csbh|chinh sach|thong tin|tien do|phan tich|tong quan|gia ban'
    r'|\bt\d{1,2}/20\d\d|thang \d{1,2}'
)
_MIN_PER_M2 = 10_000_000
_MAX_PER_M2 = 1_500_000_000
_MIN_PRICE = 100_000_000
_MIN_LISTING_PRICE = 500_000_000
_MAX_PRICE = 500_000_000_000


@dataclass
class ListingFacts:
    price_vnd: int | None = None
    price_text: str | None = None
    area_m2: float | None = None
    bedrooms: int | None = None
    category: str | None = None
    unit_types: list[str] = field(default_factory=list)
    directions: list[str] = field(default_factory=list)
    kind: str = 'page'


def _fold(s: str) -> str:
    return re.sub(r'\s+', ' ', strip_accents(s).lower().replace('²', '2'))


def _money(m: re.Match) -> int:
    v = float(m.group(1).replace(',', '.'))
    if m.group(3) and m.group(2) in ('ty', 'ti'):
        v += float(f'0.{m.group(3)}')
    return int(round(v * (1_000_000_000 if m.group(2) in ('ty', 'ti') else 1_000_000)))


def extract_facts(title: str, snippet: str = '') -> ListingFacts:
    text = f'{title}. {snippet}'
    s = _fold(text)
    f = ListingFacts()
    price_part = _RANGE.sub(' ', s)
    for m in _MONEY.finditer(price_part):
        v = _money(m)
        if _MIN_PRICE <= v <= _MAX_PRICE:
            f.price_vnd, f.price_text = v, m.group(0).strip()
            break
    a = _AREA.search(s)
    if a:
        area = float(a.group(1).replace(',', '.'))
        if 10 <= area <= 20_000:
            f.area_m2 = area
    b = _BEDS.search(s)
    if b:
        f.bedrooms = int(b.group(1))
    pq = parse_query(text)
    f.category = pq.category
    f.unit_types = [] if len(pq.unit_types) > 3 else list(pq.unit_types)
    f.directions = pq.directions
    t = _fold(title)
    looks_like_list = bool(_LIST_PAGE.search(t) or _RANGE.search(t) or _OVERVIEW.search(t))
    has_detail = f.area_m2 is not None or f.bedrooms is not None
    plausible = f.area_m2 is None or (f.price_vnd and _MIN_PER_M2 <= f.price_vnd / f.area_m2 <= _MAX_PER_M2)
    priced = (f.price_vnd or 0) >= _MIN_LISTING_PRICE
    f.kind = 'listing' if priced and has_detail and plausible and not looks_like_list else 'page'
    return f
