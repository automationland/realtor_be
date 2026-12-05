"""Extract public listing details from a small allowlist of property pages."""

import json
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx


_ALLOWED_DOMAINS = (
    'alonhadat.com.vn',
    'bannhabinhtan.com.vn',
    'batdongsan.com.vn',
    'chotot.com',
    'homedy.com',
    'moso.vn',
    'nhadat24h.net',
    'nhatot.com',
    'rever.vn',
    'thuviennhadat.vn',
)
_GOOGLE_REDIRECT_HOSTS = {'vertexaisearch.cloud.google.com'}
_MAX_HTML_BYTES = 768_000
_MAX_REDIRECTS = 5


def _host_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f'.{domain}')


def _is_allowed_source(host: str, expected_domain: str) -> bool:
    return any(
        _host_matches(expected_domain, allowed) and _host_matches(host, allowed)
        for allowed in _ALLOWED_DOMAINS
    )


def _https_url(value: object, base_url: str) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    url = urljoin(base_url, value.strip())
    parts = urlsplit(url)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
        return None
    if parts.port not in (None, 443):
        return None
    return url


def _as_number(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        match = re.search(r'\d+(?:[.,]\d+)?', value)
        if match:
            try:
                return float(match.group(0).replace(',', '.'))
            except ValueError:
                return None
    return None


class _ListingMetadataParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.json_ld: list[str] = []
        self._reading_json_ld = False
        self._script_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {key.lower(): value for key, value in attrs if value is not None}
        if tag.lower() == 'meta':
            key = (values.get('property') or values.get('name') or values.get('itemprop') or '').lower()
            content = values.get('content', '').strip()
            if key and content and key not in self.meta:
                self.meta[key] = content
        elif tag.lower() == 'script' and 'application/ld+json' in values.get('type', '').lower():
            self._reading_json_ld = True
            self._script_parts = []

    def handle_data(self, data: str) -> None:
        if self._reading_json_ld and sum(map(len, self._script_parts)) < 256_000:
            self._script_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == 'script' and self._reading_json_ld:
            self.json_ld.append(''.join(self._script_parts))
            self._script_parts = []
            self._reading_json_ld = False


def _walk_dicts(value: object):
    stack = [value]
    visited = 0
    while stack and visited < 5000:
        current = stack.pop()
        visited += 1
        if isinstance(current, dict):
            yield current
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current)


def _text_value(value: object) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()[:1200]
    if isinstance(value, dict):
        return _text_value(value.get('name') or value.get('streetAddress') or value.get('value'))
    return None


def _address_value(value: object) -> str | None:
    if isinstance(value, str):
        return value.strip()[:500] or None
    if not isinstance(value, dict):
        return None
    fields = (
        value.get('streetAddress'), value.get('addressLocality'), value.get('addressDistrict'),
        value.get('addressRegion'), value.get('postalCode'), value.get('addressCountry'),
    )
    parts = [str(item).strip() for item in fields if isinstance(item, (str, int)) and str(item).strip()]
    return ', '.join(dict.fromkeys(parts))[:500] or None


def _parse_page(html: str, page_url: str, original_title: str) -> dict[str, object]:
    parser = _ListingMetadataParser()
    parser.feed(html)
    parsed_json: list[object] = []
    for raw_json in parser.json_ld:
        try:
            parsed_json.append(json.loads(raw_json))
        except (ValueError, TypeError, RecursionError):
            continue

    nodes = [node for payload in parsed_json for node in _walk_dicts(payload)]
    meta = parser.meta
    title = meta.get('og:title') or meta.get('twitter:title')
    description = meta.get('og:description') or meta.get('description') or meta.get('twitter:description')
    address = None
    area_sqm = None
    bedrooms = None
    bathrooms = None
    property_type = None
    price_text = None
    price_vnd = None
    geo = None
    images: list[str] = []

    for node in nodes:
        if not title:
            title = _text_value(node.get('name') or node.get('headline'))
        if not description:
            description = _text_value(node.get('description'))
        if not address:
            address = _address_value(node.get('address'))
        if area_sqm is None:
            floor_size = node.get('floorSize') or node.get('floorSizeValue')
            size_value = _as_number(floor_size.get('value') if isinstance(floor_size, dict) else floor_size)
            unit = str(floor_size.get('unitText', '') if isinstance(floor_size, dict) else '').lower()
            if size_value is not None:
                area_sqm = size_value * (0.092903 if 'ft' in unit else 1)
        if bedrooms is None:
            bedrooms = _as_number(node.get('numberOfBedrooms') or node.get('numberOfRooms'))
        if bathrooms is None:
            bathrooms = _as_number(node.get('numberOfBathroomsTotal') or node.get('numberOfBathrooms'))
        if not property_type:
            types = node.get('@type')
            type_list = types if isinstance(types, list) else [types]
            if any(item in {'Apartment', 'House', 'SingleFamilyResidence', 'Residence'} for item in type_list):
                property_type = {
                    'Apartment': 'Căn hộ',
                    'House': 'Nhà ở',
                    'SingleFamilyResidence': 'Nhà riêng',
                    'Residence': 'Nhà ở',
                }.get(next(item for item in type_list if item in {
                    'Apartment', 'House', 'SingleFamilyResidence', 'Residence'
                }))
        if not price_text:
            offers = node.get('offers')
            offer_list = offers if isinstance(offers, list) else [offers]
            for offer in offer_list:
                if isinstance(offer, dict) and offer.get('price'):
                    price_value = _as_number(offer.get('price'))
                    currency = str(offer.get('priceCurrency') or '').upper()
                    if price_value is not None and price_value >= 1_000_000 and currency in {'VND', 'VNĐ'}:
                        price_vnd = int(price_value)
                        if price_vnd >= 1_000_000_000:
                            price_text = f'{price_vnd / 1_000_000_000:g} tỷ'
                        else:
                            price_text = f'{price_vnd / 1_000_000:g} triệu'
                        break
        if not geo and isinstance(node.get('geo'), dict):
            geo = node['geo']
        raw_images = node.get('image')
        image_list = raw_images if isinstance(raw_images, list) else [raw_images]
        for image in image_list:
            candidate = image.get('url') or image.get('contentUrl') if isinstance(image, dict) else image
            safe = _https_url(candidate, page_url)
            if safe and safe not in images:
                images.append(safe)

    for key in ('og:image', 'twitter:image'):
        safe = _https_url(meta.get(key), page_url)
        if safe and safe not in images:
            images.append(safe)

    title = title.strip()[:500] if title else original_title
    details: dict[str, object] = {
        'title': title,
        'snippet': description[:1200] if description else '',
        'address': address,
        'area_sqm': round(area_sqm, 1) if area_sqm is not None and 0 < area_sqm < 100_000 else None,
        'bedrooms': int(bedrooms) if bedrooms is not None and 0 <= bedrooms <= 30 else None,
        'bathrooms': int(bathrooms) if bathrooms is not None and 0 <= bathrooms <= 30 else None,
        'property_type': property_type,
        'price_text': price_text,
        'price_vnd': price_vnd,
        'images': images[:8],
        'url': page_url,
    }
    geo_street_address = ''
    if geo:
        lat = _as_number(geo.get('latitude') or geo.get('lat'))
        lon = _as_number(geo.get('longitude') or geo.get('lon'))
        if lat is not None and lon is not None and -90 <= lat <= 90 and -180 <= lon <= 180:
            for item in nodes:
                address_object = item.get('address')
                if isinstance(address_object, dict) and address_object.get('streetAddress'):
                    geo_street_address = str(address_object['streetAddress'])
                    break
            details['coordinates'] = {
                'lat': lat,
                'lon': lon,
                'precision': 'address' if re.search(r'\d', geo_street_address) else 'approximate',
                'display_name': address or title,
            }
    return details


class ListingPageEnricher:
    """Fetch metadata only from known property sites and bounded HTTPS redirects."""

    async def enrich(self, listing: dict[str, object]) -> dict[str, object]:
        domain = str(listing.get('source_domain') or '').lower().removeprefix('www.')
        url = listing.get('url')
        if not isinstance(url, str) or not any(_host_matches(domain, allowed) for allowed in _ALLOWED_DOMAINS):
            return {}

        headers = {
            'User-Agent': 'Mozilla/5.0 (compatible; RealtorAI-ListingPreview/1.0)',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'vi,en;q=0.8',
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(4.5, connect=2.0), headers=headers) as client:
                current_url = url
                for _ in range(_MAX_REDIRECTS + 1):
                    parts = urlsplit(current_url)
                    host = (parts.hostname or '').lower()
                    if parts.scheme != 'https' or parts.username or parts.password or parts.port not in (None, 443):
                        return {}
                    if host not in _GOOGLE_REDIRECT_HOSTS and not _is_allowed_source(host, domain):
                        return {}
                    async with client.stream('GET', current_url, follow_redirects=False) as response:
                        if response.status_code in {301, 302, 303, 307, 308}:
                            location = response.headers.get('location')
                            if not location:
                                return {}
                            current_url = urljoin(current_url, location)
                            continue
                        if response.status_code != 200 or 'html' not in response.headers.get('content-type', '').lower():
                            return {}
                        content_length = response.headers.get('content-length')
                        if content_length and int(content_length) > _MAX_HTML_BYTES:
                            return {}
                        chunks: list[bytes] = []
                        byte_count = 0
                        async for chunk in response.aiter_bytes():
                            byte_count += len(chunk)
                            if byte_count > _MAX_HTML_BYTES:
                                return {}
                            chunks.append(chunk)
                        html = b''.join(chunks).decode(response.encoding or 'utf-8', errors='replace')
                        page_url = str(response.url)
                        return _parse_page(html, page_url, str(listing.get('title') or ''))
        except (httpx.HTTPError, UnicodeError, ValueError):
            return {}
        return {}


listing_page_enricher = ListingPageEnricher()
