from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True)
class ProjectDraft:
    key: str
    name: str
    aliases: tuple[str, ...]
    source: str


@dataclass
class UnitDraft:
    project_key: str
    code: str
    unit_type: str
    status: str
    source: str
    price_flag: str
    zone: str | None = None
    block: str | None = None
    floor: int | None = None
    unit_type_raw: str | None = None
    bedrooms: int | None = None
    directions: list[str] | None = None
    area_net: Decimal | None = None
    area_gross: Decimal | None = None
    land_area: Decimal | None = None
    build_area: Decimal | None = None
    list_price: int | None = None
    early_price: int | None = None
    handover: str | None = None
    bank_support: str | None = None
    doc_link: str | None = None
    source_ref: str | None = None
    source_recorded_at: datetime | None = None
    loan_price: int | None = None
    tttd_price: int | None = None
    fund_flags: dict[str, str] = field(default_factory=dict)
    source_last_seen_at: datetime | None = None
    drive_folder_id: str | None = None
    project_drive_id: str | None = None
    drive_file_id: str | None = None
    source_drive_id: str | None = None
    drive_status: str | None = None
    listed_on: list[str] = field(default_factory=list)
    is_public: bool = True


@dataclass
class ImportReport:
    kind: str
    file_name: str
    rows: int = 0
    units: int = 0
    projects: int = 0
    duplicates_merged: int = 0
    errors: list[dict] = field(default_factory=list)
    price_flags: dict[str, int] = field(default_factory=dict)
    unit_types_other: list[tuple[str, int]] = field(default_factory=list)
    similar_project_names: list[tuple[str, str, float]] = field(default_factory=list)
    hidden_missing: int = 0


@dataclass
class UnitFilter:
    project_ids: list[int] = field(default_factory=list)
    unit_types: list[str] = field(default_factory=list)
    bedrooms: int | None = None
    price_min: int | None = None
    price_max: int | None = None
    area_min: float | None = None
    area_max: float | None = None
    directions: list[str] = field(default_factory=list)
    statuses: list[str] = field(default_factory=list)
    sort: str = 'price'
    limit: int = 20
    offset: int = 0
    # Only units whose info poster was picked from Drive (sync-unit-posters).
    with_poster: bool = False


@dataclass
class ParsedQuery:
    project_ids: list[int] = field(default_factory=list)
    project_names: list[str] = field(default_factory=list)
    category: str | None = None
    unit_types: list[str] = field(default_factory=list)
    bedrooms: int | None = None
    price_min: int | None = None
    price_max: int | None = None
    area_min: float | None = None
    area_max: float | None = None
    directions: list[str] = field(default_factory=list)
    location_text: str | None = None
    rest: str = ''


@dataclass(frozen=True)
class WebHit:
    title: str
    url: str
    snippet: str
    domain: str
    project_id: int | None = None
    fetched_at: datetime | None = None
    verified: bool = False
    images: list[str] = field(default_factory=list)
    raw_content: str = ''


@dataclass
class WebListingDraft:
    url: str
    domain: str
    title: str
    provider: str
    snippet: str | None = None
    image_urls: list[str] = field(default_factory=list)
    kind: str = 'page'
    project_id: int | None = None
    price_vnd: int | None = None
    price_text: str | None = None
    area_m2: float | None = None
    bedrooms: int | None = None
    category: str | None = None
    unit_types: list[str] = field(default_factory=list)
    directions: list[str] = field(default_factory=list)
    address: str | None = None
    lat: float | None = None
    lng: float | None = None
    location_source: str | None = None
    query: str | None = None


@dataclass
class WebListingFilter:
    project_ids: list[int] = field(default_factory=list)
    unit_types: list[str] = field(default_factory=list)
    category: str | None = None
    bedrooms: int | None = None
    price_min: int | None = None
    price_max: int | None = None
    area_min: float | None = None
    area_max: float | None = None
    bbox: tuple[float, float, float, float] | None = None
    limit: int = 10
