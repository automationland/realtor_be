import os

from app.interfaces.jobs import project_nearby, web_listings_refresh, web_listings_stale
from app.interfaces.jobs.base import Job, Schedule

JOBS: dict[str, Job] = {j.name: j for j in (web_listings_refresh.JOB, web_listings_stale.JOB, project_nearby.JOB)}


def schedule_of(job: Job) -> Schedule | None:
    env = 'JOB_SCHEDULE_' + job.name.upper().replace('-', '_')
    return Schedule.parse(os.environ.get(env, job.default_schedule))
