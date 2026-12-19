import asyncio
import re

from app.application.housing.web_search import SearchNotConfigured, SearchUnavailable
from app.infrastructure.config import get_settings
from app.infrastructure.search.listing_cards import is_listing_url, listing_cards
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
