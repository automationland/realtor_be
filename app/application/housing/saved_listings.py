"""Area-scoped fallback to photo-backed listing results already saved in Postgres."""

import re
from collections.abc import Callable
from datetime import UTC, datetime

from app.application.housing.web_search import (
    _criteria_match,
    _format_vnd,
    _has_numbered_street_address,
    _is_residential_listing,
    _listing_facts,
    _matches_property_type,
    _property_photo_urls,
    _requested_property_type,
    _search_constraints,
)
from app.domain.housing.location import listing_location_evidence, location_parts
from app.domain.repositories import UnitOfWork
from app.domain.services.normalize import strip_accents


def _area_search_terms(area: str) -> list[str]:
    terms = {area.strip()}
    chunks = re.split(r'[,;|]', area)
    labels = (
        r'^(?:thành phố|thanh pho|tỉnh|tinh|thị xã|thi xa|thị trấn|thi tran|quận|quan|huyện|huyen|'
        r'phường|phuong|xã|xa|tp\.?|tx\.?|tt\.?|q\.?|p\.?|h\.?|x\.?)\s*'
    )
    for chunk in chunks:
        plain = re.sub(labels, '', chunk.strip(), flags=re.IGNORECASE).strip()
        if plain:
            terms.add(plain)
            terms.add(strip_accents(plain))
    terms.update(location_parts(area))
    return [term for term in terms if len(term.strip()) >= 3]


class SavedListingFallback:
    def __init__(self, uow_factory: Callable[[], UnitOfWork]):
        self.uow_factory = uow_factory

    def for_area(self, area: str, query: str, limit: int = 2, exclude_urls: set[str] | None = None) -> list[dict]:
        """Return up to `limit` unexpired saved listings that pass the same area, type, price and photo checks
        as live web results. Listings with a house-level pin come first, then the most recently fetched."""
        if not area.strip():
            return []
        requested = min(max(int(limit), 0), 10)
        if not requested:
            return []
        exclude = exclude_urls or set()
        with self.uow_factory() as uow:
            candidates = uow.web_listings.random_candidates_for_area(_area_search_terms(area), 250)

        constraints = _search_constraints(query)
        requested_type = _requested_property_type(query)
        results = []
        for row in candidates:
            title = str(row.get('title') or '')
            snippet = str(row.get('snippet') or '')
            address = str(row.get('address') or '')
            url = str(row.get('url') or '')
            if url in exclude:
                continue
            source = {'title': title, 'snippet': snippet, 'property_type': row.get('category')}
            evidence = listing_location_evidence(area, address, title, snippet, url)
            if (
                not evidence
                or not _is_residential_listing(source)
                or not _matches_property_type(source, requested_type)
            ):
                continue
            facts = _listing_facts(f'{title} {snippet}')
            price_vnd = row.get('price_vnd') if isinstance(row.get('price_vnd'), int) else facts[1]
            bedrooms = row.get('bedrooms') if isinstance(row.get('bedrooms'), int) else facts[2]
            if _criteria_match(constraints, price_vnd, bedrooms, facts[3]) != 'matched':
                continue
            images = _property_photo_urls(row.get('image_urls'))
            if not images:
                continue

            coordinates = None
            location = row.get('location') or {}
            if (
                location.get('source') == 'geocode'
                and address
                and location.get('lat') is not None
                and location.get('lng') is not None
            ):
                # A geocoded street without a house number is kept as a street-level reference,
                # the same precision the live search gives it.
                coordinates = {
                    'lat': float(location['lat']),
                    'lon': float(location['lng']),
                    'precision': 'address' if _has_numbered_street_address(address) else 'street',
                    'display_name': address,
                }
            results.append(
                {
                    'id': f"saved-{row['id']}",
                    'title': title,
                    'url': url,
                    'snippet': snippet,
                    'source_domain': str(row.get('domain') or ''),
                    'search_rank': 0,
                    'price_text': _format_vnd(price_vnd)
                    if isinstance(price_vnd, int)
                    else (row.get('price_text') or facts[0]),
                    'price_vnd': price_vnd,
                    'bedrooms': bedrooms,
                    'area_sqm': row.get('area_m2'),
                    'property_type': row.get('category'),
                    'address': address or None,
                    'criteria_match': 'matched',
                    'images': images,
                    'coordinates': coordinates,
                    'location_evidence': evidence,
                    'saved_at': row.get('fetched_at'),
                }
            )
        results.sort(
            key=lambda item: (item['coordinates'] is not None, item['saved_at'] or datetime.min.replace(tzinfo=UTC)),
            reverse=True,
        )
        results = results[:requested]
        for rank, item in enumerate(results, start=1):
            item['search_rank'] = rank
        return results
