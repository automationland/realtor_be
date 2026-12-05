from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    env: str = 'dev'
    log_level: str = 'INFO'
    database_url: str = 'postgresql+psycopg://realtor:realtor@localhost:5432/realtor'
    media_dir: str = '/data/media'
    google_sa_file: str = '/run/secrets/drive-sa.json'
    gemini_api_key: str = ''
    tavily_api_key: str = ''
    cors_origins: str = ''
    web_search_ttl_days: int = 7
    web_search_max_results: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
