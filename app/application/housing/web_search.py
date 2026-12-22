"""Tavily-first public listing search with company inventory fallback left pending."""

import asyncio
import re
import unicodedata
from datetime import UTC, datetime
from html import unescape
from typing import Protocol
from urllib.parse import urlsplit

from app.domain.housing.location import (
    area_matches,
    extract_requested_area,
    known_places_area,
    listing_location_evidence,
    location_parts,
    normalize_location,
)


class SearchNotConfigured(RuntimeError):
    """Raised when external web search credentials are missing."""


class SearchUnavailable(RuntimeError):
    """Raised when the web search provider is unavailable."""


class WebSearchPort(Protocol):
    async def search(self, query: str, *, limit: int) -> list[dict[str, object]]: ...


class GeocoderPort(Protocol):
    async def geocode(self, query: str) -> dict[str, object] | None: ...


class ListingEnricherPort(Protocol):
    async def enrich(self, listing: dict[str, object]) -> dict[str, object]: ...


_PRICE_RE = re.compile(r'(?<!\w)(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b', re.IGNORECASE)
_PRICE_RANGE_RE = re.compile(
    r'(?<!\w)(\d+(?:[.,]\d+)?)\s*(?:-|–|—|đến|tới)\s*' r'(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b',
    re.IGNORECASE,
)
_PRICE_CEILING_RE = re.compile(
    r'\b(dưới|nhỏ hơn|thấp hơn|tối đa|không quá|trở xuống)\s*(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b',
    re.IGNORECASE,
)
_PRICE_QUERY_RANGE_RE = re.compile(
    r'\b(?:từ\s*)?(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)?\s*'
    r'(?:-|–|—|đến|tới)\s*(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b',
    re.IGNORECASE,
)
_PRICE_TARGET_RE = re.compile(
    r'\b(?:giá|ngân sách)(?:\s+(?:khoảng|tầm))?\s*(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b'
    r'|\b(?:khoảng|tầm)\s*(\d+(?:[.,]\d+)?)\s*(tỷ|tỉ|ty|triệu|tr)\b',
    re.IGNORECASE,
)
_BEDROOM_RE = re.compile(r'\b(\d{1,2})\s*(?:pn|phòng\s*ngủ|bedroom)', re.IGNORECASE)
_ADDRESS_RE = re.compile(
    r'(?:(?:đường|đ\.|hẻm|ngõ|phố)\s+[^,;|\n]{2,80},\s*)?'
    r'(?:phường|p\.?)\s*[^,;|\n]{1,40},\s*(?:quận|q\.?)\s*[^,;|\n]{1,40}'
    r'(?:,\s*(?:tp\.?\s*[^,;|\n]{2,40}|hồ chí minh|hà nội|đà nẵng|hải phòng))?',
    re.IGNORECASE,
)
_RESIDENTIAL_RE = re.compile(
    r'\b(?:nhà bán|bán nhà|mua bán nhà|nhà phố|nhà đất|căn hộ|chung cư|đất nền|biệt thự|'
    r'villa|apartment|condo|townhouse|real estate|bất động sản|bds|rao bán nhà|rao bán căn hộ)\b',
    re.IGNORECASE,
)
_NON_RESIDENTIAL_TITLE_RE = re.compile(
    r'\b(?:bảng giá xe|xe ô tô|ô tô|xe máy|ford|toyota|hyundai|vinfast|điện thoại|nội thất|máy lạnh)\b',
    re.IGNORECASE,
)
_AGGREGATE_PAGE_RE = re.compile(
    r'\b(?:tổng hợp|danh sách chung cư|bảng giá mới nhất|top\s+\d+\s+dự án|'
    r'mua bán căn hộ chung cư\s+(?:quận|phường)|\d+\s+căn(?:\s+hộ)?|đang mở bán|'
    r'giá tốt\s+t\d{1,2}[/.-]\d{4})\b',
    re.IGNORECASE,
)
_NON_PROPERTY_IMAGE_RE = re.compile(
    r'(?:^|[/_.-])(?:logo|favicon|icon|avatar|profile|banner|social|share|'
    r'placeholder|no[-_]?image|default|thumbnail|thumb|qr|sprite|widget|badge|'
    r'watermark|loading|pixel|tracking)(?:[/_.-]|$)',
    re.IGNORECASE,
)
_APARTMENT_RE = re.compile(r'\b(?:căn hộ|chung cư|apartment|condo|studio)\b', re.IGNORECASE)
_HOUSE_RE = re.compile(
    r'\b(?:bán nhà|nhà bán|mua bán nhà|nhà riêng|nhà phố|nhà đất|đất nền|biệt thự|townhouse|villa)\b', re.IGNORECASE
)
_MARKET_ARTICLE_RE = re.compile(
    r'\b(?:thị trường|triển vọng|cung cầu|phân khúc|xu hướng|mặt bằng giá|phân tích|đổ tiền|vì sao chọn|'
    r'rao bán gần\s+\d+|quý\s+\d|giá rao|theo từng dự án)\b',
    re.IGNORECASE,
)


def _has_numbered_street_address(address: str) -> bool:
    return bool(
        re.match(
            r'^\s*(?:số\s*)?\d+[A-Za-z]?(?:/\d+[A-Za-z]?)*(?:\s*[-–]\s*\d+[A-Za-z]?)?\s+'
            r'(?:đường\s+)?[A-ZÀ-Ỵ][^,;|]{2,60}',
            address,
            re.IGNORECASE,
        )
    )


def _is_residential_listing(source: dict[str, object]) -> bool:
    title = str(source.get('title') or '')
    if _NON_RESIDENTIAL_TITLE_RE.search(title) or _AGGREGATE_PAGE_RE.search(title):
        return False
    text = ' '.join(str(source.get(key) or '') for key in ('title', 'snippet', 'property_type'))
    return bool(_RESIDENTIAL_RE.search(text))


def _property_photo_urls(images: object) -> list[str]:
    """Keep HTTPS photo candidates and discard logos, icons and page artwork."""
    if not isinstance(images, list):
        return []
    photos: list[str] = []
    for value in images:
        if not isinstance(value, str):
            continue
        try:
            parsed = urlsplit(value.strip())
        except ValueError:
            continue
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
            continue
        if _NON_PROPERTY_IMAGE_RE.search(parsed.path) or not re.search(
            r'\.(?:jpe?g|png|webp|avif)(?:$|/)', parsed.path, re.I
        ):
            continue
        host = parsed.hostname.casefold()
        if host == 'facebook.com' or host.endswith(('.facebook.com', '.instagram.com', '.pinterest.com')):
            continue
        url = parsed.geturl()
        if url not in photos:
            photos.append(url)
        if len(photos) == 8:
            break
    return photos


def _requested_property_type(query: str) -> str | None:
    """Keep an explicitly requested apartment or house type from the user's seed."""
    seed_match = re.search(r'yêu cầu ban đầu\s+([^,;|]+)', query, re.IGNORECASE)
    intent = seed_match.group(1) if seed_match else query
    if _APARTMENT_RE.search(intent):
        return 'apartment'
    if (
        _HOUSE_RE.search(intent)
        or re.search(r'\bnhà\s+(?:riêng|phố|đất)\b', intent, re.IGNORECASE)
        or re.search(r'\b(?:tim|mua|ban)\s+nha\b', _fold_text(intent))
        or re.match(r'\s*nhà\b', intent, re.IGNORECASE)
    ):
        return 'house'
    return None


def _matches_property_type(source: dict[str, object], requested_type: str | None) -> bool:
    if requested_type is None:
        return True
    title = str(source.get('title') or '')
    property_type = str(source.get('property_type') or '')
    text = ' '.join((title, str(source.get('snippet') or ''), property_type))
    if _MARKET_ARTICLE_RE.search(text):
        return False
    title_apartment = bool(_APARTMENT_RE.search(title) or _APARTMENT_RE.search(property_type))
    title_house = bool(re.search(r'\b(?:nhà|townhouse|villa|homestay)\b', title, re.I))
    if re.search(r'\bbiệt thự\b', title, re.I) and not re.search(r'\b(?:đất|lô)\b', title, re.I):
        title_house = True
    if requested_type == 'apartment':
        return title_apartment and not title_house
    return title_house and not title_apartment


def _format_vnd(amount: int) -> str:
    if amount >= 1_000_000_000:
        return f'{amount / 1_000_000_000:g} tỷ'.replace('.', ',')
    return f'{amount / 1_000_000:g} triệu'.replace('.', ',')


def _amount_vnd(amount: str, unit: str) -> int:
    multiplier = 1_000_000_000 if unit.lower() in {'tỷ', 'tỉ', 'ty'} else 1_000_000
    return int(float(amount.replace(',', '.')) * multiplier)


def _listing_facts(text: str) -> tuple[str | None, int | None, int | None, tuple[int, int] | None]:
    price_text = None
    price_vnd = None
    price_range = None

    def per_sqm(match: re.Match) -> bool:
        return bool(re.match(r'\s*(?:/\s*m(?:2|²)|mỗi\s*m(?:2|²)|mét\s+vuông)', text[match.end() :], re.I))

    range_match = _PRICE_RANGE_RE.search(text)
    if range_match:
        low = _amount_vnd(range_match.group(1), range_match.group(3))
        high = _amount_vnd(range_match.group(2), range_match.group(3))
        price_text = f'{range_match.group(1)}–{range_match.group(2)} {range_match.group(3)}'
        if per_sqm(range_match):
            price_text += '/m²'
        else:
            price_range = (min(low, high), max(low, high))
    else:
        matches = list(_PRICE_RE.finditer(text))
        price_match = next((match for match in matches if not per_sqm(match)), matches[0] if matches else None)
        if price_match:
            price_text = price_match.group(0)
            if per_sqm(price_match):
                price_text += '/m²'
            else:
                price_vnd = _amount_vnd(price_match.group(1), price_match.group(2))
    bedroom_match = _BEDROOM_RE.search(text)
    bedrooms = int(bedroom_match.group(1)) if bedroom_match else None
    return price_text, price_vnd, bedrooms, price_range


def _search_constraints(query: str) -> dict[str, object]:
    price_range = _PRICE_QUERY_RANGE_RE.search(query)
    target = _PRICE_TARGET_RE.search(query)
    # Conversational search queries put the newest budget first, then append
    # the original request for context. Let that current target replace a stale
    # range retained in the original request.
    if price_range and target and target.end() < price_range.start():
        price_range = None
    ceiling = _PRICE_CEILING_RE.search(query)
    if price_range:
        target = None
    bedroom_match = _BEDROOM_RE.search(query)
    target_amount = (
        (target.group(1), target.group(2))
        if target and target.group(1)
        else ((target.group(3), target.group(4)) if target else None)
    )
    if (
        not target_amount
        and not price_range
        and not ceiling
        and re.search(r'\b(?:tìm|nhà|căn\s*hộ|chung\s*cư|bất\s*động\s*sản)\b', query, re.IGNORECASE)
    ):
        bare_price = _PRICE_RE.search(query)
        if bare_price:
            target_amount = (bare_price.group(1), bare_price.group(2))
    return {
        'price_ceiling_vnd': _amount_vnd(ceiling.group(2), ceiling.group(3)) if ceiling else None,
        'price_ceiling_strict': bool(ceiling and ceiling.group(1).casefold() in {'dưới', 'nhỏ hơn', 'thấp hơn'}),
        'price_target_vnd': _amount_vnd(*target_amount) if target_amount else None,
        'price_min_vnd': (
            _amount_vnd(price_range.group(1), price_range.group(2) or price_range.group(4)) if price_range else None
        ),
        'price_max_vnd': _amount_vnd(price_range.group(3), price_range.group(4)) if price_range else None,
        'bedrooms': int(bedroom_match.group(1)) if bedroom_match else None,
    }


def _criteria_match(
    constraints: dict[str, object],
    price_vnd: int | None,
    bedrooms: int | None,
    price_range: tuple[int, int] | None,
) -> str | None:
    matched = True
    price_min = constraints.get('price_min_vnd')
    price_max = constraints.get('price_max_vnd')
    if isinstance(price_min, int) and isinstance(price_max, int):
        if price_vnd is not None:
            if price_vnd < price_min or price_vnd > price_max:
                return None
        elif price_range is not None:
            low, high = price_range
            if high < price_min or low > price_max:
                return None
            if low < price_min or high > price_max:
                matched = False
        else:
            matched = False
    ceiling = constraints['price_ceiling_vnd']
    if isinstance(ceiling, int):
        strict = bool(constraints['price_ceiling_strict'])
        if price_vnd is not None:
            mismatch = price_vnd >= ceiling if strict else price_vnd > ceiling
            if mismatch:
                return None
        elif price_range is not None:
            low, high = price_range
            if low >= ceiling if strict else low > ceiling:
                return None
            if high >= ceiling if strict else high > ceiling:
                matched = False
        else:
            matched = False
    target = constraints['price_target_vnd']
    if isinstance(target, int):
        # A stated budget is a ceiling with modest flexibility for “tầm/khoảng”
        # searches. It must never return a much more expensive listing as a match.
        target_limit = target + target * 15 // 100
        # “Tầm 4 tỷ” means roughly that price: far cheaper listings are another segment, or a rent,
        # a deposit or a price per m² read from the text.
        target_floor = target * 6 // 10
        if price_vnd is not None:
            if price_vnd > target_limit or price_vnd < target_floor:
                return None
        elif price_range is not None:
            low, high = price_range
            if low > target_limit or high < target_floor:
                return None
            if high > target_limit:
                matched = False
        else:
            matched = False
    required_bedrooms = constraints['bedrooms']
    if isinstance(required_bedrooms, int):
        if bedrooms is None:
            matched = False
        elif bedrooms != required_bedrooms:
            return None
    return 'matched' if matched else 'unverified'


def _listing_address(text: str) -> str | None:
    """Extract an explicit ward/district address from search text for geocoding."""
    plain = re.sub(r'\s+', ' ', unescape(text)).strip()
    # Search result titles frequently append their publication month to an area.
    plain = re.sub(r'\s*\((?:0?[1-9]|1[0-2])[/.-]\d{4}\)', '', plain)
    # Hanoi listings often omit the old district or use a nested alley number.
    # Require an explicit house label, street marker and city in the source.
    explicit = re.search(
        r'\bsố(?:\s+nhà)?\s+(?P<number>\d+[A-Za-z]?(?:/\d+[A-Za-z]?)*)'
        r'\s*,?\s+(?P<street>(?:phố|đường|ngõ|hẻm)\s+[^;|]{2,180}?)'
        r'\b(?P<city>Hà Nội|Hồ Chí Minh|Đà Nẵng|Hải Phòng)\b',
        plain,
        re.IGNORECASE,
    )
    if explicit:
        return f'{explicit["number"]} {explicit["street"]}{explicit["city"]}'.strip(' ,.;')
    labelled_street = re.search(
        r'\bđịa chỉ\s*:\s*((?:đường|phố|đ\.)\s+[^;|]{2,160}?' r'\b(?:Hà Nội|Hồ Chí Minh|Đà Nẵng|Hải Phòng|Cần Thơ)\b)',
        plain,
        re.IGNORECASE,
    )
    if labelled_street:
        return labelled_street[1].strip(' ,.;')
    labelled_province = re.search(
        r'\bđịa chỉ\s*:\s*(.{3,220}?\b(?:tỉnh|thành phố|tp\.?)\s+[^,;.!]{2,60})',
        plain,
        re.IGNORECASE,
    )
    if labelled_province:
        return labelled_province[1].strip(' ,.;')
    numbered = re.search(
        r'(?:^|[,;|]|\b(?:tại|ở)\s+)\s*(?:địa chỉ\s*:?\s*)?(?:số\s*)?'
        r'\d+[A-Za-z]?(?:/\d+[A-Za-z]?)?(?:\s*[-–]\s*\d+[A-Za-z]?)?\s+'
        r'(?:đường\s+)?[^,;|]{2,60},\s*(?:phường|p\.?)\s*[^,;|]{1,40},\s*'
        r'(?:quận|q\.?)\s*[^,;|]{1,40}'
        r'(?:,\s*(?:tp\.?\s*[^,;|]{2,40}|hồ chí minh|hà nội|đà nẵng|hải phòng))?',
        plain,
        re.IGNORECASE,
    )
    if numbered:
        return re.sub(
            r'^(?:tại|ở)\s+',
            '',
            numbered.group(0).strip(' ,.;'),
            flags=re.IGNORECASE,
        )
    match = _ADDRESS_RE.search(plain)
    if match:
        address = match.group(0).strip(' ,.;')
        address = re.split(
            r'\s+(?:mã\s*tin|hợp\s*tác|liên\s*hệ|đăng\s+ngày|cập\s*nhật|diện\s*tích|giá\s+bán)\b',
            address,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        return address.strip(' ,.;')
    # Common Vietnamese listing shorthand: “Xô Viết Nghệ Tĩnh P26 Bình Thạnh”.
    # Only accept known HCMC districts here; other shorthand remains unlocated.
    known_districts = r'(Bình Thạnh|Bình Tân|Gò Vấp|Tân Bình|Tân Phú|Phú Nhuận|Thủ Đức|Quận\s*[1-9]|Quận\s*1[0-2])'
    shorthand = re.search(
        rf'(?P<street>[^,;|]{{3,80}}?)\s+P\.?\s*(?P<ward>\d{{1,2}})\s+(?P<district>{known_districts})',
        plain,
        re.IGNORECASE,
    )
    if shorthand:
        street = shorthand.group('street').strip(' .-')
        district = shorthand.group('district').strip()
        ward = shorthand.group('ward')
        return f'{street}, Phường {ward}, Quận {district}, Thành phố Hồ Chí Minh'
    # Some listing cards spell the full ward and put a hyphenated old-district
    # shorthand beside a road. Keep the road only when the same source names
    # both its ward and district; never turn a nearby-place mention into an address.
    legacy_hcm = re.search(
        r'\b(?:đường|phố)\s+(?P<road>[^,;|.!]{3,100})',
        plain,
        re.IGNORECASE,
    )
    hcm_context = re.search(r'\b(?:hcm|tp\.?\s*hcm|hồ\s*chí\s*minh|sài\s*gòn)\b', plain, re.I)
    govap_context = re.search(r'\b(?:quận\s*)?gò\s*vấp\b', plain, re.I)
    if legacy_hcm and hcm_context and govap_context:
        ward = re.search(r'\b(?:phường|p\.?)\s*(\d{1,2})\b', plain, re.I)
        road = re.split(r'\s*[-–—]\s*', legacy_hcm['road'], maxsplit=1)[0].strip(' ,.-')
        if ward and road and len(road) >= 3:
            return f'Đường {road}, Phường {ward[1]}, Quận Gò Vấp, Thành phố Hồ Chí Minh'
    return None


_CARD_LEVELS = {
    'q': 'Quận',
    'h': 'Huyện',
    'tx': 'Thị xã',
    'tp': 'Thành phố',
    'p': 'Phường',
    'x': 'Xã',
    'tt': 'Thị trấn',
}
_CARD_LOCATION_RE = re.compile(
    r'(?<![\w.])(Q|H|TX|TP)\.\s*([^()·|\n]+?)\s*(?:\((P|X|TT)\.\s*([^)]+?)(?:\s+mới)?\))?\s*(?:Đăng|·|$)',
    re.IGNORECASE,
)
_TITLE_STREET_RE = re.compile(
    r'\b(đường|kiệt|hẻm|ngõ|ngách|phố)\s+((?:[^\s,;.|–-]+)(?:\s+[^\s,;.|–-]+){0,4})', re.IGNORECASE
)


def _title_street(title: str) -> str | None:
    """First street name in a title: capitalised words after a road word ("kiệt Hoàng Diệu" -> "Hoàng Diệu").
    Alley numbers ("ngõ 23") are skipped; numbered roads ("đường 3/2", "đường số 25") are kept."""
    for m in _TITLE_STREET_RE.finditer(title):
        keyword, words = m.group(1).casefold(), m.group(2).split()
        if words and words[0].casefold() == 'số' and keyword in {'đường', 'phố'} and len(words) > 1:
            words = ['số', words[1]]
        elif words and words[0][0].isdigit():
            if keyword not in {'đường', 'phố'}:
                continue
            words = words[:1]
        else:
            name = []
            for word in words:
                if not word[0].isupper():
                    break
                name.append(word)
            words = name
        if words:
            return ' '.join(words)
    return None


def _card_location_address(title: str, snippet: str) -> str | None:
    """Street from the title plus district/ward from a catalog card ("Q. Hải Châu (P. Hòa Cường mới)").

    Only names printed in the listing are used; without a house number this is a street-level reference."""
    card = _CARD_LOCATION_RE.search(snippet)
    street = _title_street(title)
    if not card or not street:
        return None
    parts = [f'Đường {street}']
    if card.group(3) and card.group(4):
        parts.append(f'{_CARD_LEVELS[card.group(3).lower()]} {card.group(4).strip()}')
    parts.append(f'{_CARD_LEVELS[card.group(1).lower()]} {card.group(2).strip()}')
    return ', '.join(parts)


def _fold_text(value: str) -> str:
    folded = unicodedata.normalize('NFD', value.casefold())
    return ''.join(char for char in folded if unicodedata.category(char) != 'Mn').replace('đ', 'd')


def _requested_area(query: str) -> str:
    area = extract_requested_area(query)
    if area:
        return area

    # Users often say “tìm nhà Bình Thạnh giá 3 tỷ” without a preposition.
    # Recognize a known HCMC district directly so filtering and map geocoding
    # still have an area constraint in those short search phrases.
    district_match = re.search(
        r'(?<!\w)(?:(?:quận|q\.?)\s*)?'
        r'(Bình Thạnh|Bình Tân|Gò Vấp|Tân Bình|Tân Phú|Phú Nhuận|Thủ Đức|'
        r'Bình Chánh|Hóc Môn|Củ Chi|Nhà Bè|Cần Giờ|Quận\s*1[0-2]|Quận\s*[1-9])'
        r'(?!\w)',
        query,
        re.IGNORECASE,
    )
    if district_match:
        return district_match.group(1).strip()
    return known_places_area(query)


_HCMC_DISTRICTS = {
    'binh thanh',
    'binh tan',
    'go vap',
    'tan binh',
    'tan phu',
    'phu nhuan',
    'thu duc',
    'quan 1',
    'quan 2',
    'quan 3',
    'quan 4',
    'quan 5',
    'quan 6',
    'quan 7',
    'quan 8',
    'quan 9',
    'quan 10',
    'quan 11',
    'quan 12',
    'binh chanh',
    'hoc mon',
    'cu chi',
    'nha be',
    'can gio',
}


def _contains_area(text: str, area: str) -> bool:
    return area_matches(text, area)


def _geocode_context(address: str, query: str) -> str:
    """Add the city when search snippets omit it, avoiding an ambiguous ward lookup."""
    folded = query.casefold()
    area = _requested_area(query)
    folded_area = _fold_text(area)
    if re.search(r'hồ\s*chí\s*minh|tp\.?\s*hcm|sài\s*gòn', folded):
        city = 'Thành phố Hồ Chí Minh'
    elif folded_area in _HCMC_DISTRICTS:
        city = 'Thành phố Hồ Chí Minh'
    elif area:
        city = area
    elif re.search(r'gò\s*vấp|thủ\s*đức|bình\s*tân|quận\s*[1-9]|quận\s*\d+', address.casefold()):
        city = 'Thành phố Hồ Chí Minh'
    else:
        city = ''
    if city and city.casefold() not in address.casefold():
        return f'{address}, {city}'
    return address


def _street_reference_query(address: str) -> str | None:
    city = re.search(r'\b(Hà Nội|Hồ Chí Minh|Đà Nẵng|Hải Phòng|Cần Thơ)\b', address, re.IGNORECASE)
    if not city:
        city = re.search(r'\b(?:tỉnh|thành phố)\s+([^,;|]+)', address, re.IGNORECASE)
    if not city:
        return None
    prefix = address[: city.start()]
    roads = list(re.finditer(r'\b(?:đường|phố)\s+([^,;|]+)', prefix, re.IGNORECASE))
    if not roads:
        return None
    street = roads[-1][1].strip()
    # Common unpunctuated district suffixes in public listing addresses.
    street = re.split(
        r'\s+(?:Tây Hồ|Ba Đình|Hoàn Kiếm|Thanh Xuân|Nam Từ Liêm|Bắc Từ Liêm)\b', street, flags=re.IGNORECASE
    )[0]
    if len(street) < 3 or len(street) > 70:
        return None
    return f'{street}, {city[1]}'


def _is_matching_street_reference(candidate: object, query: str) -> bool:
    """Accept a fallback geocoder result only when it names the requested road and city."""
    if not isinstance(candidate, dict):
        return False
    display_name = str(candidate.get('display_name') or '')
    requested = _street_reference_query(query)
    if requested is None and ',' in query:
        requested = query
    if not requested:
        return False
    street, city = requested.rsplit(',', 1)
    street = re.sub(r'^(?:đường|phố)\s+', '', street.strip(), flags=re.IGNORECASE)
    folded_display = _fold_text(display_name)
    folded_street = _fold_text(street)
    return bool(
        len(folded_street) >= 3
        and re.search(rf'(?<!\w){re.escape(folded_street)}(?!\w)', folded_display)
        and _contains_area(display_name, city.strip())
    )


class HousingWebSearch:
    def __init__(
        self,
        search_provider: WebSearchPort,
        geocoder: GeocoderPort,
        listing_enricher: ListingEnricherPort | None = None,
        fallback_geocoder: GeocoderPort | None = None,
        street_geocoder: GeocoderPort | None = None,
    ) -> None:
        self._search_provider = search_provider
        self._geocoder = geocoder
        self._listing_enricher = listing_enricher
        self._fallback_geocoder = fallback_geocoder
        self._street_geocoder = street_geocoder

    async def search(self, query: str, *, limit: int = 3) -> dict[str, object]:
        requested_type = _requested_property_type(query)
        area = _requested_area(query)
        area_text = area
        if _fold_text(area) in _HCMC_DISTRICTS and not _fold_text(area).startswith('quan '):
            area_text = f'quận {area}, Thành phố Hồ Chí Minh'
        constraints = _search_constraints(query)
        budget = constraints['price_target_vnd']
        budget_text = ''
        if isinstance(budget, int) and budget >= 1_000_000_000:
            lower = max(0, budget * 80 // 100)
            upper = budget + budget * 15 // 100
            budget_text = f', giá khoảng {lower / 1_000_000_000:g} đến {upper / 1_000_000_000:g} tỷ'
        ceiling = constraints['price_ceiling_vnd']
        if isinstance(ceiling, int):
            unit, scale = ('tỷ', 1_000_000_000) if ceiling >= 1_000_000_000 else ('triệu', 1_000_000)
            qualifier = 'dưới' if constraints['price_ceiling_strict'] else 'tối đa'
            budget_text = f', giá {qualifier} {ceiling / scale:g} {unit}'
        if isinstance(constraints['price_min_vnd'], int) and isinstance(constraints['price_max_vnd'], int):
            budget_text = (
                f', giá {constraints["price_min_vnd"] / 1_000_000_000:g}'
                f' đến {constraints["price_max_vnd"] / 1_000_000_000:g} tỷ'
            )
        if constraints['bedrooms']:
            budget_text += f', {constraints["bedrooms"]} phòng ngủ'
        # Search engines need the transaction and place first. Long prose with
        # "hoặc" and negative instructions was returning category/rental pages.
        search_type = 'căn hộ chung cư' if requested_type == 'apartment' else 'nhà riêng'
        provider_query = f'Bán {search_type} {area_text or query.strip()}{budget_text}'
        requested = max(1, min(limit, 10))
        # Search extra public results because irrelevant pages and listings without
        # usable locations are discarded before the UI chooses its three pins.
        results = await self._search_provider.search(provider_query, limit=min(requested * 3, 10))
        attempted_queries = [provider_query]
        raw_count = len(results)
        retrieval_errors = []
        property_results = [
            source
            for source in results
            if _is_residential_listing(source) and _matches_property_type(source, requested_type)
        ]

        def candidate_rank(source: dict[str, object]) -> tuple[bool, bool, bool]:
            text = f'{source.get("title") or ""} {source.get("snippet") or ""}'
            address = str(source.get('address') or '').strip() or _listing_address(text) or ''
            _, price_vnd, bedrooms, price_range = _listing_facts(text)
            matched = _criteria_match(constraints, price_vnd, bedrooms, price_range) == 'matched'
            return (
                _has_numbered_street_address(address),
                bool(_property_photo_urls(source.get('images'))),
                matched,
            )

        property_results.sort(key=candidate_rank, reverse=True)

        street_lookups = 0

        async def build_listing(index: int, source: dict[str, object]) -> dict[str, object]:
            nonlocal street_lookups
            result = dict(source)
            if self._listing_enricher:
                try:
                    details = await self._listing_enricher.enrich(result)
                    if details.get('url') and details['url'] != source.get('url'):
                        # Category facts/photos do not belong to a discovered
                        # child listing. Use the child page on its own.
                        result = {
                            'source_domain': source.get('source_domain'),
                            'search_rank': source.get('search_rank', index),
                        }
                    result.update(
                        {
                            key: value
                            for key, value in details.items()
                            if value is not None and value != [] and value != ''
                        }
                    )
                except Exception:
                    # A blocked or unavailable property page must not break web search.
                    pass
            title = str(result.get('title') or '')
            source_snippet = str(source.get('snippet') or '') if result.get('url') == source.get('url') else ''
            snippet = str(result.get('snippet') or source_snippet)
            fact_text = f'{title} {snippet} {source_snippet}'
            price_text, price_vnd, text_bedrooms, price_range = _listing_facts(fact_text)
            price_text = str(result.get('price_text') or price_text) if result.get('price_text') or price_text else None
            if isinstance(result.get('price_vnd'), int):
                price_vnd = result['price_vnd']
                if not result.get('price_text'):
                    # Catalog snippets start with the category headline ("giá 3 - 5 tỷ"); the page price wins.
                    price_text = _format_vnd(price_vnd)
                    price_range = None
            bedrooms = result.get('bedrooms')
            if not isinstance(bedrooms, int):
                bedrooms = text_bedrooms
            criteria_match = _criteria_match(constraints, price_vnd, bedrooms, price_range)
            coordinates = result.get('coordinates')
            address = (
                str(result.get('address') or '').strip()
                or _listing_address(f'{title} {snippet} {source_snippet}')
                or _card_location_address(title, f'{snippet} {source_snippet}')
                or ''
            )
            extracted_address = _listing_address(f'{title} {snippet} {source_snippet}')
            if (
                extracted_address
                and not _has_numbered_street_address(address)
                and (
                    _has_numbered_street_address(extracted_address)
                    or (_street_reference_query(extracted_address) and not _street_reference_query(address))
                )
            ):
                address = extracted_address
            requested_area = area
            location_evidence = listing_location_evidence(area, address, title, snippet, str(result.get('url') or ''))
            if location_evidence and result.get('context_source_url'):
                location_evidence['context_source_url'] = str(result['context_source_url'])
                if location_evidence['source_field'] == 'listing_text':
                    location_evidence['source_field'] = 'catalog_card'
            if (
                requested_area
                and isinstance(coordinates, dict)
                and coordinates.get('display_name')
                and not _contains_area(str(coordinates['display_name']), requested_area)
            ):
                coordinates = None
            should_geocode = (
                criteria_match == 'matched'
                and location_evidence is not None
                and _has_numbered_street_address(address)
                and bool(_property_photo_urls(result.get('images')))
                and (not isinstance(coordinates, dict) or coordinates.get('precision') != 'address')
            )
            if should_geocode:
                geocode_query = _geocode_context(address, query)

                async def matching_geocode(geo: GeocoderPort, query: str) -> dict[str, object] | None:
                    try:
                        candidate = await geo.geocode(query)
                    except Exception:
                        return None
                    if not isinstance(candidate, dict):
                        return None
                    if candidate.get('precision') != 'address':
                        return None
                    display_name = str(candidate.get('display_name') or '')
                    return candidate if not requested_area or _contains_area(display_name, requested_area) else None

                geocoded = await matching_geocode(self._geocoder, geocode_query)
                if geocoded is None and self._fallback_geocoder:
                    geocoded = await matching_geocode(self._fallback_geocoder, geocode_query)
                if geocoded is not None:
                    coordinates = geocoded
                    # A ward or street lookup is not a house-level address unless
                    # the listing itself supplied a numbered street address.
                    if not _has_numbered_street_address(address):
                        coordinates = {**geocoded, 'precision': 'approximate'}
                elif not isinstance(coordinates, dict) or coordinates.get('precision') != 'address':
                    coordinates = None
            if (
                coordinates is None
                and location_evidence is not None
                and self._street_geocoder
                and street_lookups < requested
            ):
                street_lookups += 1
                # A street reference is explicitly different from a house pin.
                # Never substitute a district/city centroid for a listing.
                street_query = _street_reference_query(_geocode_context(address, query))
                if street_query:
                    try:
                        reference = await self._street_geocoder.geocode(street_query)
                    except Exception:
                        reference = None
                    if reference is None and self._fallback_geocoder:
                        try:
                            reference = await self._fallback_geocoder.geocode(street_query)
                        except Exception:
                            reference = None
                    if (
                        isinstance(reference, dict)
                        and reference.get('precision') == 'street'
                        and (not requested_area or _contains_area(str(reference.get('display_name')), requested_area))
                    ):
                        coordinates = reference
                    elif self._fallback_geocoder and _is_matching_street_reference(reference, street_query):
                        # Photon can find named roads that are missing from OSM's
                        # Nominatim index. The source already verifies the listing
                        # area; road and city must still match before we show this
                        # point, and it remains explicitly street-level.
                        coordinates = {**reference, 'precision': 'street'}
            return {
                'id': f'web-{index}',
                **result,
                'title': title,
                'snippet': snippet,
                'address': address or None,
                'price_text': price_text,
                'price_vnd': price_vnd,
                'bedrooms': bedrooms,
                'criteria_match': criteria_match or 'mismatch',
                'coordinates': coordinates,
                'images': _property_photo_urls(result.get('images')),
                'location_evidence': location_evidence,
            }

        # All ten candidates remain available to the map; the UI highlights
        # only its top three. Keep enrichment bounded to ten provider results.
        candidates = property_results[:10]
        listings = await asyncio.gather(
            *(build_listing(index, result) for index, result in enumerate(candidates, start=1))
        )
        if area and not any(
            item['location_evidence'] and item['images'] and item['criteria_match'] == 'matched' for item in listings
        ):
            # Broaden discovery once, while retaining the full requested scope
            # in evidence filtering. Province results never bypass ward checks.
            parts = location_parts(area)
            discovery_area = re.split(r'[,;]', area)[-1].strip()
            discovery_area = re.sub(r'^(?:tỉnh|tinh|thành phố|thanh pho|tp\.?)\s+', '', discovery_area, flags=re.I)
            if len(location_parts(discovery_area)) > 1:
                discovery_area = parts[-1]
            # Budgets are filtered locally. Price phrases in the query make the allowlisted search return
            # nothing for smaller cities (Nha Trang, Hải Phòng), so the broader pass searches without them.
            fallback_query = f'Bán {search_type} {discovery_area}'
            if discovery_area and normalize_location(fallback_query) != normalize_location(provider_query):
                attempted_queries.append(fallback_query)
                try:
                    additional = await self._search_provider.search(fallback_query, limit=10)
                    raw_count += len(additional)
                    seen = {str(item.get('url')) for item in candidates}
                    additional = [
                        item
                        for item in additional
                        if str(item.get('url')) not in seen
                        and _is_residential_listing(item)
                        and _matches_property_type(item, requested_type)
                    ][:10]
                    candidates.extend(additional)
                    listings.extend(
                        await asyncio.gather(
                            *(
                                build_listing(index, item)
                                for index, item in enumerate(additional, start=len(listings) + 1)
                            )
                        )
                    )
                except (SearchUnavailable, SearchNotConfigured) as exc:
                    retrieval_errors.append(type(exc).__name__)
        usable = sum(
            bool(item['location_evidence'] and item['images'] and item['criteria_match'] == 'matched')
            for item in listings
        )
        reader = getattr(self._search_provider, 'category_listings', None)
        if area and usable < requested and reader is not None:
            # The search index can hold no card text for a province while the portal's own category page
            # lists many houses (Lạng Sơn). Read that page once and apply the same checks to its cards.
            attempted_queries.append(f'danh mục: {area}')
            try:
                category = await reader(
                    area,
                    requested_type,
                    limit=20,
                    price_vnd=budget if isinstance(budget, int) else ceiling if isinstance(ceiling, int) else None,
                )
            except (SearchUnavailable, SearchNotConfigured) as exc:
                retrieval_errors.append(type(exc).__name__)
                category = []
            raw_count += len(category)
            seen = {str(item.get('url')) for item in listings}
            category = [
                item
                for item in category
                if str(item.get('url')) not in seen
                and _is_residential_listing(item)
                and _matches_property_type(item, requested_type)
            ]
            listings.extend(
                await asyncio.gather(
                    *(build_listing(index, item) for index, item in enumerate(category, start=len(listings) + 1))
                )
            )
        excluded = {
            'location_unconfirmed': sum(item['location_evidence'] is None for item in listings),
            'criteria_mismatch': sum(item['criteria_match'] != 'matched' for item in listings),
            'missing_photos': sum(not item['images'] for item in listings),
        }
        listings = [
            item
            for item in listings
            if item['criteria_match'] == 'matched'
            and item['location_evidence'] is not None
            and bool(_property_photo_urls(item.get('images')))
        ]
        listings = [
            item for item in listings if _is_residential_listing(item) and _matches_property_type(item, requested_type)
        ]
        listings.sort(key=lambda item: not isinstance(item.get('coordinates'), dict))
        listings = list({str(item['url']): item for item in listings}.values())[:requested]
        map_center = next(
            (item['coordinates'] for item in listings if isinstance(item.get('coordinates'), dict)),
            None,
        )
        needs_area_center = any(
            not isinstance(item.get('coordinates'), dict)
            or item['coordinates'].get('precision') not in {'address', 'street'}
            for item in listings
        )
        area_center = None
        if needs_area_center and area:
            try:
                area_point = await self._geocoder.geocode(f'{area}, Việt Nam')
                if isinstance(area_point, dict) and area_point.get('display_name'):
                    if _contains_area(str(area_point['display_name']), area):
                        area_center = {**area_point, 'precision': 'approximate'}
            except Exception:
                area_center = None
        if map_center is None:
            map_center = area_center
        return {
            'query': query.strip(),
            'source': 'gemini_google_search_grounding',
            'fallback_status': 'pending',
            'fallback_message': 'Dữ liệu căn nội bộ công ty đang pending, chưa được dùng làm fallback.',
            'total_found': len(listings),
            'fetched_at': datetime.now(UTC),
            'results': listings,
            'retrieval': {
                'requested_area': area,
                'provider_query': provider_query,
                'candidate_count': len(candidates),
                'raw_count': raw_count,
                'returned_count': len(listings),
                'excluded_counts': excluded,
                'attempted_queries': attempted_queries,
                'retrieval_errors': retrieval_errors,
                'requested_property_type': requested_type,
                'criteria': constraints,
                'map_center': map_center,
                'area_center': area_center,
            },
        }


__all__ = ['HousingWebSearch', 'SearchNotConfigured', 'SearchUnavailable']
