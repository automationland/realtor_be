from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='deploy/.env', extra='ignore')

    env: str = 'dev'
    log_level: str = 'INFO'
    database_url: str = 'postgresql+psycopg://realtor:realtor@localhost:5432/realtor'
    media_dir: str = '/data/media'
    google_sa_file: str = '/run/secrets/drive-sa.json'
    gemini_api_key: str = ''
    # Second key, used when the first one is out of quota.
    gemini_api_key_1: str = ''
    gemini_model: str = 'gemini-3.8-flash'
    qdrant_url: str = 'http://localhost:6335'
    qdrant_api_key: str = ''
    qdrant_faq_collection: str = 'realtor_faq_v1'
    qdrant_learning_questions_collection: str = 'realtor_ccmg_questions_v1'
    qdrant_learning_laws_collection: str = 'realtor_ccmg_laws_v1'
    embedding_model: str = 'AITeamVN/Vietnamese_Embedding'
    embedding_model_revision: str = 'dea33aa1ab339f38d66ae0a40e6c40e0a9249568'
    embedding_device: str = 'cpu'
    embedding_batch_size: int = 16
    knowledge_ingest_api_key: str = ''
    knowledge_upload_max_bytes: int = 25 * 1024 * 1024
    security_secret_key: str = 'replace_with_a_random_secret_at_least_32_bytes'
    security_algorithm: str = 'HS256'
    access_token_expire_minutes: int = 30
    refresh_token_expire_minutes: int = 60 * 24 * 7
    auth_disabled: bool = False
    property_qdrant_collection: str = 'real_estate_ai'
    tavily_api_key: str = ''
    web_search_providers: str = 'tavily'
    goong_api_key: str = ''
    cors_origins: str = ''
    web_search_ttl_days: int = 7
    web_search_max_results: int = 5
    web_listing_ttl_days: int = 14
    web_listing_save_on_search: bool = True
    web_refresh_providers: str = 'tavily'
    web_refresh_per_project: int = 8
    web_refresh_max_projects: int = 0
    jobs_timezone: str = 'Asia/Ho_Chi_Minh'
    nearby_radius_m: int = 3000
    nearby_rescan_days: int = 30
    nearby_scan_max_projects: int = 0
    nearby_scan_pause_s: float = 5.0
    route_cache_days: int = 30
    faq_draft_preview: bool = False
    # Small vision model for the yes/no "is this the unit's info poster" check in sync-unit-posters.
    poster_check_model: str = 'gemini-3.5-flash-lite'
    address_reader_model: str = 'gemini-3.5-flash-lite'
    # Tried in order when the main model is busy or out of free-tier quota (comma separated).
    address_reader_fallbacks: str = 'gemini-flash-lite-latest,gemini-3.1-flash-lite-preview'


@lru_cache
def get_settings() -> Settings:
    return Settings()
