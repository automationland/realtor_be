import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ==================== API Keys ====================

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL_NAME = os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash")

# ==================== Database Configuration ====================

# Lấy thông tin kết nối Postgres từ .env
POSTGRES_USER = os.getenv("POSTGRES_USER")
POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
POSTGRES_SERVER = os.getenv("POSTGRES_SERVER")
POSTGRES_PORT = os.getenv("POSTGRES_PORT")
POSTGRES_DB = os.getenv("POSTGRES_DB")

SQL_DATABASE_URL = os.getenv("DATABASE_URL")

# Backwards-compatible alias: some libraries/tools expect `DATABASE_URL`
DATABASE_URL = os.getenv("DATABASE_URL", SQL_DATABASE_URL)
# Ensure both names reference the same value
SQL_DATABASE_URL = DATABASE_URL

# ==================== Qdrant Configuration ====================

QDRANT_CONFIG = {
    "url": os.getenv("QDRANT_URL", "http://localhost:6333"),
    "api_key": os.getenv("QDRANT_API_KEY", None),
    "collection_name": os.getenv("QDRANT_COLLECTION", "real_estate_ai")
}

# ==================== Security Configuration ====================

SECURITY = {
    "SECRET_KEY": os.getenv("SECURITY_SECRET_KEY"),
    "ALGORITHM": os.getenv("SECURITY_ALGORITHM", "HS256"),
    "ACCESS_TOKEN_EXPIRE_MINUTES": int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30)),
    "REFRESH_TOKEN_EXPIRE_MINUTES": int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", 60 * 24 * 7)), 
    "AUTH_DISABLED": (
        os.getenv("ENV", "dev") == "local"
        and os.getenv("AUTH_DISABLED", "false").lower() == "true"
    ),
} 

INTENT_FALLBACK_CASUAL= "Xin chào! Tôi là trợ lý ảo BĐS. Tôi có thể giúp gì cho bạn tìm kiếm nhà đất hôm nay?"

INTENT_RAW_PREVIEW_LIMIT = 240


PROPERTY_KEYWORDS = [
    "bán", "mua", "thuê", "cho thuê", "căn hộ", "nhà đất",
    "đất nền", "biệt thự", "phòng trọ", "văn phòng",
    "nhà phố", "condotel", "shophouse", "giá", "khu vực",
    "sổ đỏ", "pháp lý", "dự án", "chung cư"
]


