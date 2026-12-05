"""Google-first web listing search with company inventory fallback left pending."""

import re
import asyncio
from datetime import UTC, datetime
from typing import Protocol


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
_BEDROOM_RE = re.compile(r'\b(\d{1,2})\s*(?:pn|phòng\s*ngủ|bedroom)', re.IGNORECASE)


def _listing_facts(text: str) -> tuple[str | None, int | None, int | None]:
    price_text = None
    price_vnd = None
    price_match = _PRICE_RE.search(text)
    if price_match:
        price_text = price_match.group(0)
        amount = float(price_match.group(1).replace(',', '.'))
        multiplier = 1_000_000_000 if price_match.group(2).lower() in {'tỷ', 'tỉ', 'ty'} else 1_000_000
        price_vnd = int(amount * multiplier)
    bedroom_match = _BEDROOM_RE.search(text)
    bedrooms = int(bedroom_match.group(1)) if bedroom_match else None
    return price_text, price_vnd, bedrooms


class HousingWebSearch:
    def __init__(
        self,
        search_provider: WebSearchPort,
        geocoder: GeocoderPort,
        listing_enricher: ListingEnricherPort | None = None,
    ) -> None:
        self._search_provider = search_provider
        self._geocoder = geocoder
        self._listing_enricher = listing_enricher

    async def search(self, query: str, *, limit: int = 3) -> dict[str, object]:
        search_query = f'{query.strip()} nhà bán căn hộ bất động sản Việt Nam'
        results = await self._search_provider.search(search_query, limit=min(limit, 10))

        async def build_listing(index: int, source: dict[str, object]) -> dict[str, object]:
            result = dict(source)
            if self._listing_enricher:
                try:
                    result.update(await self._listing_enricher.enrich(result))
                except Exception:
                    # A blocked or unavailable property page must not break web search.
                    pass
            title = str(result.get('title') or '')
            source_snippet = str(source.get('snippet') or '')
            snippet = str(result.get('snippet') or source_snippet)
            fact_text = f'{title} {snippet} {source_snippet}'
            price_text, price_vnd, text_bedrooms = _listing_facts(fact_text)
            price_text = str(result.get('price_text') or price_text) if result.get('price_text') or price_text else None
            if isinstance(result.get('price_vnd'), int):
                price_vnd = result['price_vnd']
            bedrooms = result.get('bedrooms')
            if not isinstance(bedrooms, int):
                bedrooms = text_bedrooms
            coordinates = result.get('coordinates')
            address = str(result.get('address') or '').strip()
            if not isinstance(coordinates, dict):
                geocode_query = address or fact_text
                try:
                    coordinates = await self._geocoder.geocode(geocode_query)
                except Exception:
                    coordinates = None
            return {
                'id': f"google-{index}",
                **result,
                'title': title,
                'snippet': snippet,
                'address': address or None,
                'price_text': price_text,
                'price_vnd': price_vnd,
                'bedrooms': bedrooms,
                'coordinates': coordinates,
                'images': result.get('images') if isinstance(result.get('images'), list) else [],
            }

        listings = await asyncio.gather(*(build_listing(index, result) for index, result in enumerate(results[:limit], start=1)))
        return {
            'query': query.strip(),
            'source': 'gemini_google_search_grounding',
            'fallback_status': 'pending',
            'fallback_message': 'Dữ liệu căn nội bộ công ty đang pending, chưa được dùng làm fallback.',
            'total_found': len(listings),
            'fetched_at': datetime.now(UTC),
            'results': listings,
        }


__all__ = ['HousingWebSearch', 'SearchNotConfigured', 'SearchUnavailable']
