from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    database_url: str = "postgresql://financeuser:financepass@localhost:5432/financedb"
    redis_url: str = "redis://localhost:6379"
    secret_key: str = "your-secret-key-change-in-production-make-it-long-and-random"
    debug: bool = True
    
    # JWT Settings — 365 day expiry so logins persist across rebuilds
    jwt_secret_key: str = "your-jwt-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 525600  # 365 days
    
    # API Keys
    zillow_api_key: str = ""
    redfin_api_key: str = ""
    ebay_api_key: str = ""
    
    class Config:
        env_file = ".env"
        case_sensitive = False


@lru_cache()
def get_settings():
    return Settings()

