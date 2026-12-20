from pathlib import Path
from typing import List
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "WinterShift"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    JWT_SECRET_KEY: str = Field(default="dev-only-wintershift-insecure-secret-change-me")
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DATABASE_URL: str = Field(
        default="postgresql+psycopg://aryanprajapati@localhost:5432/wintershift"
    )

    WEATHER_PROVIDER: str = "open_meteo"
    WEATHER_BASE_URL: str = "https://api.open-meteo.com/v1/forecast"
    WEATHER_TIMEOUT_SECONDS: float = 8.0
    WEATHER_CACHE_TTL_SECONDS: int = 900

    AWS_REGION: str = "ap-south-1"
    AWS_ENDPOINT_URL: str = ""
    AWS_S3_BUCKET: str = "wintershift-artifacts-dev"
    AWS_SNS_TOPIC_ARN: str = ""
    AWS_CLOUDWATCH_LOG_GROUP: str = "/wintershift/backend"
    AWS_INTEGRATION_MODE: str = "local_audit"
    BEDROCK_MODEL_ID: str = ""
    ENABLE_BEDROCK_COPILOT: bool = False
    COPILOT_LLM_PROVIDER: str = ""  # "", "bedrock", "openai", "gemini"
    COPILOT_API_KEY: str = ""
    COPILOT_MODEL: str = ""

    ML_MODELS_DIR: Path = BASE_DIR / "ml_models"
    DATASETS_DIR: Path = BASE_DIR / "datasets"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
