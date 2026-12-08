from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_FILES = [str(p) for p in (ROOT_DIR / ".env", ROOT_DIR / ".env.local") if p.exists()]


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./tiffintrack.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    WHATSAPP_TOKEN: str = ""
    PHONE_NUMBER_ID: str = ""
    VERIFY_TOKEN: str = "tiffintrack_verify_token"
    ALLOWED_PHONE_NUMBER: str = ""
    CRON_SECRET: str = ""
    JWT_SECRET: str = "tiffintrack-dev-secret-change-in-production"
    APP_URL: str = "https://tiffin-tracker-azure.vercel.app"

    model_config = SettingsConfigDict(
        env_file=ENV_FILES or ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def database_url_normalized(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def whatsapp_configured(self) -> bool:
        return bool(self.WHATSAPP_TOKEN and self.PHONE_NUMBER_ID)


settings = Settings()
