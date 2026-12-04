"""Versioned, idempotent database migrations (Phase 1).

The app previously relied on ``create_all()`` only, which creates missing
TABLES but never adds a column to an existing table or backfills data —
so a database file created before an upgrade would crash on the new
columns (the old ``_ensure_added_columns`` in database.py patched this
for three columns). From Phase 1 on, schema changes ship as versioned
steps here:

- each step is recorded in the ``schema_migrations`` table once applied,
- steps are idempotent (safe to re-run on every startup),
- steps use only plain SQLAlchemy Core + inspector checks, so they work
  on both SQLite (dev / Vercel /tmp) and PostgreSQL.

``run_migrations(engine)`` is called from ``init_db()`` after
``create_all()``. New tables are created by ``create_all()`` itself;
migrations only add columns and backfill data.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import Column, DateTime, MetaData, String, Table, inspect, text
from sqlalchemy.engine import Engine

MIGRATION_TABLE = "schema_migrations"

# ---------------------------------------------------------------------------
# v1_phase1 — Phase 1 (trust + blood loop)
# - blood_donation_requests gains expires_at + reminder_sent_at.
# - lifecycle statuses change: "open" -> "pending", "matched" -> "contacted".
#   (create_all already creates the five new Phase 1 tables.)
# ---------------------------------------------------------------------------


def _add_column_if_missing(conn, table: str, column: str, coltype: str) -> None:
    inspector = inspect(conn)
    if table not in inspector.get_table_names():
        return
    columns = {c["name"] for c in inspector.get_columns(table)}
    if column not in columns:
        conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}"))


def _migrate_v1_phase1(conn) -> None:
    _add_column_if_missing(conn, "blood_donation_requests", "expires_at", "DATETIME")
    _add_column_if_missing(conn, "blood_donation_requests", "reminder_sent_at", "DATETIME")

    # Lifecycle rename (legacy values only — new rows already use the
    # Phase 1 statuses). Keep history rows untouched: they are a record.
    conn.execute(
        text(
            "UPDATE blood_donation_requests SET status = 'pending' "
            "WHERE status = 'open'"
        )
    )
    conn.execute(
        text(
            "UPDATE blood_donation_requests SET status = 'contacted' "
            "WHERE status = 'matched'"
        )
    )

    # Backfill expiry for active requests that have none: the required-by
    # date when set, otherwise 7 days after creation.
    rows = conn.execute(
        text(
            "SELECT id, required_at, created_at FROM blood_donation_requests "
            "WHERE expires_at IS NULL AND status IN "
            "('pending', 'matching', 'contacted')"
        )
    ).fetchall()
    for row_id, required_at, created_at in rows:
        if required_at is not None:
            expires = required_at
        elif created_at is not None:
            base = created_at
            if isinstance(base, str):
                base = datetime.fromisoformat(base)
            expires = base + timedelta(days=7)
        else:
            expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=7)
        if isinstance(expires, datetime):
            expires = expires.replace(tzinfo=None)
        conn.execute(
            text("UPDATE blood_donation_requests SET expires_at = :exp WHERE id = :id"),
            {"exp": expires, "id": row_id},
        )


# ---------------------------------------------------------------------------
# v1_phase2 — Phase 2 (healthcare ecosystem)
# - hospitals gains wheelchair_accessible (admin-entered access flag).
# - marketplace_items gains expires_at (30-day listing expiry, backfilled
#   from created_at + 30d for pre-existing items).
#   New Phase 2 tables come from create_all(); nothing else needs a column.
# ---------------------------------------------------------------------------


def _migrate_v1_phase2(conn) -> None:
    _add_column_if_missing(conn, "hospitals", "wheelchair_accessible", "BOOLEAN")
    _add_column_if_missing(conn, "marketplace_items", "expires_at", "DATETIME")

    rows = conn.execute(
        text(
            "SELECT id, created_at FROM marketplace_items "
            "WHERE expires_at IS NULL"
        )
    ).fetchall()
    for row_id, created_at in rows:
        if created_at is not None:
            base = created_at
            if isinstance(base, str):
                try:
                    base = datetime.fromisoformat(base)
                except ValueError:
                    base = datetime.now(timezone.utc).replace(tzinfo=None)
            expires = base + timedelta(days=30)
        else:
            expires = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=30)
        if isinstance(expires, datetime):
            expires = expires.replace(tzinfo=None)
        conn.execute(
            text("UPDATE marketplace_items SET expires_at = :exp WHERE id = :id"),
            {"exp": expires, "id": row_id},
        )


# ---------------------------------------------------------------------------
# v1_phase3 — Phase 3 (intelligence)
# - notification_preferences gains web_push (opt-in browser notifications).
# - health_reminders gains last_pushed_at (push dispatch de-duplication).
# - Backfill donation_logs from BloodDonorProfile.last_donation_date:
#   Phase 1's log-donation only stored the latest date, so a donor who
#   logged a donation before Phase 3 gets exactly one log row (their count
#   starts at 1, never inflated). Idempotent: only profiles with a date
#   and no existing log row for that donor are backfilled.
#   New Phase 3 tables (assistant_messages, push_subscriptions,
#   donation_logs) come from create_all(); nothing else needs a column.
# ---------------------------------------------------------------------------


def _migrate_v1_phase3(conn) -> None:
    _add_column_if_missing(conn, "notification_preferences", "web_push", "BOOLEAN")
    _add_column_if_missing(conn, "health_reminders", "last_pushed_at", "DATETIME")

    # Donation log backfill (only when the table already exists — on a
    # fresh database create_all() makes it empty and there is nothing to
    # backfill; on a pre-Phase 3 database the table was just created by
    # create_all() in init_db() before run_migrations() runs).
    tables = inspect(conn).get_table_names()
    if "donation_logs" in tables and "blood_donor_profiles" in tables:
        rows = conn.execute(
            text(
                "SELECT user_id, last_donation_date FROM blood_donor_profiles "
                "WHERE last_donation_date IS NOT NULL"
            )
        ).fetchall()
        for user_id, donation_date in rows:
            existing = conn.execute(
                text("SELECT COUNT(*) FROM donation_logs WHERE donor_id = :uid"),
                {"uid": user_id},
            ).scalar()
            if not existing:
                if isinstance(donation_date, str):
                    try:
                        donation_date = datetime.fromisoformat(donation_date)
                    except ValueError:
                        donation_date = datetime.now(timezone.utc).replace(tzinfo=None)
                if isinstance(donation_date, datetime):
                    donation_date = donation_date.replace(tzinfo=None)
                conn.execute(
                    text(
                        "INSERT INTO donation_logs (donor_id, donation_date, created_at) "
                        "VALUES (:uid, :d, :now)"
                    ),
                    {
                        "uid": user_id,
                        "d": donation_date,
                        "now": datetime.now(timezone.utc).replace(tzinfo=None),
                    },
                )


MIGRATIONS: list[tuple[str, callable]] = [
    ("v1_phase1", _migrate_v1_phase1),
    ("v1_phase2", _migrate_v1_phase2),
    ("v1_phase3", _migrate_v1_phase3),
]


def _applied_versions(conn) -> set[str]:
    inspector = inspect(conn)
    if MIGRATION_TABLE not in inspector.get_table_names():
        return set()
    rows = conn.execute(text(f"SELECT version FROM {MIGRATION_TABLE}")).fetchall()
    return {r[0] for r in rows}


def run_migrations(engine: Engine) -> list[str]:
    """Apply every pending migration; returns the versions just applied."""
    metadata = MetaData()
    migration_table = Table(
        MIGRATION_TABLE,
        metadata,
        Column("version", String(100), primary_key=True),
        Column("applied_at", DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None)),
    )
    applied: list[str] = []
    with engine.begin() as conn:
        metadata.create_all(conn, tables=[migration_table], checkfirst=True)
        done = _applied_versions(conn)
        for version, step in MIGRATIONS:
            if version in done:
                continue
            step(conn)
            conn.execute(
                text(
                    f"INSERT INTO {MIGRATION_TABLE} (version, applied_at) "
                    "VALUES (:version, :applied_at)"
                ),
                {
                    "version": version,
                    "applied_at": datetime.now(timezone.utc).replace(tzinfo=None),
                },
            )
            applied.append(version)
    return applied
