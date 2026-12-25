"""
database.py — Connects FastAPI to our SQLite database using SQLAlchemy.

Why SQLite + SQLAlchemy?
- SQLite needs zero server setup (it's a single file: `backend/data/anvay.db`).
- SQLAlchemy lets us write clean Python classes instead of fragile raw SQL strings,
  making it easy to switch to PostgreSQL later in production.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

# `check_same_thread=False` is required for SQLite when used with FastAPI.
connect_args = {"check_same_thread": False} if settings.DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(settings.DATABASE_URL, connect_args=connect_args, future=True)


# Ensure SQLite actually enforces FOREIGN KEY constraints (off by default in SQLite!)
@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, connection_record):
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)

# All database table classes in models.py inherit from Base.
Base = declarative_base()


def get_db():
    """FastAPI dependency: opens one DB session per request and always closes it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
