from datetime import datetime
from typing import Any

from pydantic import BaseModel


class Ref(BaseModel):
    id: int
    name: str


class LatLng(BaseModel):
    lat: float
    lng: float


class Unit(BaseModel):
    id: int
    code: str
    project: Ref
    unit_type: str
    category: str
    bedrooms: int | None
    zone: str | None
    block: str | None
    floor: int | None
    directions: list[str]
    area_net: float | None
    area_gross: float | None
    land_area: float | None
    list_price: int | None
    early_price: int | None
    price_per_m2: int | None
    price_flag: str
    status: str
    handover: str | None
    policy: str | None
    doc_link: str | None
    source: str
    # The unit's info poster (code, prices, layout) from its Drive folder, served by /api/v1/media.
    poster_url: str | None = None
    # Fit to the search, on the same 0-100 scale as web listings (only set by /search).
    match_score: int | None = None
    match_reasons: list[str] = []
    updated_at: datetime


class ProjectStats(BaseModel):
    units: int
    available: int
    price_min: int | None
    price_max: int | None
    price_median: int | None
    area_min: float | None
    area_max: float | None
    by_type: dict[str, int]


class ProjectLinks(BaseModel):
    google_maps: str
    website: str | None


class Project(BaseModel):
    id: int
    code: str
    name: str
    developer: str | None
    address: str | None
    province: str | None
    location: LatLng | None
    links: ProjectLinks
    stats: ProjectStats
    images: list[str] = []
    updated_at: datetime


class WebResult(BaseModel):
    title: str
    url: str
    domain: str
    snippet: str
    project_id: int | None
    fetched_at: datetime | None
    verified: bool


class WebBlock(BaseModel):
    status: str
    items: list[WebResult]


class UnitPage(BaseModel):
    items: list[Unit]
    total: int
    limit: int
    offset: int


class ProjectPage(BaseModel):
    items: list[Project]
    total: int
    limit: int
    offset: int


class Parsed(BaseModel):
    project_ids: list[int]
    project_names: list[str]
    category: str | None
    unit_types: list[str]
    bedrooms: int | None
    price_min: int | None
    price_max: int | None
    area_min: float | None
    area_max: float | None
    directions: list[str]
    location_text: str | None
    rest: str


class Summary(BaseModel):
    units_total: int
    projects_total: int


class WebLocation(BaseModel):
    lat: float
    lng: float
    source: str | None = None


class WebListing(BaseModel):
    id: int
    title: str
    url: str
    domain: str
    snippet: str
    image_urls: list[str]
    project: Ref | None = None
    price_vnd: int | None = None
    price_text: str | None = None
    area_m2: float | None = None
    bedrooms: int | None = None
    unit_types: list[str]
    directions: list[str]
    address: str | None = None
    location: WebLocation | None = None
    status: str
    fetched_at: datetime


class WebListingPage(BaseModel):
    items: list[WebListing]
    total: int


class SearchResponse(BaseModel):
    query: str
    parsed: Parsed
    summary: Summary
    projects: list[Project]
    units: UnitPage
    web: WebBlock
    web_listings: WebListingPage
    notes: list[str]
    took_ms: int


class FeatureCollection(BaseModel):
    type: str
    features: list[dict[str, Any]]


class ErrorBody(BaseModel):
    code: str
    message: str
    field: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class JobInfo(BaseModel):
    name: str
    description: str
    schedule: str
    last_run: dict[str, Any] | None = None


class JobRun(BaseModel):
    id: int
    name: str
    trigger: str
    status: str
    stats: dict[str, Any]
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class NearbyPoi(BaseModel):
    id: int
    category: str
    name: str
    address: str | None = None
    lat: float
    lng: float
    distance_m: int
    image_url: str | None = None


class NearbyCategory(BaseModel):
    category: str
    label: str
    items: list[NearbyPoi]


class NearbyProject(BaseModel):
    id: int
    name: str
    location: WebLocation | None = None
    scan: dict[str, Any] | None = None


class NearbyResponse(BaseModel):
    project: NearbyProject
    radius_m: int
    categories: list[NearbyCategory]
    note: str


class RoutePoint(BaseModel):
    id: int
    name: str
    lat: float
    lng: float


class RoutePoi(RoutePoint):
    category: str
    label: str


class RouteResponse(BaseModel):
    project: RoutePoint
    poi: RoutePoi
    mode: str
    distance_m: int
    duration_s: int
    typical_s: int
    straight_m: int
    provider: str
    cached: bool
    path: list[list[float]]
    note: str


class StreetArea(BaseModel):
    lat: float
    lon: float
    radius_m: int
    length_m: int
    path: list[list[list[float]]]


class StreetAreaResponse(BaseModel):
    street: str | None
    area: StreetArea | None
    retry: bool = False
