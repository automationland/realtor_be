from typing import Protocol

from app.domain.entities import (
    ImportReport,
    ProjectDraft,
    UnitDraft,
    UnitFilter,
    WebHit,
    WebListingDraft,
    WebListingFilter,
)


class ProjectRepository(Protocol):
    def resolve(self, draft: ProjectDraft) -> int: ...


class UnitRepository(Protocol):
    def upsert_many(self, units: list[tuple[int, UnitDraft]]) -> None: ...


class ImportBatchRepository(Protocol):
    def add(self, report: ImportReport, started_by: str) -> None: ...


class StatsRepository(Protocol):
    def summary(self) -> dict: ...


class ListingRepository(Protocol):
    def project_names(self) -> list[tuple[int, str]]: ...

    def find_units(self, f: UnitFilter) -> tuple[list[dict], int]: ...

    def project_stats(self, f: UnitFilter | None, project_ids: list[int] | None, limit: int) -> list[dict]: ...

    def count_projects(self, f: UnitFilter) -> int: ...

    def get_unit(self, unit_id: int) -> dict | None: ...

    def list_projects(self, project_ids: list[int] | None, limit: int, offset: int) -> tuple[list[dict], int]: ...

    def projects_in_bbox(self, bbox: tuple[float, float, float, float]) -> list[int]: ...

    def projects_without_location(self) -> list[tuple[int, str]]: ...

    def set_location(self, project_id: int, lat: float, lng: float, source: str) -> None: ...

    def map_features(self, bbox: tuple[float, float, float, float] | None) -> list[dict]: ...


class WebCacheRepository(Protocol):
    def get(self, query_norm: str, max_age_days: int) -> list[WebHit] | None: ...

    def put(self, query_norm: str, provider: str, hits: list[WebHit]) -> None: ...


class SearchLogRepository(Protocol):
    def add(self, entry: dict) -> None: ...


class WebSearchProvider(Protocol):
    name: str

    def search(self, query: str, max_results: int) -> list[WebHit]: ...


class WebListingRepository(Protocol):
    def upsert_many(self, drafts: list[WebListingDraft], ttl_days: int) -> int: ...

    def mark_stale(self) -> int: ...

    def find(self, f: WebListingFilter) -> tuple[list[dict], int]: ...

    def project_location(self, project_id: int) -> tuple[float, float] | None: ...


class JobRunRepository(Protocol):
    def start(self, name: str, trigger: str) -> int: ...

    def finish(self, run_id: int, status: str, stats: dict, error: str | None = None) -> None: ...

    def last_started(self, name: str) -> dict | None: ...

    def recent(self, name: str | None, limit: int) -> list[dict]: ...


class MediaRepository(Protocol):
    def project_exists(self, project_id: int) -> bool: ...

    def add_photo(self, project_id: int, unit_id: int | None, name: str, mime: str, size: int, path: str) -> int: ...

    def get_photo(self, media_id: int) -> dict | None: ...

    def delete_photo(self, media_id: int) -> str | None: ...

    def project_photos(self, project_ids: list[int]) -> dict[int, list[dict]]: ...


class UnitOfWork(Protocol):
    projects: ProjectRepository
    units: UnitRepository
    batches: ImportBatchRepository
    stats: StatsRepository
    listings: ListingRepository
    web_cache: WebCacheRepository
    search_logs: SearchLogRepository
    web_listings: WebListingRepository
    job_runs: JobRunRepository
    media: MediaRepository

    def __enter__(self) -> 'UnitOfWork': ...

    def __exit__(self, *exc) -> None: ...

    def commit(self) -> None: ...
