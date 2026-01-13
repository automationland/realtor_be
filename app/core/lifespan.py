import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.core.database.postgreSql import connect_to_sql, close_sql_connection
from app.core.database.qdrant import connect_to_qdrant, close_qdrant_connection

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("--- Server is starting up ---")
    
    connect_to_qdrant(app)
    connect_to_sql(app)
    
    logger.info("All services initialized. Application ready!")
    
    yield 
    
    logger.info("\n--- Server is off ---")
    
    close_qdrant_connection(app)
    close_sql_connection(app)
    
    logger.info("Cleaned up. Goodbye.!")