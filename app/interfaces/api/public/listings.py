"""Public housing listing search endpoints."""

import logging
from datetime import UTC, datetime

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from app.application.housing.parcels import parcels_by_url
from app.application.housing.ranking import rank_listings
from app.application.housing.saved_listings import SavedListingFallback
from app.application.housing.web_search import (
    _HCMC_DISTRICTS,
    HousingWebSearch,
    SearchNotConfigured,
    SearchUnavailable,
    _fold_text,
    _requested_area,
)
from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.infrastructure.geo.goong import default_geocoder
from app.infrastructure.geo.nominatim import area_boundary, nominatim_street_geocoder
from app.infrastructure.geo.photon import photon_geocoder
from app.infrastructure.search.fallback import build_search
from app.infrastructure.search.listing_page import listing_page_enricher
from app.interfaces.api.schemas.listings import ListingSearchResponse
from app.interfaces.jobs.web_listings_refresh import collector

router = APIRouter(prefix='/api/v1/listings', tags=['listings'])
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


boundary_for = area_boundary


def _with_parcels(results: list[dict]) -> list[dict]:
    """Attach the cadastral parcel already drawn for a listing (read from its certificate photo), if any."""
    try:
        found = parcels_by_url(SqlUnitOfWork, [str(item.get('url')) for item in results])
    except Exception as exc:
        log.warning('parcel lookup failed: %s', exc)
        return results
    return [
        {**item, 'parcel': found[str(item.get('url'))]} if str(item.get('url')) in found else item for item in results
    ]


# The map highlights three listings; saved listings only top the live results up to this many.
SAVED_TOP_UP = 3


def _saved_for(area: str, q: str, limit: int, exclude: set[str]) -> list[dict]:
    try:
        return saved_listing_fallback.for_area(area, q, limit=limit, exclude_urls=exclude)
    except Exception as exc:
        log.warning('saved listing fallback failed: %s', exc)
        return []


@router.get(
    '/search',
    response_model=ListingSearchResponse,
    summary='Search web listings, topped up with saved listings',
)
async def search_listings(
    background: BackgroundTasks,
    q: str = Query(min_length=3, max_length=500),
    limit: int = Query(default=3, ge=1, le=10),
) -> ListingSearchResponse:
    """Layered search: live web results first (filtered by area, type, price, rooms and photos), saved for later;
    when they are fewer than three, or the web provider is down, saved listings that pass the same checks fill in."""
    try:
        result = await housing_web_search.search(q, limit=limit)
    except (SearchNotConfigured, SearchUnavailable) as exc:
        area = _requested_area(q)
        saved = _saved_for(area, q, min(limit, SAVED_TOP_UP), set())
        if not saved:
            code = 503 if isinstance(exc, SearchNotConfigured) else 502
            raise HTTPException(status_code=code, detail=str(exc)) from exc
        log.warning('web search unavailable, serving saved listings: %s', exc)
        return ListingSearchResponse(
            query=q.strip(),
            source='postgresql_saved',
            fallback_status='saved_only',
            fallback_message=(
                'Nguồn tìm kiếm web đang tạm lỗi; đây là các tin đã lưu trước đó, cùng khu vực và tiêu chí.'
            ),
            total_found=len(saved),
            fetched_at=datetime.now(UTC),
            results=_with_parcels(rank_listings(saved, q)),
            retrieval=None,
        )
    result['source'] = web_provider.last_used or result.get('source')
    live = result.get('results') or []
    if get_settings().web_listing_save_on_search and live:
        background.add_task(_save, live, result['source'], q)
    missing = min(limit, SAVED_TOP_UP) - len(live)
    if missing > 0:
        area = str((result.get('retrieval') or {}).get('requested_area') or '')
        saved = _saved_for(area, q, missing, {str(item.get('url')) for item in live})
        if saved:
            result['results'] = [*live, *saved]
            result['total_found'] = len(result['results'])
            if live:
                result['source'] = f"{result['source']}+postgresql_saved"
                result['fallback_status'] = 'web_plus_saved'
                result['fallback_message'] = (
                    f'Web chỉ có {len(live)} tin mới phù hợp; bổ sung {len(saved)} tin đã lưu trước đó, '
                    'cùng khu vực và tiêu chí.'
                )
            else:
                result['source'] = 'postgresql_random_saved'
                result['fallback_status'] = 'postgres_random'
                result['fallback_message'] = (
                    'Không có tin mới phù hợp; đây là các tin đã lưu trước đó và được đối chiếu cùng khu vực.'
                )
            if result.get('retrieval'):
                result['retrieval']['returned_count'] = len(result['results'])
    result['results'] = _with_parcels(rank_listings(result.get('results') or [], q))
    retrieval = result.get('retrieval')
    if retrieval and retrieval.get('requested_area'):
        # Outline the requested ward/district/province so listings without a house-level pin still show their area.
        area = str(retrieval['requested_area'])
        if _fold_text(area) in _HCMC_DISTRICTS:
            area = f'{area}, Hồ Chí Minh'
        retrieval['area_boundary'] = await boundary_for(area)
    return ListingSearchResponse(**result)
