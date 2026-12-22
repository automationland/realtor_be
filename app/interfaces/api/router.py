"""Application router for the existing API contracts."""

import hmac

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.interfaces.api.public.auth import router as auth_router
from app.interfaces.api.public.chat import router as chat_router
from app.interfaces.api.admin.data_management import router as data_management_router
from app.interfaces.api.public.listings import router as listings_router
from app.interfaces.api.admin.existing_operations import router as admin_router
from app.interfaces.api.public.schedule import router as schedule_router
from app.interfaces.api.learning.routes import router as learning_router
from app.infrastructure.config import get_settings

router = APIRouter(tags=['existing-api'])


def _require_admin_upload_key(
    provided: str | None = Header(default=None, alias='X-Admin-Upload-Key'),
) -> None:
    configured = get_settings().knowledge_ingest_api_key
    if not configured:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail='Admin upload is not configured.')
    if not provided or not hmac.compare_digest(provided, configured):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid admin upload key.')


router.include_router(auth_router)
router.include_router(chat_router)
router.include_router(listings_router)
router.include_router(admin_router)
router.include_router(schedule_router)
router.include_router(learning_router)
router.include_router(data_management_router, dependencies=[Depends(_require_admin_upload_key)])


@router.get('/', include_in_schema=False)
async def root() -> dict[str, str]:
    auth_status = 'Disabled (Test Mode)' if get_settings().auth_disabled else 'Enabled'
    return {
        'message': 'Real Estate AI Chatbot Backend API',
        'version': '1.0.0',
        'auth_status': auth_status,
        'docs': '/docs',
        'health': '/health',
    }
