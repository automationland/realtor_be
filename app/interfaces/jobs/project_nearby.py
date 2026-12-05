from app.application.housing.nearby import NearbyService
from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.infrastructure.geo.overpass import OverpassClient
from app.interfaces.jobs.base import Job


def _run(options: dict) -> dict:
    cfg = get_settings()
    svc = NearbyService(SqlUnitOfWork, cfg.nearby_radius_m)
    limit = options.get('max_projects') or cfg.nearby_scan_max_projects or None
    return svc.scan(OverpassClient(), cfg.nearby_rescan_days, limit, cfg.nearby_scan_pause_s)


JOB = Job(
    name='project-nearby',
    description='Tải trường, bệnh viện, UBND, chợ… trong bán kính quanh từng dự án (OpenStreetMap) vào bảng poi',
    default_schedule='sun 04:00',
    run=_run,
)
