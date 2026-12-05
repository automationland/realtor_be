from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.infrastructure.config import get_settings
from app.infrastructure.logging import setup_logging
from app.interfaces.api import errors, health
from app.interfaces.api.public import routes as public

setup_logging()
app = FastAPI(title='Realtor AI', version='0.2.0')
errors.install(app)
origins = [o.strip() for o in get_settings().cors_origins.split(',') if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=['GET'], allow_headers=['*'])
app.include_router(health.router)
app.include_router(public.router)
