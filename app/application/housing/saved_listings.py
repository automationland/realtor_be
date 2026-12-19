"""Area-scoped fallback to photo-backed listing results already saved in Postgres."""

import re
from collections.abc import Callable

from app.application.housing.web_search import (
    _criteria_match,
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

    def for_area(self, area: str, query: str, limit: int = 2) -> list[dict]:
        """Return at most two random, unexpired listings with evidence for this area."""
        if not area.strip():
            return []
        requested = min(max(int(limit), 0), 2)
        if not requested:
            return []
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
                and _has_numbered_street_address(address)
                and location.get('lat') is not None
                and location.get('lng') is not None
            ):
                coordinates = {
                    'lat': float(location['lat']),
                    'lon': float(location['lng']),
                    'precision': 'address',
                    'display_name': address,
                }
            results.append(
                {
                    'id': f"saved-{row['id']}",
                    'title': title,
                    'url': url,
                    'snippet': snippet,
                    'source_domain': str(row.get('domain') or ''),
                    'search_rank': len(results) + 1,
                    'price_text': row.get('price_text') or facts[0],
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
            if len(results) >= requested:
                break
        return results
