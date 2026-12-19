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
                'snippet': ((scope.group(1) + '. ') if scope else '') + link.group(1).strip(),
                'source_domain': 'batdongsan.com.vn',
                'context_source_url': page_url,
                'images': photos[:8],
            }
        )
    return cards
