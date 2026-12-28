"""SiteSphere environment configuration."""
import os
import shutil
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parents[2]  # backend/
BASE_DIR = Path(__file__).resolve().parents[3]     # repo root
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"))


def _resolve_default_sqlite_url() -> str:
    """Resolve pre-seeded SQLite DB; copy to /tmp on read-only serverless runtimes (Vercel)."""
    candidates = [
        BACKEND_DIR / "sitesphere.db",
        BASE_DIR / "sitesphere.db",
    ]
    bundled = next((p for p in candidates if p.exists() and p.stat().st_size > 10000), candidates[0])
    if IS_VERCEL:
        tmp_db = Path("/tmp/sitesphere.db")
        if bundled.exists() and (not tmp_db.exists() or tmp_db.stat().st_size < 10000):
            shutil.copy2(bundled, tmp_db)
        return f"sqlite:///{tmp_db.as_posix()}"
    return f"sqlite:///{bundled.as_posix()}"


class Settings(BaseSettings):
    PROJECT_NAME: str = "SiteSphere"
    PROJECT_TAGLINE: str = "Find the Right Location. Build the Next Successful Store."
    API_V1_PREFIX: str = "/api"
    ENVIRONMENT: str = "production" if IS_VERCEL else "development"

    # Database: PostgreSQL+PostGIS in Docker/production, SQLite fallback locally & on Vercel
    DATABASE_URL: str = _resolve_default_sqlite_url()

    # Security
    SECRET_KEY: str = "sitesphere-dev-change-in-production-9f4c2e1b8a7d6c5e4f3a2b1c"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    JWT_ALGORITHM: str = "HS256"

    # CORS
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://localhost:80"

    # Storage paths (use writable /tmp on Vercel serverless)
    MAX_UPLOAD_SIZE_MB: int = 25
    UPLOAD_DIR: str = "/tmp/sitesphere_uploads" if IS_VERCEL else str(BASE_DIR / "datasets" / "uploads")
    REPORTS_DIR: str = "/tmp/sitesphere_reports" if IS_VERCEL else str(BASE_DIR / "datasets" / "reports")
    MODELS_DIR: str = "/tmp/sitesphere_models" if IS_VERCEL else str(BASE_DIR / "datasets" / "models")
    DATASETS_DIR: str = str(BASE_DIR / "datasets")

    # Geography strictly restricted to Bengaluru, Karnataka, India
    SUPPORTED_CITY: str = "Bengaluru"
    SUPPORTED_STATE: str = "Karnataka"
    SUPPORTED_COUNTRY: str = "India"
    DEFAULT_MAP_LAT: float = 12.9716
    DEFAULT_MAP_LON: float = 77.5946
    DEFAULT_MAP_ZOOM: int = 11

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.DATABASE_URL.startswith("postgresql") or self.DATABASE_URL.startswith("postgres")

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
