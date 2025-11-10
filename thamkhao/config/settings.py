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

# ==================== MongoDB Configuration ====================

MONGODB_CONFIG = {
    "uri": os.getenv("MONGODB_URI", "mongodb://localhost:27017"),
    "database_name": os.getenv("MONGODB_DB", "real_estate_db")
}

# ==================== Google Sheets Configuration ====================

GOOGLE_SHEETS_CONFIG = {
    "service_account_file": os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "service-account.json"),
    "spreadsheet_id": os.getenv("GOOGLE_SPREADSHEET_ID", ""),
    "sheet_name": os.getenv("GOOGLE_SHEET_NAME", "Sheet1")
}

# ==================== Google Calendar Configuration ====================

GOOGLE_CALENDAR_CONFIG = {
    "credentials_file": os.getenv("GOOGLE_CALENDAR_CREDENTIALS", "credentials.json"),
    "token_file": os.getenv("GOOGLE_CALENDAR_TOKEN", "token.json"),
    "calendar_id": os.getenv("GOOGLE_CALENDAR_ID", "primary")
}

# ==================== Authentication Configuration ====================

AUTH_CONFIG = {
    "secret_key": os.getenv("SECRET_KEY", "your-secret-key-change-in-production"),
    "algorithm": os.getenv("ALGORITHM", "HS256"),
    "access_token_expire_minutes": int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
}

# ==================== Application Configuration ====================

APP_CONFIG = {
    "environment": os.getenv("ENVIRONMENT", "development"),
    "debug": os.getenv("DEBUG", "True").lower() == "true",
    "log_level": os.getenv("LOG_LEVEL", "INFO"),
    "api_version": "1.0.0"
}

# ==================== CORS Configuration ====================

CORS_CONFIG = {
    "allow_origins": os.getenv("CORS_ORIGINS", "*").split(","),
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"]
}

# ==================== Column Mappings ====================

# Standardized field names to Google Sheets column names
COLUMN_MAPPINGS = {
    "ma_can": "MÃ CĂN",
    "toa": "TÒA",
    "tang": "TẦNG",
    "can": "CĂN",
    "so_phong_ngu": "SỐ PHÒNG NGỦ",
    "so_phong_wc": "SỐ PHÒNG WC",
    "khach_hang": "KHÁCH HÀNG",
    "dien_thoai": "ĐIỆN THOẠI",
    "mang_vien_thong": "MẠNG VIỄN THÔNG",
    "huong": "HƯỚNG",
    "view": "VIEW",
    "dien_tich": "DIỆN TÍCH",
    "ngay_update": "NGÀY UPDATE",
    "nhu_cau": "NHU CẦU",
    "noi_that": "NỘI THẤT",
    "gia_net": "GIÁ NET (TRIỆU)",
    "gia_ban": "GIÁ BÁN (TRIỆU)",
    "gia_bao_khach": "GIÁ BÁO KHÁCH (TRIỆU)",
    "gia_thue": "GIÁ THUÊ (TRIỆU)",
    "ghi_chu": "GHI CHÚ",
}

# ==================== NLU Configuration ====================

NLU_CONFIG = {
    "intent_confidence_threshold": 0.5,
    "slot_extraction_mode": "hybrid",  # rule_based, ml, hybrid
    "context_window_size": 5,
    "enable_context_merger": True
}

