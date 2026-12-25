"""
config.py — Loads environment variables from `.env` safely.

Why this file exists:
Instead of writing secret keys or file paths inside our code, we keep them in
`backend/.env` (which is ignored by Git) and read them from one central place.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base folder: backend/
BASE_DIR = Path(__file__).resolve().parent.parent

# Load variables from backend/.env into the process environment
load_dotenv(BASE_DIR / ".env")


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "Anvay API")
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")

    # Gemini / Google AI Studio
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
    GEMINI_INTERACTIONS_URL: str = os.getenv(
        "GEMINI_INTERACTIONS_URL",
        "https://generativelanguage.googleapis.com/v1beta/interactions",
    )

    # JWT Authentication
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "dev-only-change-me")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    JWT_EXPIRE_MINUTES: int = int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))

    # Database & Private Upload Storage
    _raw_db_url: str = os.getenv("DATABASE_URL", "")
    DATA_DIR: Path = BASE_DIR / "data"
    if _raw_db_url.startswith("sqlite:///./"):
        _rel_db = _raw_db_url.replace("sqlite:///./", "", 1)
        DATABASE_URL: str = f"sqlite:///{(BASE_DIR / _rel_db).resolve().as_posix()}"
    else:
        DATABASE_URL: str = _raw_db_url or f"sqlite:///{(BASE_DIR / 'data' / 'anvay.db').as_posix()}"
    UPLOAD_DIR: Path = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "data" / "uploads")))
    if not UPLOAD_DIR.is_absolute():
        UPLOAD_DIR = (BASE_DIR / UPLOAD_DIR).resolve()

    # CORS Origins (Expo Web / mobile testing)
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:8081,http://localhost:19006,http://localhost:3000",
        ).split(",")
        if origin.strip()
    ]


settings = Settings()

# Make sure data folders exist on startup (kept private & ignored by Git)
settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
settings.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
