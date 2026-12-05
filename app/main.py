from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.infrastructure.logging import setup_logging
from app.infrastructure.config import get_settings
from app.infrastructure.http.body_limit import RequestBodySizeLimitMiddleware
from app.interfaces.api import errors, health
from app.interfaces.api.admin.knowledge_upload import router as knowledge_upload_router
from app.interfaces.api.admin import jobs as jobs_admin
from app.interfaces.api.admin import media as media_api
from app.interfaces.api.public import routes as inventory
from app.interfaces.api.router import router as api_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Keep the existing account table available to the compatibility auth routes.
    try:
        from app.infrastructure.db.user import User
        from app.infrastructure.db.session import get_engine

        User.metadata.create_all(bind=get_engine())
    except Exception:
        logging.getLogger(__name__).exception('Could not ensure the compatibility account table exists.')
    yield

setup_logging()
app = FastAPI(title='Realtor AI', version='0.1.0', lifespan=lifespan)
app.include_router(health.router)
app.include_router(knowledge_upload_router)
app.include_router(api_router)
app.include_router(inventory.router)
app.include_router(jobs_admin.router)
app.include_router(media_api.admin)
app.include_router(media_api.public)
errors.install(app, inventory.PATH_PREFIXES)
app.mount('/ui', StaticFiles(directory='frontend', html=True), name='frontend')
app.add_middleware(
    RequestBodySizeLimitMiddleware,
    max_body_bytes=get_settings().knowledge_upload_max_bytes + 1024 * 1024,
    path_prefix=('/api/v1/admin/knowledge/documents', '/api/v1/data'),
)
origins = [o.strip() for o in get_settings().cors_origins.split(',') if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=['GET'], allow_headers=['*'])
