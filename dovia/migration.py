"""Alembic migration runner (PRD §20/§22.2, DOV-023).

Migrations live inside the package so installed wheels can upgrade the DB.
Existing databases created before Alembic was introduced (tables present but no
`alembic_version`) are stamped at head instead of failing.
"""
from __future__ import annotations

import shutil
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def _config(db_path: Path) -> Config:
    cfg = Config()
    cfg.set_main_option("script_location", str(MIGRATIONS_DIR))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    return cfg


def _has_table(db_path: Path, table: str) -> bool:
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        return row is not None
    finally:
        conn.close()


def _has_column(db_path: Path, table: str, column: str) -> bool:
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
        return any(row[1] == column for row in rows)
    finally:
        conn.close()


def head_revision() -> str | None:
    script = ScriptDirectory.from_config(_config(Path(":memory:")))
    return script.get_current_head()


def current_revision(db_path: Path) -> str | None:
    if not db_path.exists():
        return None
    engine = create_engine(f"sqlite:///{db_path}")
    try:
        with engine.connect() as conn:
            ctx = MigrationContext.configure(conn)
            return ctx.get_current_revision()
    finally:
        engine.dispose()


def run_migrations(db_path: Path) -> str | None:
    """Upgrade the SQLite database to head. Returns current revision."""
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    cfg = _config(db_path)
    if db_path.exists() and db_path.stat().st_size > 0:
        # Backup before any schema upgrade. Use the SQLite online backup API so
        # committed pages still sitting in the WAL file are included.
        backup = db_path.with_name(db_path.name + ".pre-migrate.bak")
        try:
            src_conn = sqlite3.connect(db_path)
            try:
                dst_conn = sqlite3.connect(backup)
                try:
                    src_conn.backup(dst_conn)
                finally:
                    dst_conn.close()
            finally:
                src_conn.close()
        except (OSError, sqlite3.Error):
            try:
                shutil.copy2(db_path, backup)
            except OSError:
                pass
        if _has_table(db_path, "projects") and not _has_table(db_path, "alembic_version"):
            # Legacy DBs created via create_all already contain all current columns;
            # older DBs missing the workflow run columns need the pending migration
            # applied instead of being stamped straight to head.
            if (
                _has_table(db_path, "workflows")
                and not _has_column(db_path, "workflows", "control_action")
            ):
                command.stamp(cfg, "c4a1e9f7b2d0")
            else:
                command.stamp(cfg, "head")
    command.upgrade(cfg, "head")
    return current_revision(db_path)
