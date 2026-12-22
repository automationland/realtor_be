"""Contracts for public property listing search."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ListingCoordinates(BaseModel):
    lat: float
    lon: float
    precision: Literal['address', 'street', 'approximate']
    display_name: str


class LocationEvidence(BaseModel):
    requested_area: str
    matched_parts: list[str]
    source_field: str
    evidence_text: str
    source_url: str
    context_source_url: str | None = None


class RetrievalTrace(BaseModel):
    requested_area: str
    provider_query: str
    candidate_count: int
    raw_count: int
    returned_count: int
    excluded_counts: dict[str, int]
    attempted_queries: list[str] = Field(default_factory=list)
    retrieval_errors: list[str] = Field(default_factory=list)
    requested_property_type: str | None = None
    criteria: dict[str, int | bool | None] = Field(default_factory=dict)
    map_center: ListingCoordinates | None = None
    area_center: ListingCoordinates | None = None
    area_boundary: dict | None = None


class WebListing(BaseModel):
    model_config = ConfigDict(extra='forbid')

    id: str
    title: str
    url: HttpUrl
    snippet: str = ''
    source_domain: str
    search_rank: int
    price_text: str | None = None
    price_vnd: int | None = None
    bedrooms: int | None = None
    bathrooms: int | None = None
    area_sqm: float | None = None
    property_type: str | None = None
    address: str | None = None
    criteria_match: Literal['matched', 'unverified'] = 'matched'
    images: list[HttpUrl] = Field(default_factory=list)
    coordinates: ListingCoordinates | None = None
    location_evidence: LocationEvidence | None = None
    context_source_url: HttpUrl | None = None
    saved_at: datetime | None = None
    match_score: int | None = None
    match_reasons: list[str] = Field(default_factory=list)
    featured: bool = False
    parcel: dict | None = None


class ListingSearchResponse(BaseModel):
    query: str
    source: str
    fallback_status: Literal['pending', 'postgres_random', 'web_plus_saved', 'saved_only'] = 'pending'
    fallback_message: str
    total_found: int
    fetched_at: datetime
    results: list[WebListing]
    retrieval: RetrievalTrace | None = None
