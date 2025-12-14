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
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")

# ==================== Qdrant Configuration ====================

QDRANT_CONFIG = {
    "url": os.getenv("QDRANT_URL", "http://localhost:6333"),
    "api_key": os.getenv("QDRANT_API_KEY", None),
    "collection_name": os.getenv("QDRANT_COLLECTION", "real_estate_ai")
}

SQL_DATABASE_URL: str

INTENT_FALLBACK_CASUAL= "Xin chào! Tôi là trợ lý ảo BĐS. Tôi có thể giúp gì cho bạn tìm kiếm nhà đất hôm nay?"

INTENT_RAW_PREVIEW_LIMIT = 240


PROPERTY_KEYWORDS = [
    "bán", "mua", "thuê", "cho thuê", "căn hộ", "nhà đất",
    "đất nền", "biệt thự", "phòng trọ", "văn phòng",
    "nhà phố", "condotel", "shophouse", "giá", "khu vực",
    "sổ đỏ", "pháp lý", "dự án", "chung cư"
]


