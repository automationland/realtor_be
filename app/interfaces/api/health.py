from fastapi import APIRouter
from sqlalchemy import text

from app.infrastructure.db.session import get_engine

router = APIRouter()


@router.get('/health')
def health() -> dict:
    with get_engine().connect() as c:
        c.execute(text('select 1'))
    return {'status': 'ok'}
