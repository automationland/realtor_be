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
