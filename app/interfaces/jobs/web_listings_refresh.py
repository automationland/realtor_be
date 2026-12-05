import asyncio

from app.application.housing.web_listings import WebListingCollector
from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.infrastructure.search.fallback import build_search
from app.interfaces.jobs.base import Job


def project_names() -> list[tuple[int, str]]:
    with SqlUnitOfWork() as uow:
        return uow.listings.project_names()


def collector() -> WebListingCollector:
    return WebListingCollector(SqlUnitOfWork, project_names, get_settings().web_listing_ttl_days)


def _run(options: dict) -> dict:
    cfg = get_settings()
    search = build_search(cfg.web_refresh_providers)
    limit = options.get('max_projects') or cfg.web_refresh_max_projects or None
    stats = asyncio.run(
        collector().refresh_projects(
            search, cfg.web_refresh_providers, per_project=cfg.web_refresh_per_project, max_projects=limit
        )
    )
    stats['provider'] = search.last_used
    return stats


JOB = Job(
    name='web-listings-refresh',
    description='Tìm "cần bán gấp căn <dự án>" trên web cho từng dự án, lưu tin vào web_listing',
    default_schedule='mon 03:00',
    run=_run,
)
