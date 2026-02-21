from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')

    app_env: str = 'development'
    app_host: str = '0.0.0.0'
    app_port: int = 8000
    app_base_url: str = 'http://localhost:8000'

    database_url: str
    redis_url: str = 'redis://localhost:6379/0'

    secret_key: str
    token_encryption_key: str

    intuit_client_id: str = ''
    intuit_client_secret: str = ''
    intuit_redirect_uri: str = 'http://localhost:8000/auth/callback'
    intuit_environment: str = 'sandbox'
    intuit_webhook_verifier_token: str = ''


@lru_cache
def get_settings() -> Settings:
    return Settings()
