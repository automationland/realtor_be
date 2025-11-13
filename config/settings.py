"""
Settings - Application configuration

Loads configuration from environment variables
"""

import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ==================== API Keys ====================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# ==================== Qdrant Configuration ====================

QDRANT_CONFIG = {
    "url": os.getenv("QDRANT_URL", "http://localhost:6333"),
    "api_key": os.getenv("QDRANT_API_KEY", None),
    "collection_name": os.getenv("QDRANT_COLLECTION", "real_estate_ai")
}

SQL_DATABASE_URL: str
