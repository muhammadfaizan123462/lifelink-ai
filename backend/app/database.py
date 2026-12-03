"""Database setup: engine/session from DATABASE_URL (default SQLite).

Works on SQLite locally and PostgreSQL via DATABASE_URL. No Postgres-only
types are used anywhere in the models.
"""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./lifelink.db")

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """FastAPI dependency: yields a session, closes it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables (no migrations in this demo)."""
    # Import models so their tables are registered on Base.metadata.
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_added_columns()
    # Phase 1 on: versioned migrations (columns + data backfills).
    from app.migrations import run_migrations

    run_migrations(engine)


# Columns added to EXISTING tables after the first release. create_all()
# creates missing TABLES but never adds a column to a table that already
# exists, so a database file created before this upgrade would otherwise
# crash on startup the first time the new columns are queried (the
# community backfill in seed.py does exactly that). These ALTERs are
# additive, idempotent, and safe to run on every startup; they use only
# plain column types that work on both SQLite and PostgreSQL.
_ADDED_COLUMNS = (
    ("community_posts", "community_id", "INTEGER"),
    ("community_posts", "group_id", "INTEGER"),
    ("organ_consents", "donation_intent", "VARCHAR(20)"),
)


def _ensure_added_columns():
    from sqlalchemy import inspect, text

    with engine.begin() as conn:
        inspector = inspect(conn)
        existing_tables = set(inspector.get_table_names())
        for table, column, coltype in _ADDED_COLUMNS:
            if table not in existing_tables:
                continue
            columns = {c["name"] for c in inspector.get_columns(table)}
            if column not in columns:
                conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")
                )


def db_kind() -> str:
    if DATABASE_URL.startswith("postgres"):
        return "postgres"
    return "sqlite"
