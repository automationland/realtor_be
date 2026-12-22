"""Read individual listing cards without mixing photos between properties."""

import re
from urllib.parse import urlsplit, urlunsplit

from app.infrastructure.search.listing_page import _ALLOWED_DOMAINS, _https_url


def is_listing_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host = (parts.hostname or '').lower().removeprefix('www.')
        return (
            parts.scheme == 'https'
            and not parts.username
            and not parts.password
            and parts.port in (None, 443)
            and host in _ALLOWED_DOMAINS
            and bool(re.search(r'(?:/\d{6,}/?$|[-/]\d{6,}(?:\.html)?$|(?:pr|es)\d{6,}$)', parts.path))
        )
    except ValueError:
        return False


def original_photo(url: str) -> str:
    """Use the same photo's original, rather than the portal's tiny crop."""
    parts = urlsplit(url)
    if (parts.hostname or '').lower() in {'file4.batdongsan.com.vn', 'file3.batdongsan.com.vn'}:
        path = re.sub(r'^/(?:crop|resize)/\d+x\d+/', '/', parts.path)
        return urlunsplit(parts._replace(path=path))
    return url


_INLINE_CARD_RE = re.compile(
    r'\[!\[[^\]]*\]\((https://file\d\.batdongsan\.com\.vn/[^\s)]+)\)\s*\d*\s*(?:!\[[^\]]*\]\([^\s)]+\)\s*)*###\s+([^\]]+?)\]'
    r'\((https://batdongsan\.com\.vn/[^\s)]+)(?:\s+"[^"]*")?\)'
)
_CARD_FACTS_RE = re.compile(r'^(.+?)\s+((?:\d+(?:[.,]\d+)?\s*(?:tỷ|triệu)|(?:Giá\s+)?thỏa thuận)\s*·.*)$', re.I | re.S)


def inline_listing_cards(markdown: str, page_url: str) -> list[dict[str, object]]:
    """Parse a category page whose cards are one link each: photo, ``### title``, price · area, place.

    This is how Tavily Extract returns batdongsan.com.vn category pages. Only the card's own photo is used.
    """
    if (urlsplit(page_url).hostname or '').lower().removeprefix('www.') != 'batdongsan.com.vn':
        return []
    scope = re.search(r'^#\s+([^\n]+)', markdown, re.MULTILINE)
    scope_text = _without_price_band(scope.group(1)) if scope else ''
    cards: list[dict[str, object]] = []
    seen: set[str] = set()
    for photo_url, text, url in _INLINE_CARD_RE.findall(markdown):
        if not is_listing_url(url) or url in seen:
            continue
        text = ' '.join(text.split())
        parts = _CARD_FACTS_RE.match(text)
        title, facts = (parts.group(1), parts.group(2)) if parts else (text, '')
        photo = _https_url(photo_url, page_url)
        if not photo:
            continue
        seen.add(url)
        cards.append(
            {
                'title': title.strip(' -'),
                'url': url,
                'snippet': '. '.join(part for part in (scope_text, facts) if part),
                'source_domain': 'batdongsan.com.vn',
                'context_source_url': page_url,
                'images': [original_photo(photo)],
            }
        )
        if len(cards) >= 20:
            break
    return cards


def _without_price_band(headline: str) -> str:
    return re.sub(
        r'\s*(?:giá\s+)?(?:từ\s+)?\d+(?:[.,]\d+)?\s*(?:tỷ|triệu)?\s*(?:-|–|đến)\s*\d+(?:[.,]\d+)?\s*(?:tỷ|triệu)',
        '',
        headline,
        flags=re.I,
    ).strip()


def listing_cards(markdown: str, page_url: str) -> list[dict[str, object]]:
    """Parse the portal's link -> heading -> photos layout, bounded per card.

    Only this known layout is supported. A flat list of page/query images can
    contain other houses, agents and ads and must never fill a listing gallery.
    """
    if (urlsplit(page_url).hostname or '').lower().removeprefix('www.') != 'batdongsan.com.vn':
        return []
    links = [
        match
        for match in re.finditer(r'(?<!!)\[([^\]\n]+)\]\((https://[^\s)]+)\)', markdown)
        if is_listing_url(match.group(2)) and urlsplit(match.group(2)).hostname == urlsplit(page_url).hostname
    ]
    scope = re.search(r'^#\s+([^\n]+)', markdown, re.MULTILINE)
    # The page headline names the area ("Mua Bán nhà riêng Hà Nội giá 3 - 5 tỷ"). Keep the area as location
    # evidence, but drop the category price band so it is not read as every card's price.
    scope_text = _without_price_band(scope.group(1)) if scope else ''
    cards: list[dict[str, object]] = []
    for index, link in enumerate(links[:20]):
        end = links[index + 1].start() if index + 1 < len(links) else len(markdown)
        block = markdown[link.end() : end]
        heading = re.search(r'^###\s+([^\n]+)', block, re.MULTILINE)
        if not heading:
            continue
        gallery = re.match(r'\s*((?:!\[[^\]]*\]\(https://[^\s)]+\)\s*)+)', block[heading.end() :])
        if not gallery:
            continue
        photos: list[str] = []
        for caption, value in re.findall(r'!\[([^\]]*)\]\((https://[^\s)]+)\)', gallery.group(1)):
            # Empty captions are agent avatars in this layout.
            if not caption.strip():
                continue
            photo = _https_url(value, page_url)
            if photo:
                photo = original_photo(photo)
                if photo not in photos:
                    photos.append(photo)
        if not photos:
            continue
        cards.append(
            {
                'title': heading.group(1).strip(),
                'url': link.group(2),
                'snippet': ((scope_text + '. ') if scope_text else '') + link.group(1).strip(),
                'source_domain': 'batdongsan.com.vn',
                'context_source_url': page_url,
                'images': photos[:8],
            }
        )
    return cards
