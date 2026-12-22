"""Source-text location matching; never infers administrative renamings or coordinates."""

import re
import unicodedata

LEVELS = r'thi tran|thi xa|thanh pho|phuong|huyen|quan|tinh|xa'


def normalize_location(value: str) -> str:
    value = ''.join(
        c for c in unicodedata.normalize('NFD', value.casefold()) if unicodedata.category(c) != 'Mn'
    ).replace('đ', 'd')
    value = re.sub(r'(?<!\w)(?:tp\.?\s*hcm|tphcm|hcm|sai gon)(?!\w)', 'ho chi minh', value)
    value = re.sub(r'(?<!\w)hn(?!\w)', 'ha noi', value)
    for short, full in [
        ('tp', 'thanh pho'),
        ('tx', 'thi xa'),
        ('tt', 'thi tran'),
        ('q', 'quan'),
        ('p', 'phuong'),
        ('h', 'huyen'),
        ('x', 'xa'),
    ]:
        value = re.sub(rf'(?<!\w){short}\.\s*', full + ' ', value)
    value = re.sub(r'(?<!\w)(q|p)(?=\d)', lambda m: 'quan ' if m[1] == 'q' else 'phuong ', value)
    return re.sub(r'\s+', ' ', value).strip()


def location_parts(area: str) -> list[str]:
    # Parse labels before accent folding: Phương in the name Phương Liệt is
    # different from the administrative label phường and must never be dropped.
    raw_levels = (
        r'thị trấn|thi tran|thị xã|thi xa|thành phố|thanh pho|phường|phuong|huyện|huyen|quận|quan|tỉnh|tinh|xã|xa'
    )
    mid_levels = r'thị trấn|thị xã|thành phố|phường|huyện|quận|tỉnh|xã|thi tran|thi xa|thanh pho|tinh'
    area = re.sub(rf'(?<=\S)\s+(?=(?:{mid_levels})\s+)', ', ', area, flags=re.I)
    area = re.sub(
        r'(?<=\S)\s+(Hà Nội|Ha Noi|Hồ Chí Minh|Ho Chi Minh|Đà Nẵng|Da Nang|Hải Phòng|Hai Phong|Cần Thơ|Can Tho)$',
        r', \1',
        area,
        flags=re.I,
    )
    parts = []
    for chunk in re.split(r'[,;|]', area):
        chunk = chunk.strip(' .')
        if not chunk:
            continue
        labelled = re.match(rf'^({raw_levels}|tp\.|tx\.|tt\.|q\.|p\.|h\.|x\.)\s+(.+)', chunk, re.I)
        if labelled:
            level, name = labelled.groups()
            ambiguous_name = level in {'Quan', 'Phuong', 'Xa'}
            if not ambiguous_name:
                chunk = f'{normalize_location(level)} {name}' if re.fullmatch(r'\d+[a-z]?', name, re.I) else name
        parts.append(normalize_location(chunk))
    return list(dict.fromkeys(parts))


def area_matches(text: str, area: str) -> bool:
    text = re.sub(r'[,;|()]+', ' ', normalize_location(text))
    text = re.sub(r'\s+', ' ', text)
    return all(re.search(rf'(?<!\w){re.escape(part)}(?!\w)', text) for part in location_parts(area))


def extract_requested_area(query: str) -> str:
    match = re.search(r'(?<!\w)(?:tại|tai|ở|o|khu vực|khu vuc)\s+(.+)', query, re.IGNORECASE)
    if match:
        area = match[1]
    else:
        match = re.search(
            r'(?<!\w)(?:thị trấn|thi tran|thị xã|thi xa|thành phố|thanh pho|phường|phuong|'
            r'huyện|huyen|quận|quan|tỉnh|tinh|xã|xa|tp\.|q\.|p\.)\s*\S.*',
            query,
            re.IGNORECASE,
        )
        area = match[0] if match else ''
        if not area:
            named = re.sub(r'^.*?(?:tìm|tim|mua|bán|ban)\s+(?:nhà|nha|căn hộ|can ho)\s+', '', query, flags=re.I)
            if named != query and not re.match(r'(?:phù hợp|phu hop|gần|gan|\d)', named, re.I):
                area = named
    area = re.split(
        r'\s*,?\s*\b(?:việt nam|viet nam|ngân sách|ngan sach|giá|gia|dưới|duoi|trên|tren|'
        r'tầm|tam|khoảng|khoang|yêu cầu|tiêu chí|tieu chi|ưu tiên|uu tien|'
        r'\d{1,2}\s*(?:phòng\s*ngủ|pn)\b|phòng\s*ngủ|pn\b)',
        area,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return area.strip(' ,;.!?')[:240]


def listing_location_evidence(area: str, address: str, title: str, snippet: str, url: str) -> dict | None:
    parts = location_parts(area)
    if not parts:
        return {
            'requested_area': area,
            'matched_parts': [],
            'source_field': 'unspecified',
            'evidence_text': '',
            'source_url': url,
        }

    def direct(text: str) -> bool:
        folded = normalize_location(text)
        return area_matches(text, area) and not any(
            re.search(rf'\b(?:gan|cach|giap|sat|lien ke)\b[^,;.!]{{0,35}}(?<!\w){re.escape(part)}(?!\w)', folded)
            for part in parts
        )

    # A specific address wins over incidental mentions of other places in sales copy.
    normalized_address = normalize_location(address)
    normalized_area = normalize_location(area)
    for level in ('phuong', 'xa', 'quan', 'huyen', 'thi tran', 'thi xa'):
        requested = re.search(rf'\b{level}\s+([^,;]+)', normalized_area)
        supplied = re.search(rf'\b{level}\s+([^,;]+)', normalized_address)
        requested_name = (
            re.sub(r'\s+(ha noi|ho chi minh|da nang|hai phong|can tho)$', '', requested[1]) if requested else ''
        )
        if requested and supplied and not re.search(rf'(?<!\w){re.escape(requested_name)}(?!\w)', supplied[1]):
            return None
    if len(parts) > 1:
        last_address_part = normalized_address.split(',')[-1].strip()
        explicit_parent = re.search(r'\b(?:tinh|thanh pho)\s+', last_address_part) or last_address_part in {
            'ha noi',
            'ho chi minh',
            'da nang',
            'hai phong',
            'can tho',
        }
        if explicit_parent and not any(area_matches(last_address_part, part) for part in parts):
            return None
    candidates = [('address', address), ('title', title), ('title_address', f'{title}, {address}')]
    candidates += [('listing_text', sentence) for sentence in re.split(r'[;!\n]', snippet)]
    for field, text in candidates:
        if text and direct(text):
            return {
                'requested_area': area,
                'matched_parts': parts,
                'source_field': field,
                'evidence_text': text[:1200],
                'source_url': url,
            }
    return None


# Provinces and well-known cities, so short searches such as "Nhà Đà Nẵng tầm 4 tỷ" keep their area without
# a preposition. Only names the user typed are returned; nothing is inferred or renamed.
KNOWN_PLACES = (
    'Hồ Chí Minh',
    'Hà Nội',
    'Đà Nẵng',
    'Hải Phòng',
    'Cần Thơ',
    'Huế',
    'Thừa Thiên Huế',
    'An Giang',
    'Bà Rịa Vũng Tàu',
    'Vũng Tàu',
    'Bà Rịa',
    'Bạc Liêu',
    'Bắc Giang',
    'Bắc Kạn',
    'Bắc Ninh',
    'Bến Tre',
    'Bình Dương',
    'Bình Định',
    'Bình Phước',
    'Bình Thuận',
    'Cà Mau',
    'Cao Bằng',
    'Đắk Lắk',
    'Đắk Nông',
    'Điện Biên',
    'Đồng Nai',
    'Đồng Tháp',
    'Gia Lai',
    'Hà Giang',
    'Hà Nam',
    'Hà Tĩnh',
    'Hải Dương',
    'Hậu Giang',
    'Hòa Bình',
    'Hưng Yên',
    'Khánh Hòa',
    'Kiên Giang',
    'Kon Tum',
    'Lai Châu',
    'Lâm Đồng',
    'Lạng Sơn',
    'Lào Cai',
    'Long An',
    'Nam Định',
    'Nghệ An',
    'Ninh Bình',
    'Ninh Thuận',
    'Phú Thọ',
    'Phú Yên',
    'Quảng Bình',
    'Quảng Nam',
    'Quảng Ngãi',
    'Quảng Ninh',
    'Quảng Trị',
    'Sóc Trăng',
    'Sơn La',
    'Tây Ninh',
    'Thái Bình',
    'Thái Nguyên',
    'Thanh Hóa',
    'Tiền Giang',
    'Trà Vinh',
    'Tuyên Quang',
    'Vĩnh Long',
    'Vĩnh Phúc',
    'Yên Bái',
    'Thủ Dầu Một',
    'Dĩ An',
    'Thuận An',
    'Biên Hòa',
    'Long Thành',
    'Nha Trang',
    'Cam Ranh',
    'Đà Lạt',
    'Bảo Lộc',
    'Buôn Ma Thuột',
    'Pleiku',
    'Quy Nhơn',
    'Tuy Hòa',
    'Phan Thiết',
    'Phan Rang',
    'Rạch Giá',
    'Phú Quốc',
    'Long Xuyên',
    'Châu Đốc',
    'Mỹ Tho',
    'Hạ Long',
    'Móng Cái',
    'Vinh',
    'Đồng Hới',
    'Hội An',
    'Tam Kỳ',
    'Sầm Sơn',
    'Việt Trì',
    'Bắc Ninh',
    'Từ Sơn',
)


def known_places_area(query: str) -> str:
    """Comma-join the known places named in `query`, in the order they appear (longest name wins)."""
    folded = normalize_location(query)
    hits = []
    for name in sorted(set(KNOWN_PLACES), key=len, reverse=True):
        key = normalize_location(name)
        for m in re.finditer(rf'(?<!\w){re.escape(key)}(?!\w)', folded):
            if not any(m.start() < end and start < m.end() for start, end, _ in hits):
                hits.append((m.start(), m.end(), name))
    return ', '.join(name for _, _, name in sorted(hits))
