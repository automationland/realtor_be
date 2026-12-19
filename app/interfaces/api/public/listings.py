"""Public housing listing search endpoints."""

import logging

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.application.housing.saved_listings import SavedListingFallback
from app.application.housing.web_search import (
    HousingWebSearch,
    SearchNotConfigured,
    SearchUnavailable,
)
from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.infrastructure.geo.goong import default_geocoder
from app.infrastructure.geo.nominatim import nominatim_street_geocoder
from app.infrastructure.geo.photon import photon_geocoder
from app.infrastructure.search.fallback import build_search
from app.infrastructure.search.listing_page import listing_page_enricher
from app.interfaces.api.schemas.listings import ListingSearchResponse
from app.interfaces.jobs.web_listings_refresh import collector

router = APIRouter(prefix="/api/v1/listings", tags=["listings"])
web_provider = build_search(get_settings().web_search_providers)
geocoder, _ = default_geocoder()
housing_web_search = HousingWebSearch(
    web_provider, geocoder, listing_page_enricher, photon_geocoder, nominatim_street_geocoder
)
saved_listing_fallback = SavedListingFallback(SqlUnitOfWork)
log = logging.getLogger(__name__)


def _save(results: list[dict], provider: str, query: str) -> None:
    try:
        collector().save(results, provider, query)
    except Exception as exc:
        log.warning('saving web listings failed: %s', exc)


@router.get(
    '/search',
    response_model=ListingSearchResponse,
    summary='Search web listings with Tavily',
)
async def search_listings(
    background: BackgroundTasks,
    q: str = Query(min_length=3, max_length=500),
    limit: int = Query(default=3, ge=1, le=10),
) -> ListingSearchResponse:
    """Search public listings with the configured provider; internal inventory stays pending."""
    try:
        result = await housing_web_search.search(q, limit=limit)
        result['source'] = web_provider.last_used or result.get('source')
        if get_settings().web_listing_save_on_search and result.get('results'):
            background.add_task(_save, result['results'], result['source'], q)
        if not result.get('results'):
            area = str((result.get('retrieval') or {}).get('requested_area') or '')
            try:
                saved = saved_listing_fallback.for_area(area, q, limit=2)
            except Exception as exc:
                log.warning('saved listing fallback failed: %s', exc)
                saved = []
            if saved:
                result['results'] = saved
                result['total_found'] = len(saved)
                result['source'] = 'postgresql_random_saved'
                result['fallback_status'] = 'postgres_random'
                result['fallback_message'] = (
                    'Không có tin mới phù hợp; đây là tối đa 2 tin ngẫu nhiên đã lưu trước đó '
                    'và được đối chiếu cùng khu vực.'
                )
                if result.get('retrieval'):
                    result['retrieval']['returned_count'] = len(saved)
        return ListingSearchResponse(**result)
    except SearchNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SearchUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
