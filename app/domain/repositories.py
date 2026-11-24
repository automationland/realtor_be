from typing import Protocol

from app.domain.entities import ImportReport, ProjectDraft, UnitDraft


class ProjectRepository(Protocol):
    def resolve(self, draft: ProjectDraft) -> int: ...


class UnitRepository(Protocol):
    def upsert_many(self, units: list[tuple[int, UnitDraft]]) -> None: ...


class ImportBatchRepository(Protocol):
    def add(self, report: ImportReport, started_by: str) -> None: ...


class StatsRepository(Protocol):
    def summary(self) -> dict: ...


class UnitOfWork(Protocol):
    projects: ProjectRepository
    units: UnitRepository
    batches: ImportBatchRepository
    stats: StatsRepository

    def __enter__(self) -> 'UnitOfWork': ...

    def __exit__(self, *exc) -> None: ...

    def commit(self) -> None: ...
