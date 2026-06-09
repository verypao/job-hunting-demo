from __future__ import annotations

from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from defaults and optional .env values."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="JOBHUNT_",
        extra="ignore",
    )

    search_keywords: list[str] = Field(default_factory=lambda: ["AI", "CV", "具身智能"])
    cities: list[str] = Field(default_factory=lambda: ["北京", "上海", "深圳", "杭州"])
    pages_per_site: int = Field(default=2, ge=1, le=10)
    min_delay_seconds: int = Field(default=3, ge=0)
    max_delay_seconds: int = Field(default=8, ge=1)

    database_path: Path = Path("data/jobhunt.sqlite")
    profile_path: Path = Path("config/profile.md")

    llm_api_key: str = ""
    llm_base_url: str = "OpenAI-compatible API endpoint"
    llm_model: str = "deepseek-chat"

    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_app_token: str = ""
    feishu_table_id: str = ""

    @model_validator(mode="after")
    def validate_delay_window(self) -> "Settings":
        if self.max_delay_seconds < self.min_delay_seconds:
            raise ValueError("max_delay_seconds must be greater than or equal to min_delay_seconds")
        return self


def load_settings() -> Settings:
    return Settings()


def load_profile(settings: Settings | None = None) -> str:
    resolved_settings = settings or load_settings()
    return resolved_settings.profile_path.read_text(encoding="utf-8")
