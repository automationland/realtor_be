"""Public housing listing search endpoints."""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.application.housing.web_search import (
    HousingWebSearch,
    SearchNotConfigured,
    SearchUnavailable,
)
from app.infrastructure.geo.goong import default_geocoder
from app.infrastructure.config import get_settings
from app.infrastructure.search.fallback import build_search
from app.infrastructure.search.listing_page import listing_page_enricher
from app.interfaces.api.schemas.listings import ListingSearchResponse
from app.interfaces.jobs.web_listings_refresh import collector

router = APIRouter(prefix="/api/v1/listings", tags=["listings"])
web_provider = build_search(get_settings().web_search_providers)
geocoder, _ = default_geocoder()
housing_web_search = HousingWebSearch(web_provider, geocoder, listing_page_enricher)
log = logging.getLogger(__name__)


def _save(results: list[dict], provider: str, query: str) -> None:
    try:
        collector().save(results, provider, query)
    except Exception as exc:
        log.warning('saving web listings failed: %s', exc)


@router.get(
    '/search',
    response_model=ListingSearchResponse,
    summary='Search web listings (Gemini grounding or Tavily)',
)
async def search_listings(
    background: BackgroundTasks,
    q: str = Query(min_length=3, max_length=500),
    limit: int = Query(default=3, ge=1, le=10),
) -> ListingSearchResponse:
    """Search Google first; internal company inventory intentionally stays pending."""
    try:
        result = await housing_web_search.search(q, limit=limit)
        result['source'] = web_provider.last_used or result.get('source')
        if get_settings().web_listing_save_on_search and result.get('results'):
            background.add_task(_save, result['results'], result['source'], q)
        return ListingSearchResponse(**result)
    except SearchNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SearchUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
