import logging
import time
from datetime import timedelta

from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.interfaces.jobs.base import now_local, run_job
from app.interfaces.jobs.registry import JOBS, schedule_of

log = logging.getLogger(__name__)


def due_jobs() -> list[str]:
    tz = get_settings().jobs_timezone
    now = now_local(tz)
    out = []
    with SqlUnitOfWork() as uow:
        for job in JOBS.values():
            sched = schedule_of(job)
            if sched is None:
                continue
            due = sched.last_due(now)
            last = uow.job_runs.last_started(job.name)
            if last is None:
                if now - due <= timedelta(hours=1):
                    out.append(job.name)
            elif last['started_at'] < due:
                out.append(job.name)
    return out


def run_scheduler(poll_seconds: float = 60.0, once: bool = False) -> None:
    plan = {name: (schedule_of(j).describe() if schedule_of(j) else 'off') for name, j in JOBS.items()}
    log.info('scheduler started (%s): %s', get_settings().jobs_timezone, plan)
    while True:
        for name in due_jobs():
            run_job(JOBS[name], 'schedule')
        if once:
            return
        time.sleep(poll_seconds)
