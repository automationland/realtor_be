from fastapi import FastAPI

from app.infrastructure.logging import setup_logging
from app.interfaces.api import errors, health
from app.interfaces.api.public import routes as public

setup_logging()
app = FastAPI(title='Realtor AI', version='0.2.0')
errors.install(app)
app.include_router(health.router)
app.include_router(public.router)
