"""
FastAPI Main Application Entry Point
(Đã tái cấu trúc để tăng tính rõ ràng, ổn định và sử dụng logging)
"""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker 
from pymongo import MongoClient
from qdrant_client import QdrantClient

from config.settings import settings
from routers import chat, listings, schedule, admin

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def _connect_to_qdrant(app: FastAPI):
    try:
        app.state.qdrant_client = QdrantClient(
            host=settings.QDRANT_HOST, 
            port=settings.QDRANT_PORT,
        )
        logger.info(f"Qdrant client has been initialized (Host: {settings.QDRANT_HOST})")
    except Exception as e:
        logger.error(f"ERROR: Failed to initialize Qdrant client: {e}")

def _connect_to_sql(app: FastAPI):
    try:
        engine = create_engine(
            settings.SQL_DATABASE_URL,
            pool_pre_ping=True,  
            pool_size=10,     
            max_overflow=20
        )
        
        with engine.connect() as connection:
            pass 
        
        app.state.db_engine = engine
        app.state.db_session_factory = sessionmaker(
            autocommit=False, autoflush=False, bind=engine
        )

        db_name = settings.SQL_DATABASE_URL.split('/')[-1]
        logger.info(f"Created Engine/SessionLocal for PostgreSQL (DB: {db_name})")
    except Exception as e:
        logger.error(f"FATAL ERROR: Unable to connect to PostgreSQL: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("--- Server is starting up ---")
    
    _connect_to_qdrant(app)
    _connect_to_sql(app)
    
    logger.info("All services initialized. Application ready!")
    
    yield 
    
    logger.info("\n--- Server is off ---")
    
    if hasattr(app.state, 'qdrant_client'):
        app.state.qdrant_client.close()
        logger.info("Qdrant connection closed.")
    
    if hasattr(app.state, 'db_engine'):
        app.state.db_engine.dispose()
        logger.info("PostgreSQL connection closed.")
    
    logger.info("Cleaned up. Bye.!")

app = FastAPI(
    title="AI Real Estate Assistant API",
    description="API for smart real estate assistant.",
    version="1.0.0",
    lifespan=lifespan,
)

@app.get("/", tags=["Health Check"])
def read_root():
    return {"status": "ok", "message": "Welcome to the AI RealEstate API!"}