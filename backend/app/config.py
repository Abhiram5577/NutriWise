"""Application configuration loaded from environment variables."""

import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

# Load .env from backend directory
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)


class Settings:
    """Application settings sourced from environment variables."""

    # Database
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/nutriwise"
    )

    # SQLite dev fallback database path when PostgreSQL is unavailable
    SQLITE_FALLBACK_URL: str = f"sqlite:///{(Path(__file__).resolve().parent.parent / 'nutriwise_dev.db').as_posix()}"

    # Security
    _raw_secret: str = os.getenv("SECRET_KEY", "").strip()
    # Insecure defaults to guard against
    _insecure_defaults = {
        "",
        "dev-secret-key-change-in-production",
        "change-this-to-a-random-secret-key-in-production",
        "secret",
    }
    
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").lower()
    
    if _raw_secret in _insecure_defaults:
        if ENVIRONMENT == "production":
            raise RuntimeError(
                "CRITICAL SECURITY HAZARD: SECRET_KEY is set to a default or empty value in production. "
                "You must supply a cryptographically strong 256-bit random key."
            )
        # In development, generate an ephemeral or use a consistent dev secret
        SECRET_KEY: str = "nutriwise-dev-secure-key-9d8a3f81e2b547c9a1d3f8e7a6b4c2d0"
    else:
        SECRET_KEY: str = _raw_secret

    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(
        os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7")
    )

    # Nutrition API (USDA FoodData Central)
    USDA_API_KEY: str = os.getenv("USDA_API_KEY", "").strip() or "DEMO_KEY"
    USDA_API_URL: str = os.getenv("USDA_API_URL", "https://api.nal.usda.gov/fdc/v1/foods/search")

    # CORS Origins (comma-separated)
    _raw_cors: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    )
    CORS_ORIGINS: list[str] = [o.strip() for o in _raw_cors.split(",") if o.strip()]


settings = Settings()
