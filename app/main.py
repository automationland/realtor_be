from fastapi import FastAPI

from app.infrastructure.logging import setup_logging
from app.interfaces.api import health

setup_logging()
app = FastAPI(title='Realtor AI', version='0.1.0')
app.include_router(health.router)
