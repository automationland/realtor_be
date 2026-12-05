from app.interfaces.jobs.base import Job
from app.interfaces.jobs.web_listings_refresh import collector


def _run(options: dict) -> dict:
    return {'marked_stale': collector().mark_stale()}


JOB = Job(
    name='web-listings-stale',
    description='Đánh dấu stale các tin web quá hạn (expires_at), để lần refresh sau cập nhật lại',
    default_schedule='daily 02:30',
    run=_run,
)
