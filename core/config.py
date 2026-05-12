from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "sqlite+aiosqlite:///./safaqat.db"
    SYNC_DATABASE_URL: str = "sqlite:///./safaqat.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    FIREBASE_CREDENTIALS_PATH: str = "firebase-service-account.json"

    SCRAPE_INTERVAL_HOURS: int = 3
    PORTAL_BASE_URL: str = "https://www.marchespublics.gov.ma/mobile/index.php"
    PORTAL_SEARCH_PATH: str = "?page=entreprise.EntrepriseAdvancedSearch&WithCritere&item=9"
    CRAWL_DELAY_SECONDS: float = 2.5

    LOG_LEVEL: str = "INFO"


settings = Settings()
