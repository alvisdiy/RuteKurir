from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "RuteKurir API"
    app_env: str = "development"
    database_url: str = (
        "postgresql+psycopg://rutekurir:rutekurir@localhost:5432/rutekurir"
    )
    cors_origins: str = "http://localhost:5173"
    google_maps_api_key: str | None = None
    geocoding_timeout_seconds: float = 10.0
    routing_timeout_seconds: float = 15.0
    google_cloud_vision_api_key: str | None = None
    ocr_timeout_seconds: float = 15.0
    ocr_upload_dir: str = "uploads/receipts"
    ocr_max_file_bytes: int = 5 * 1024 * 1024
    jwt_secret_key: str = "change-me-in-production-use-long-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


settings = Settings()
