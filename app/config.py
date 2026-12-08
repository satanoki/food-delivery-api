from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "food-delivery-api"
    app_env: str = "development"
    app_version: str = "1.0.0"
    http_port: int = Field(default=8080, ge=1, le=65535)
