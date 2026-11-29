from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "RuteKurir API"
    app_env: str = "development"
    database_url: str = (
        "postgresql+psycopg://rutekurir:rutekurir@localhost:5432/rutekurir"
    )
    cors_origins: str = "http://localhost:5173"
    # Provider selection. Defaults are the free, zero-signup stack:
    # geocoding=nominatim (OSM, no key), routing=osrm (public demo
    # server, no key), ocr=rapidocr (local, no key). Set a provider to
    # "ors" (free key, higher limits) or "google" (paid) to switch.
    geocoding_provider: str = "nominatim"
    routing_provider: str = "osrm"
    ocr_provider: str = "rapidocr"
    ors_api_key: str | None = None
    nominatim_base_url: str = "https://nominatim.openstreetmap.org/search"
    nominatim_user_agent: str = "RuteKurir/0.1 (courier route MVP)"
    osrm_base_url: str = "https://router.project-osrm.org"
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
