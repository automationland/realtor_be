import asyncio

from app.application.housing.web_search import SearchNotConfigured, SearchUnavailable
from app.infrastructure.config import get_settings
from app.infrastructure.websearch.tavily import TavilySearch


class TavilyListingSearch:
    name = 'tavily'

    async def search(self, query: str, *, limit: int) -> list[dict[str, str | int]]:
        key = get_settings().tavily_api_key
        if not key:
            raise SearchNotConfigured('Thiếu TAVILY_API_KEY.')
        try:
            hits = await asyncio.to_thread(TavilySearch(key).search, query, max(limit, 1))
        except Exception as exc:
            raise SearchUnavailable('Tavily không trả kết quả; thử lại sau.') from exc
        return [
            {
                'title': h.title,
                'url': h.url,
                'snippet': h.snippet,
                'source_domain': h.domain,
                'search_rank': i + 1,
                'images': h.images,
            }
            for i, h in enumerate(hits[:limit])
        ]
