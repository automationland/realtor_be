import logging
import re
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from app.infrastructure.db.repositories import SqlUnitOfWork

log = logging.getLogger(__name__)

_DAYS = ('mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun')
_SPEC = re.compile(r'^(daily|mon|tue|wed|thu|fri|sat|sun)\s+([01]?\d|2[0-3]):([0-5]\d)$')


@dataclass(frozen=True)
class Schedule:
    weekday: int | None
    hour: int
    minute: int

    @classmethod
    def parse(cls, spec: str) -> 'Schedule | None':
        spec = spec.strip().lower()
        if spec in ('', 'off', 'manual'):
            return None
        m = _SPEC.match(spec)
        if not m:
            raise ValueError(f'Bad schedule "{spec}", use "daily HH:MM", "mon HH:MM" or "off"')
        day = None if m.group(1) == 'daily' else _DAYS.index(m.group(1))
        return cls(day, int(m.group(2)), int(m.group(3)))

    def last_due(self, now: datetime) -> datetime:
        due = now.replace(hour=self.hour, minute=self.minute, second=0, microsecond=0)
        if self.weekday is None:
            return due if due <= now else due - timedelta(days=1)
        due -= timedelta(days=(now.weekday() - self.weekday) % 7)
        return due if due <= now else due - timedelta(days=7)

    def describe(self) -> str:
        day = 'daily' if self.weekday is None else _DAYS[self.weekday]
        return f'{day} {self.hour:02d}:{self.minute:02d}'


@dataclass(frozen=True)
class Job:
    name: str
    description: str
    default_schedule: str
    run: Callable[[dict], dict]


def run_job(job: Job, trigger: str, options: dict | None = None) -> dict:
    with SqlUnitOfWork() as uow:
        run_id = uow.job_runs.start(job.name, trigger)
        uow.commit()
    log.info('job %s started (run %s, %s)', job.name, run_id, trigger)
    status, stats, error = 'success', {}, None
    try:
        stats = job.run(options or {})
    except Exception:
        status, error = 'failed', traceback.format_exc(limit=5)[-4000:]
        log.exception('job %s failed', job.name)
    with SqlUnitOfWork() as uow:
        uow.job_runs.finish(run_id, status, stats, error)
        uow.commit()
    log.info('job %s %s: %s', job.name, status, stats)
    return {'run_id': run_id, 'job': job.name, 'status': status, 'stats': stats, 'error': error}


def now_local(tz: str) -> datetime:
    return datetime.now(ZoneInfo(tz))
