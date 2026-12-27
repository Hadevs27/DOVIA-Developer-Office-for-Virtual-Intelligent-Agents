"""Database backup, integrity verification, and restore (DOV-117).

Uses SQLite's online backup API so a consistent snapshot is produced even while
the runtime is writing (WAL mode). Restore refuses an invalid/corrupt backup and
keeps a rolling copy of the current database before replacing it.
"""
from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import Settings, get_settings

REQUIRED_TABLES = {"projects", "workflows", "tasks", "agent_configs", "provider_configs"}


class BackupError(Exception):
    pass


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_integrity(db_path: Path, *, require_tables: bool = True) -> dict[str, Any]:
    path = Path(db_path)
    if not path.is_file():
        raise BackupError(f"Database tidak ditemukan: {path}")
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            result = conn.execute("PRAGMA integrity_check").fetchall()
            integrity = [row[0] for row in result]
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
        finally:
            conn.close()
    except sqlite3.DatabaseError as exc:
        raise BackupError(f"File bukan database SQLite valid: {exc}") from exc
    ok = integrity == ["ok"]
    if ok and require_tables and not REQUIRED_TABLES <= tables:
        missing = sorted(REQUIRED_TABLES - tables)
        raise BackupError(f"Backup tidak memiliki tabel wajib: {', '.join(missing)}")
    return {"ok": ok, "integrity": integrity, "tables": sorted(tables)}


def backup_database(settings: Settings | None = None, dest_dir: str | Path | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    source = settings.db_path
    if not source.is_file():
        raise BackupError(f"Database belum ada: {source}")
    out_dir = Path(dest_dir) if dest_dir else settings.data_dir / "backups"
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    dest = out_dir / f"dovia-{stamp}.db"
    n = 1
    while dest.exists():
        dest = out_dir / f"dovia-{stamp}-{n}.db"
        n += 1
    # Online backup API produces a consistent copy (includes WAL contents)
    src_conn = sqlite3.connect(str(source))
    dst_conn = sqlite3.connect(str(dest))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()
    info = check_integrity(dest)
    if not info["ok"]:
        dest.unlink(missing_ok=True)
        raise BackupError("Backup gagal verifikasi integritas")
    return {"path": str(dest), "bytes": dest.stat().st_size, "sha256": _sha256(dest),
            "created_at": datetime.now(timezone.utc).isoformat()}


def restore_database(backup_path: str | Path, settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    src = Path(backup_path)
    info = check_integrity(src)  # validates file is SQLite + required tables
    if not info["ok"]:
        raise BackupError(f"Backup rusak: {info['integrity']}")
    settings.ensure_dirs()
    target = settings.db_path
    # Keep a safety copy of current DB before restoring
    safety = None
    if target.exists() and target.stat().st_size > 0:
        try:
            safety = backup_database(settings)["path"]
        except Exception:
            safety = None
    tmp = target.with_suffix(".restore.tmp")
    safe_conn = sqlite3.connect(str(src))
    out_conn = sqlite3.connect(str(tmp))
    try:
        safe_conn.backup(out_conn)
    finally:
        out_conn.close()
        safe_conn.close()
    # Remove WAL/SHM so stale pages cannot corrupt the restored database
    for suffix in ("-wal", "-shm"):
        Path(str(target) + suffix).unlink(missing_ok=True)
    tmp.replace(target)
    check_integrity(target)
    return {"restored_from": str(src), "database": str(target), "safety_backup": safety}
