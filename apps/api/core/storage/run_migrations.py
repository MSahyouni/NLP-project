"""
تشغيل هجرات SQL عند بدء التطبيق (PostgreSQL فقط).
Run SQL migrations from migrations/ folder on startup.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from sqlalchemy import text

logger = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).resolve().parent.parent.parent / "migrations"


def run_migrations(engine) -> int:
    """
    Run all .sql files in migrations/ that have not been applied yet.
    Uses table schema_migrations (migration_id, applied_at).
    Only runs when dialect is PostgreSQL (SQL files use PostgreSQL syntax).
    Returns number of migrations applied.
    """
    try:
        dialect_name = engine.dialect.name
    except Exception:
        return 0
    if dialect_name != "postgresql":
        logger.debug("Migrations skipped (not PostgreSQL)")
        return 0

    migrations_dir = MIGRATIONS_DIR
    if not migrations_dir.is_dir():
        logger.warning("Migrations dir not found: %s", migrations_dir)
        return 0

    sql_files = sorted(f for f in migrations_dir.iterdir() if f.suffix == ".sql" and f.name[0].isdigit())
    if not sql_files:
        return 0

    applied = 0
    with engine.connect() as conn:
        # Create schema_migrations table if not exists
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                migration_id VARCHAR(255) PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
        """))
        conn.commit()

        for path in sql_files:
            migration_id = path.name
            try:
                row = conn.execute(
                    text("SELECT 1 FROM schema_migrations WHERE migration_id = :id"),
                    {"id": migration_id},
                ).fetchone()
                if row:
                    continue
            except Exception as e:
                logger.warning("Check migration %s: %s", migration_id, e)
                continue

            try:
                content = path.read_text(encoding="utf-8", errors="replace")
                # Execute the entire migration file as a single transaction
                conn.execute(text(content))
                conn.execute(
                    text("INSERT INTO schema_migrations (migration_id) VALUES (:id) ON CONFLICT (migration_id) DO NOTHING"),
                    {"id": migration_id},
                )
                conn.commit()
                applied += 1
                logger.info("Applied migration: %s", migration_id)
            except Exception as e:
                logger.warning("Failed to apply migration %s: %s", migration_id, e)
                conn.rollback()

    return applied
