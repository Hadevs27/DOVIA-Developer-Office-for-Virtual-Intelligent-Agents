"""DOVIA CLI (Typer): start / stop / status / doctor / config / version."""
from __future__ import annotations

import json
import os
import socket
import sys
from pathlib import Path

import typer
import uvicorn

from . import __version__
from .config import get_settings
from .procutil import pid_alive as _pid_alive
from .procutil import process_start_id, terminate_pid

app = typer.Typer(help="DOVIA — Developer Office for Virtual Intelligent Agents", no_args_is_help=True)


def _pid_file() -> Path:
    return get_settings().data_dir / "dovia.pid"


def _read_pid_record() -> dict | None:
    p = _pid_file()
    if not p.exists():
        return None
    try:
        raw = p.read_text(encoding="utf-8").strip()
        if raw.startswith("{"):
            data = json.loads(raw)
            return data if isinstance(data, dict) else None
        parts = raw.split()
        port = int(parts[1]) if len(parts) > 1 else None
        host = parts[2] if len(parts) > 2 else "127.0.0.1"
        return {"pid": int(parts[0]), "port": port, "host": host}
    except Exception:
        return None


def _pid_owned(record: dict | None) -> int | None:
    """Return the PID only if it is alive and still the process DOVIA started."""
    if not record:
        return None
    try:
        pid = int(record.get("pid", 0) or 0)
    except (TypeError, ValueError):
        return None
    if pid <= 0 or not _pid_alive(pid):
        return None
    saved = record.get("start_id")
    if saved:
        current = process_start_id(pid)
        if current is None or current != saved:
            return None  # PID was reused by another program
    return pid


def _read_pid() -> int | None:
    return _pid_owned(_read_pid_record())


def _running_port(default: int) -> int:
    rec = _read_pid_record() or {}
    return int(rec.get("port") or default)


def _write_pid_record(pid: int, port: int, host: str) -> None:
    _pid_file().write_text(
        json.dumps({"pid": pid, "port": port, "host": host, "start_id": process_start_id(pid)}),
        encoding="utf-8",
    )


def _port_free(port: int, host: str = "127.0.0.1") -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        # On Windows SO_REUSEADDR lets bind() succeed on an already-used port.
        if sys.platform != "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def _pick_port(preferred: int, auto: bool) -> int:
    if _port_free(preferred):
        return preferred
    if auto:
        for port in range(preferred + 1, preferred + 50):
            if _port_free(port):
                return port
    raise typer.BadParameter(
        f"Port {preferred} sudah dipakai. Jalankan `dovia start --port <port-lain>` atau `--auto-port`."
    )


@app.command()
def start(
    port: int = typer.Option(0, help="Port UI (0 = dari config, default 3000)"),
    auto_port: bool = typer.Option(False, "--auto-port", help="Pilih port berikutnya yang free jika port terpakai"),
    host: str = typer.Option("", help="Bind host (default 127.0.0.1; harus loopback)"),
):
    """Start DOVIA local runtime (FastAPI + dashboard)."""
    settings = get_settings()
    settings.ensure_dirs()
    pid = _read_pid()
    if pid:
        running_port = _running_port(settings.port)
        typer.echo(f"DOVIA sudah berjalan (pid {pid}) di http://{settings.host}:{running_port}")
        raise typer.Exit(code=1)
    wanted_port = port or settings.port
    chosen = _pick_port(wanted_port, auto_port)
    chosen_host = host or settings.host
    if chosen != wanted_port:
        typer.echo(f"Port {wanted_port} terpakai, memakai port {chosen}.")
    if chosen_host not in ("127.0.0.1", "localhost", "::1"):
        typer.echo("DOVIA hanya boleh bind ke loopback (127.0.0.1).", err=True)
        raise typer.Exit(code=2) from None

    _write_pid_record(os.getpid(), chosen, chosen_host)
    # Ensure the in-process app reports the actually bound port/host
    os.environ["DOVIA_PORT"] = str(chosen)
    os.environ["DOVIA_HOST"] = chosen_host
    from .config import get_settings as _gs

    _gs.cache_clear()
    typer.echo(f"DOVIA v{__version__} — Developer Office for Virtual Intelligent Agents")
    typer.echo(f"Dashboard: http://{chosen_host}:{chosen}/")
    typer.echo(f"Data dir : {settings.data_dir}")
    typer.echo("Tekan Ctrl+C untuk berhenti.\n")
    try:
        from .api import create_app

        uvicorn.run(
            create_app(),
            host=chosen_host,
            port=chosen,
            log_level=settings.log_level,
        )
    finally:
        try:
            if _read_pid() == os.getpid():
                _pid_file().unlink(missing_ok=True)
        except Exception:
            pass


@app.command()
def stop():
    """Stop DOVIA runtime that was started by `dovia start`."""
    record = _read_pid_record()
    if not record:
        typer.echo("DOVIA tidak sedang berjalan (tidak ada pid file).")
        raise typer.Exit(code=1)
    pid = _pid_owned(record)
    if not pid:
        typer.echo(f"Proses {record.get('pid')} tidak berjalan atau PID sudah dipakai proses lain; membersihkan pid file.")
        _pid_file().unlink(missing_ok=True)
        raise typer.Exit(code=0)
    try:
        terminate_pid(pid, timeout=3.0)
    except OSError as exc:
        typer.echo(f"Gagal menghentikan proses: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    _pid_file().unlink(missing_ok=True)
    typer.echo(f"DOVIA dihentikan (pid {pid}).")


@app.command()
def status():
    """Show runtime status."""
    import httpx

    settings = get_settings()
    pid = _read_pid()
    running = bool(pid and _pid_alive(pid))
    port = _running_port(settings.port) if running else settings.port
    typer.echo(f"Runtime process : {'running' if running else 'stopped'}" + (f" (pid {pid})" if running else ""))
    typer.echo(f"UI URL          : http://{settings.host}:{port}/")
    typer.echo(f"Database        : {settings.db_path} ({'ada' if settings.db_path.exists() else 'belum ada'})")
    try:
        r = httpx.get(f"http://{settings.host}:{port}/api/status", timeout=2)
        data = r.json()
        typer.echo(f"API health      : ok (v{data.get('version')})")
        typer.echo(f"Projects        : {data.get('projects')} | Workflows: {data.get('workflows')}")
        typer.echo(f"Agents          : {', '.join(a['role'] + '=' + str(a['enabled']) for a in data.get('agents', []))}")
        typer.echo(f"Providers       : {', '.join(p['type'] for p in data.get('providers', []))}")
    except Exception:
        typer.echo("API health      : tidak terjangkau")


@app.command()
def doctor():
    """Check runtime, dependencies, data dir, port, and providers."""
    import httpx  # noqa: F401

    settings = get_settings()
    checks: list[tuple[str, bool, str]] = []
    checks.append(("Python >= 3.11", sys.version_info >= (3, 11), sys.version.split()[0]))
    try:
        import sqlalchemy  # noqa: F401

        checks.append(("Dependencies (fastapi, pydantic, sqlalchemy)", True, "ok"))
    except Exception as exc:  # pragma: no cover
        checks.append(("Dependencies", False, str(exc)))
    try:
        settings.ensure_dirs()
        checks.append(("Data directory writable", os.access(settings.data_dir, os.W_OK), str(settings.data_dir)))
    except Exception as exc:
        checks.append(("Data directory writable", False, str(exc)))
    port = settings.port
    checks.append((f"Port {port} free or used by DOVIA", _port_free(port) or _pid_alive(_read_pid() or -1), "ok"))
    demo_exists = False
    try:
        if settings.db_path.exists():
            from sqlalchemy import create_engine, text

            eng = create_engine(f"sqlite:///{settings.db_path}")
            with eng.connect() as conn:
                row = conn.execute(text("SELECT COUNT(*) FROM provider_configs WHERE type='demo'")).scalar()
                demo_exists = bool(row)
            eng.dispose()
    except Exception:
        pass
    checks.append(("Database initialized", settings.db_path.exists(), str(settings.db_path)))
    checks.append(("Demo provider configured", demo_exists, "untuk demo lokal tanpa API key"))

    all_ok = True
    for name, ok, detail in checks:
        typer.echo(f"[{'OK' if ok else 'WARN'}] {name}: {detail}")
        all_ok = all_ok and ok
    typer.echo(f"\nHasil doctor: {'sehat' if all_ok else 'perlu perhatian'}")
    if not all_ok:
        raise typer.Exit(code=1)


@app.command()
def config():
    """Show effective non-secret configuration."""
    settings = get_settings()
    data = settings.model_dump(mode="json")
    for k in ("data_dir",):
        if k in data:
            data[k] = str(data[k])
    typer.echo(json.dumps(data, indent=2))


@app.command()
def backup(
    out: str = typer.Option("", "--out", "-o", help="Direktori tujuan backup (default: <data_dir>/backups)"),
):
    """Backup database SQLite DOVIA secara konsisten."""
    from .backup import BackupError, backup_database

    try:
        info = backup_database(dest_dir=out or None)
    except BackupError as exc:
        typer.echo(f"Backup gagal: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Backup OK: {info['path']}")
    typer.echo(f"Ukuran: {info['bytes']} bytes · SHA256: {info['sha256']}")


@app.command()
def restore(
    backup_path: str = typer.Argument(..., help="Path file backup .db"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Lewati konfirmasi"),
):
    """Restore database dari file backup (validasi integritas + safety backup)."""
    from .backup import BackupError, restore_database

    pid = _read_pid()
    if pid and _pid_alive(pid):
        typer.echo("Hentikan DOVIA terlebih dahulu (`dovia stop`) sebelum restore.", err=True)
        raise typer.Exit(code=1)
    if not yes:
        confirmed = typer.confirm(f"Timpa database DOVIA dengan {backup_path}?", default=False)
        if not confirmed:
            typer.echo("Dibatalkan.")
            raise typer.Exit(code=1)
    try:
        info = restore_database(backup_path)
    except BackupError as exc:
        typer.echo(f"Restore gagal: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Restore OK: {info['database']}")
    if info.get("safety_backup"):
        typer.echo(f"Safety backup database sebelumnya: {info['safety_backup']}")


gateway_app = typer.Typer(help="Kelola Managed 9Router Gateway (opsional)")
app.add_typer(gateway_app, name="gateway")


def _gateway_manager():
    from .router9 import Router9Manager

    settings = get_settings()
    settings.ensure_dirs()
    return settings, Router9Manager(settings)


def _cli_gateway_key(settings) -> str | None:
    from sqlalchemy import select

    from .db import init_engine, new_session
    from .models import ProviderConfig
    from .providers.secrets import SecretStore

    if not settings.db_path.is_file():
        return None
    init_engine(settings)
    s = new_session()
    try:
        cfg = s.scalar(select(ProviderConfig).where(ProviderConfig.type == "9router", ProviderConfig.enabled.is_(True)))
        if not cfg or not cfg.credential_ref:
            return None
        return SecretStore(settings.secrets_path).get(cfg.credential_ref)
    finally:
        s.close()


@gateway_app.command("status")
def gateway_status():
    """Tampilkan status gateway: ownership, health, versi, prasyarat."""
    import json

    settings, mgr = _gateway_manager()
    data = mgr.status(_cli_gateway_key(settings))
    typer.echo(json.dumps(data, indent=2, ensure_ascii=False))


@gateway_app.command("install")
def gateway_install(
    version: str = typer.Option("", help="Versi 9Router yang dipatok"),
    artifact_url: str = typer.Option("", help="URL/path artifact tar.gz"),
    sha256: str = typer.Option("", help="SHA-256 artifact (wajib)"),
    entrypoint: str = typer.Option("", help="Entrypoint, mis. 'node server.js --port {port}'"),
    force: bool = typer.Option(False, "--force"),
):
    """Pasang 9Router versi terpatok dengan verifikasi checksum."""
    from .router9 import Router9Error

    _, mgr = _gateway_manager()
    try:
        res = mgr.install(version=version or None, artifact_url=artifact_url or None,
                          sha256=sha256 or None, entrypoint=entrypoint or None, force=force)
    except Router9Error as exc:
        typer.echo(f"Instalasi gagal [{exc.code}]: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"9Router {res['version']} {'sudah terpasang (reuse)' if res['reused'] else 'terpasang'}: {res['path']}")


@gateway_app.command("start")
def gateway_start():
    """Jalankan gateway terkelola (loopback) dan verifikasi health + auth."""
    from .router9 import Router9Error

    settings, mgr = _gateway_manager()
    try:
        res = mgr.start(_cli_gateway_key(settings), validate_auth=True)
    except Router9Error as exc:
        typer.echo(f"Gagal menjalankan gateway [{exc.code}]: {exc}", err=True)
        raise typer.Exit(code=1) from exc
    state = "eksternal (tidak disentuh)" if res.get("external") else ("sudah berjalan" if res.get("already_running") else f"berjalan pid {res.get('pid')}")
    typer.echo(f"Gateway {state}; health={res['health']['state']}")


@gateway_app.command("stop")
def gateway_stop():
    """Hentikan hanya proses gateway yang dimulai oleh DOVIA."""
    _, mgr = _gateway_manager()
    res = mgr.stop()
    if res.get("stopped"):
        typer.echo(f"Gateway dihentikan (pid {res['pid']})")
    else:
        typer.echo(f"Tidak ada proses gateway terkelola: {res.get('reason', '')}")


@app.command()
def version():
    """Show DOVIA version."""
    typer.echo(__version__)


if __name__ == "__main__":
    app()
