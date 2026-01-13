import logging
from fastapi import FastAPI
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config.settings import settings

logger = logging.getLogger(__name__)

def connect_to_sql(app: FastAPI):
    try:
        engine = create_engine(settings.SQL_DATABASE_URL)
        app.state.db_engine = engine
        app.state.db_session_factory = sessionmaker(
            autocommit=False, autoflush=False, bind=engine
        )
        
        db_name = settings.SQL_DATABASE_URL.split('/')[-1]
        logger.info(f"Created Engine/SessionLocal for PostgreSQL (DB: {db_name})")
    except Exception as e:
        logger.error(f"FATAL ERROR: Unable to connect to PostgreSQL: {e}")

def close_sql_connection(app: FastAPI):
    try:
        if hasattr(app.state, "db_engine"):
            app.state.db_engine.dispose()
            logger.info("PostgreSQL connection closed.")
    except Exception as e:
        logger.error(f"ERROR: Failed to close PostgreSQL connection: {e}")