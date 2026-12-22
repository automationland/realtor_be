import asyncio
import re
import unicodedata

from app.application.housing.web_search import SearchNotConfigured, SearchUnavailable
from app.infrastructure.config import get_settings
from app.infrastructure.search.listing_cards import inline_listing_cards, is_listing_url, listing_cards
from app.infrastructure.search.listing_page import _ALLOWED_DOMAINS, listing_page_enricher
from app.infrastructure.websearch.tavily import TavilySearch


class TavilyListingSearch:
    name = 'tavily'

    async def search(self, query: str, *, limit: int) -> list[dict[str, object]]:
        key = get_settings().tavily_api_key
        if not key:
            raise SearchNotConfigured('Thiếu TAVILY_API_KEY.')
        try:
            client = TavilySearch(
                key,
                timeout=18.0,
                include_domains=_ALLOWED_DOMAINS,
                search_depth='advanced',
                include_raw_content=True,
            )
            hits = await asyncio.to_thread(client.search, query, max(limit, 1))
        except Exception as exc:
            raise SearchUnavailable('Tavily không trả kết quả; thử lại sau.') from exc
        results = []
        for hit in hits:
            if is_listing_url(hit.url):
                results.append(
                    {
                        'title': hit.title,
                        'url': hit.url,
                        'snippet': hit.snippet,
                        'source_domain': hit.domain,
                        # A detail page's image list may include recommended
                        # houses. Its own metadata/gallery is read by the enricher.
                        'images': [],
                    }
                )
            else:
                results.extend(listing_cards(hit.raw_content, hit.url))
        if not results:
            # Narrow-area search often returns only category pages without card
            # markdown. Follow at most two allowlisted pages to individual URLs.
            categories = [
                hit
                for hit in hits
                if not is_listing_url(hit.url) and not re.search(r'cho thuê|cho thue', hit.title, re.I)
            ][:2]
            details = await asyncio.gather(
                *(
                    listing_page_enricher.enrich(
                        {
                            'url': hit.url,
                            'title': hit.title,
                            'source_domain': hit.domain,
                            '_category': True,
                        }
                    )
                    for hit in categories
                )
            )
            for hit, detail in zip(categories, details, strict=True):
                if detail.get('url') != hit.url and is_listing_url(str(detail.get('url') or '')):
                    results.append({**detail, 'source_domain': hit.domain})
        unique = {str(row['url']): row for row in results}
        return [
            {
                **row,
                'search_rank': index + 1,
            }
            for index, row in enumerate(list(unique.values())[:limit])
        ]

    async def category_listings(
        self, area: str, property_type: str | None, *, limit: int, price_vnd: int | None = None
    ) -> list[dict[str, object]]:
        """Cards from the province's sale category page, read through Tavily Extract.

        The search index often has no card text for smaller provinces, and the portal refuses direct
        fetches, so the page is fetched by Tavily and parsed here. One page, at most ``limit`` cards."""
        key = get_settings().tavily_api_key
        slug = _province_slug(area)
        if not key or not slug:
            return []
        path = 'ban-can-ho-chung-cu' if property_type == 'apartment' else 'ban-nha-rieng'
        base = f'https://batdongsan.com.vn/{path}-{slug}'
        # The portal's price-band page lists houses near the budget; the plain page holds the newest ones.
        band = _price_band(price_vnd)
        urls = ([f'{base}/{band}'] if band else []) + [f'{base}?page=1']
        try:
            pages = await asyncio.to_thread(TavilySearch(key, timeout=40.0).extract, urls)
        except Exception as exc:
            raise SearchUnavailable('Tavily không đọc được trang danh mục; thử lại sau.') from exc
        cards = {}
        for url in urls:
            for card in inline_listing_cards(pages.get(url, ''), url.split('?')[0]):
                cards.setdefault(str(card['url']), card)
        return [{**card, 'search_rank': index + 1} for index, card in enumerate(list(cards.values())[:limit])]


# batdongsan.com.vn price-band pages, in billion VND.
_PRICE_BANDS = ((1, 2), (2, 3), (3, 5), (5, 7), (7, 10), (10, 20), (20, 30), (30, 40), (40, 60))


def _price_band(price_vnd: int | None) -> str:
    if not price_vnd:
        return ''
    billions = price_vnd / 1_000_000_000
    for low, high in _PRICE_BANDS:
        if low <= billions < high:
            return f'gia-tu-{low}-ty-den-{high}-ty'
    return ''


# Province names whose batdongsan.com.vn slug is not their plain spelling.
_SLUG_ALIASES = {'ho chi minh': 'tp-hcm', 'tp hcm': 'tp-hcm', 'sai gon': 'tp-hcm', 'thua thien hue': 'hue'}


def _province_slug(area: str) -> str:
    """'Bình Tân, Hồ Chí Minh' -> 'tp-hcm'; 'lạng sơn' -> 'lang-son'. Only the last (province) part is used."""
    province = re.split(r'[,;]', area)[-1].strip()
    province = re.sub(r'^(?:tỉnh|thành phố|tp\.?)\s+', '', province, flags=re.I)
    folded = unicodedata.normalize('NFD', province.replace('đ', 'd').replace('Đ', 'D'))
    folded = ''.join(ch for ch in folded if unicodedata.category(ch) != 'Mn').casefold()
    folded = ' '.join(re.sub(r'[^a-z0-9]+', ' ', folded).split())
    if not folded:
        return ''
    return _SLUG_ALIASES.get(folded, folded.replace(' ', '-'))
