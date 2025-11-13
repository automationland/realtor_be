"""
Settings - Configuration from environment variables
API keys, database configs, etc.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import SecretStr 

class Settings(BaseSettings):
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    
    QDRANT_URL: str
    QDRANT_API_KEY: str
    QDRANT_COLLECTION: str
    SQL_DATABASE_URL: str

    gemini_api_key: SecretStr
    google_service_account_file: str
    google_spreadsheet_id: str


try:
    settings = Settings()
except Exception as e:
    print(f"FATAL ERROR: Failed to load configuration. Check .env file!")
    print(f"Error details: {e}")
    raise