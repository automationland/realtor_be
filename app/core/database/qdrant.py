import logging
from fastapi import FastAPI
from qdrant_client import QdrantClient
from app.config.settings import settings

logger = logging.getLogger(__name__)
def connect_to_qdrant(app: FastAPI):
    try:
        app.state.qdrant_client = QdrantClient(
            host=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY
        )
        logger.info(f"Qdrant client has been initialized (Host: {settings.QDRANT_URL})")
    except Exception as e:
        logger.error(f"ERROR: Failed to initialize Qdrant client: {e}")

def close_qdrant_connection(app: FastAPI):
    try:
        if hasattr(app.state, "qdrant_client"):
            app.state.qdrant_client.close()
            logger.info("Qdrant client connection closed.")
    except Exception as e:
        logger.error(f"ERROR: Failed to close Qdrant client connection: {e}")