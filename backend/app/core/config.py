from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    app_name: str = "小学学习打印助手"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./study_print.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    private_storage_dir: str = "./storage"
    chinese_font_path: str = r"C:\Windows\Fonts\simhei.ttf"
    pdf_expire_minutes: int = 30
    admin_jwt_secret: str = "development-only-change-before-production"
    admin_token_minutes: int = 60
    admin_username: str = ""
    admin_password_hash: str = ""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def require_production_jwt_secret(self):
        if self.environment.lower() in {"prod", "production"}:
            if self.admin_jwt_secret in {
                "development-only-change-before-production",
                "replace-with-a-long-random-production-secret",
            } or len(self.admin_jwt_secret) < 32:
                raise ValueError("Production requires an ADMIN_JWT_SECRET of at least 32 characters")
        return self


settings = Settings()
