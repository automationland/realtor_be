"""Contracts for public property listing search."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class ListingCoordinates(BaseModel):
    lat: float
    lon: float
    precision: Literal['address', 'approximate']
    display_name: str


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
    images: list[HttpUrl] = Field(default_factory=list)
    coordinates: ListingCoordinates | None = None


class ListingSearchResponse(BaseModel):
    query: str
    source: Literal['gemini_google_search_grounding']
    fallback_status: Literal['pending'] = 'pending'
    fallback_message: str
    total_found: int
    fetched_at: datetime
    results: list[WebListing]
