import hmac
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query

from app.infrastructure.config import get_settings
from app.infrastructure.db.repositories import SqlUnitOfWork
from app.interfaces.api.public import schemas
from app.interfaces.jobs.base import run_job
from app.interfaces.jobs.registry import JOBS, schedule_of

_STUCK = timedelta(hours=3)


def require_admin(provided: str | None = Header(default=None, alias='X-Admin-Upload-Key')) -> None:
    configured = get_settings().knowledge_ingest_api_key
    if not configured:
        raise HTTPException(status_code=503, detail='Admin key is not configured.')
    if not provided or not hmac.compare_digest(provided, configured):
        raise HTTPException(status_code=401, detail='Invalid admin key.')


router = APIRouter(prefix='/api/v1/admin/jobs', tags=['jobs'], dependencies=[Depends(require_admin)])


@router.get('', response_model=list[schemas.JobInfo])
def list_jobs():
    out = []
    with SqlUnitOfWork() as uow:
        for job in JOBS.values():
            sched = schedule_of(job)
            out.append(
                {
                    'name': job.name,
                    'description': job.description,
                    'schedule': sched.describe() if sched else 'off',
                    'last_run': uow.job_runs.last_started(job.name),
                }
            )
    return out


@router.get('/runs', response_model=list[schemas.JobRun])
def runs(name: str | None = None, limit: Annotated[int, Query(ge=1, le=100)] = 20):
    with SqlUnitOfWork() as uow:
        return uow.job_runs.recent(name, limit)


@router.post('/{name}/run', status_code=202)
def run(name: str, background: BackgroundTasks, max_projects: Annotated[int | None, Query(ge=1)] = None):
    job = JOBS.get(name)
    if job is None:
        raise HTTPException(status_code=404, detail=f'Unknown job "{name}".')
    with SqlUnitOfWork() as uow:
        last = uow.job_runs.last_started(name)
    if last and last['status'] == 'running' and datetime.now(timezone.utc) - last['started_at'] < _STUCK:
        raise HTTPException(status_code=409, detail=f'Job "{name}" is already running (run {last["id"]}).')
    background.add_task(run_job, job, 'api', {'max_projects': max_projects})
    return {'job': name, 'status': 'queued'}
