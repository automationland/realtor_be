"""Public housing listing search endpoints."""

from fastapi import APIRouter, HTTPException, Query

from app.application.housing.web_search import (
    HousingWebSearch,
    SearchNotConfigured,
    SearchUnavailable,
)
from app.infrastructure.geo.nominatim import nominatim_geocoder
from app.infrastructure.search.gemini_grounding import gemini_grounded_search
from app.infrastructure.search.listing_page import listing_page_enricher
from app.interfaces.api.schemas.listings import ListingSearchResponse

router = APIRouter(prefix="/api/v1/listings", tags=["listings"])
housing_web_search = HousingWebSearch(gemini_grounded_search, nominatim_geocoder, listing_page_enricher)

@router.get(
    '/search',
    response_model=ListingSearchResponse,
    summary='Search web listings with Gemini Google Search grounding',
)
async def search_listings(
    q: str = Query(min_length=3, max_length=500),
    limit: int = Query(default=3, ge=1, le=10),
) -> ListingSearchResponse:
    """Search Google first; internal company inventory intentionally stays pending."""
    try:
        result = await housing_web_search.search(q, limit=limit)
        return ListingSearchResponse(**result)
    except SearchNotConfigured as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SearchUnavailable as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
