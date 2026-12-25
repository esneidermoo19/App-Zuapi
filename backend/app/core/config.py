from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    storage_dir: str = "storage"
    max_upload_mb: int = 50
    max_files_per_job: int = 20
    # Seguridad (specs/000-constitution.es.md, "Seguridad de archivos subidos").
    max_concurrent_jobs: int = 2
    tool_timeout_seconds: int = 180
    max_image_pixels: int = 50_000_000
    max_unpacked_mb: int = 200
    max_compression_ratio: int = 100
    max_pdf_pages: int = 1000
    file_ttl_minutes: int = 30
    cors_origins: list[str] = ["http://localhost:5173"]


settings = Settings()
