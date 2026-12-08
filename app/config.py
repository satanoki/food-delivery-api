from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8-sig", hide_input_in_errors=True
    )

    app_name: str = "food-delivery-api"
    app_env: str = "development"
    app_version: str = "1.0.0"
    http_port: int = Field(default=8080, ge=1, le=65535)
    db_host: str | None = None
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_user: str | None = None
    db_password: SecretStr | None = None
    db_name: str | None = None
    db_max_conns: int = Field(default=10, ge=1)
    db_host_port: int = Field(default=5432, ge=1, le=65535)

    @model_validator(mode="after")
    def require_database_credentials(self) -> "Settings":
        required = {
            "db_host": self.db_host,
            "db_user": self.db_user,
            "db_password": self.db_password.get_secret_value() if self.db_password else None,
            "db_name": self.db_name,
        }
        database_fields = required.keys() | {"db_port", "db_max_conns"}
        if self.model_fields_set & database_fields:
            missing = [key.upper() for key, value in required.items() if not value or not value.strip()]
            if missing:
                raise ValueError(f"Database configuration requires {', '.join(missing)}")
        return self
