"""Core configuration loaded from environment."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    # LLM Configuration
    llm_provider: str = "nvidia"
    llm_model: str = "moonshotai/kimi-k2-instruct"
    llm_temperature: float = 0.7
    llm_max_tokens: int = 2048

    # API Keys
    openai_api_key: str = ""
    nvidia_api_key: str = ""
    groq_api_key: str = ""

    # Rate Limiting
    rate_limit_per_minute: int = 5
    rate_limit_per_session: int = 100

    # Database
    database_url: str = "sqlite+aiosqlite:///./legal_intake.db"


settings = Settings()
