"""Managed 9Router installer + process supervisor (PRD §18.2–18.4, DOV-034/035).

Design goals:
- Optional: DOVIA works without 9Router (direct/Ollama/demo).
- Installer is deterministic and supply-chain aware: explicit pinned version,
  mandatory SHA-256, safe tar extraction (no traversal/symlinks), atomic swap,
  idempotent re-install, and user config directory is never touched.
- Supervisor only ever stops a process it started (PID file + process identity
  check). An externally started 9Router is detected via health check and left
  untouched.
- Uses only the documented HTTP API (`/models`) for health/auth checks; never
  reads 9Router's internal database.

The actual 9Router release artifact URL/checksum is supplied by configuration
(`DOVIA_ROUTER9_ARTIFACT_URL`, `DOVIA_ROUTER9_ARTIFACT_SHA256`,
`DOVIA_ROUTER9_VERSION`, `DOVIA_ROUTER9_ENTRYPOINT`), because DOVIA does not
bundle third-party binaries and pinned versions differ per release.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import tarfile
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from .config import Settings, resolve_settings
from .procutil import pid_alive as _pid_alive
from .procutil import process_start_id, terminate_pid
from .workspace import split_command

MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
MAX_EXTRACTED_BYTES = 256 * 1024 * 1024
INSTALL_MANIFEST = "INSTALLED.json"


class Router9Error(Exception):
    """Base class for managed gateway failures."""
    code = "gateway_error"


class InstallerError(Router9Error):
    code = "installer_error"


class PrerequisiteError(Router9Error):
    code = "prerequisite_error"


class ManagerError(Router9Error):
    code = "manager_error"


class AuthError(Router9Error):
    code = "auth_error"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _valid_version(version: str) -> bool:
    return bool(version) and all(c.isalnum() or c in "._-" for c in version) and ".." not in version


def _proc_start_ticks(pid: int) -> str | None:
    """Cross-platform process identity for PID-reuse safety."""
    return process_start_id(pid)


def _proc_cmdline(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().replace(b"\x00", b" ").decode(errors="replace")
    except Exception:
        return ""


@dataclass
class GatewayHealth:
    ok: bool
    state: str  # healthy | auth_error | down | http_error
    status_code: int | None = None
    detail: str = ""
    models: list[str] | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "state": self.state,
            "status_code": self.status_code,
            "detail": self.detail,
            "models": self.models,
        }


def check_http_health(base_url: str, api_key: str | None = None, timeout: float = 2.0) -> GatewayHealth:
    """Check the documented 9Router OpenAI-compatible `/models` endpoint."""
    url = base_url.rstrip("/") + "/models"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.get(url, headers=headers)
    except httpx.TimeoutException:
        return GatewayHealth(False, "down", None, "timeout")
    except httpx.HTTPError as exc:
        return GatewayHealth(False, "down", None, type(exc).__name__)
    if resp.status_code in (401, 403):
        return GatewayHealth(False, "auth_error", resp.status_code, "Autentikasi gateway ditolak")
    if resp.status_code >= 400:
        return GatewayHealth(False, "http_error", resp.status_code, f"HTTP {resp.status_code}")
    models: list[str] = []
    try:
        payload = resp.json()
        for item in payload.get("data", []) if isinstance(payload, dict) else []:
            if isinstance(item, dict) and item.get("id"):
                models.append(str(item["id"]))
    except Exception:
        pass
    return GatewayHealth(True, "healthy", resp.status_code, "OK", models)


def check_prerequisites(entrypoint: str) -> dict[str, Any]:
    """Verify runtime prerequisites for the configured 9Router entrypoint."""
    issues: list[str] = []
    info: dict[str, Any] = {"entrypoint": entrypoint, "node": None, "ok": False}
    try:
        argv = split_command(entrypoint)
    except ValueError as exc:
        return {"ok": False, "issues": [f"entrypoint tidak valid: {exc}"], **info}
    if not argv:
        return {"ok": False, "issues": ["entrypoint belum dikonfigurasi (DOVIA_ROUTER9_ENTRYPOINT)"], **info}
    runtime = Path(argv[0]).name
    if runtime in ("node", "npm", "npx"):
        node = shutil.which("node")
        if not node:
            issues.append("Node.js tidak ditemukan di PATH")
        else:
            try:
                ver = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=5, check=False).stdout.strip()
                info["node"] = ver
                major = int(ver.lstrip("v").split(".")[0]) if ver.startswith("v") else 0
                if major < 18:
                    issues.append(f"Node.js {ver} terlalu lama (butuh >= 18)")
            except Exception as exc:
                issues.append(f"Gagal memeriksa Node.js: {exc}")
    elif shutil.which(argv[0]) is None and not Path(argv[0]).is_file():
        issues.append(f"Runtime '{argv[0]}' tidak ditemukan")
    info["issues"] = issues
    info["ok"] = not issues
    return info


class Router9Installer:
    def __init__(self, settings: Settings | None = None, install_root: Path | None = None) -> None:
        self.settings = settings or resolve_settings()
        self.root = Path(install_root) if install_root else self.settings.data_dir / "router9"
        self.versions_dir = self.root / "versions"
        self.config_dir = self.root / "config"
        self.run_dir = self.root / "run"
        for d in (self.versions_dir, self.config_dir, self.run_dir):
            d.mkdir(parents=True, exist_ok=True)

    def install_dir(self, version: str) -> Path:
        if not _valid_version(version):
            raise InstallerError(f"Versi 9Router tidak valid: {version!r}")
        return self.versions_dir / version

    def installed(self, version: str) -> dict[str, Any] | None:
        manifest = self.install_dir(version) / INSTALL_MANIFEST
        if not manifest.is_file():
            return None
        try:
            return json.loads(manifest.read_text())
        except Exception:
            return None

    def install(
        self,
        *,
        version: str | None = None,
        artifact_url: str | None = None,
        sha256: str | None = None,
        entrypoint: str | None = None,
        force: bool = False,
        timeout: float = 30.0,
    ) -> dict[str, Any]:
        version = (version or self.settings.router9_version).strip()
        artifact_url = (artifact_url or self.settings.router9_artifact_url).strip()
        sha256 = (sha256 or self.settings.router9_artifact_sha256).strip().lower()
        entrypoint = (entrypoint or self.settings.router9_entrypoint).strip()
        if not version:
            raise InstallerError("Versi 9Router yang dipatok belum dikonfigurasi (DOVIA_ROUTER9_VERSION)")
        if not artifact_url:
            raise InstallerError("URL artifact 9Router belum dikonfigurasi (DOVIA_ROUTER9_ARTIFACT_URL)")
        if not sha256 or len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256):
            raise InstallerError("SHA-256 artifact wajib diisi (64 hex) untuk verifikasi integritas")
        if not entrypoint:
            raise InstallerError("Entrypoint 9Router belum dikonfigurasi (DOVIA_ROUTER9_ENTRYPOINT)")
        target = self.install_dir(version)
        existing = self.installed(version)
        if existing and not force:
            if existing.get("artifact_sha256") != sha256:
                raise InstallerError(
                    "Versi yang sama sudah terpasang dengan checksum berbeda; gunakan force atau versi baru"
                )
            return {"installed": True, "reused": True, "version": version,
                    "path": str(target), "manifest": existing}
        prereq = check_prerequisites(entrypoint)
        if not prereq["ok"]:
            raise PrerequisiteError("; ".join(prereq.get("issues", [])))

        tmp_root = Path(tempfile.mkdtemp(prefix=".install-", dir=self.versions_dir))
        try:
            artifact = tmp_root / "artifact.tar.gz"
            self._fetch(artifact_url, artifact, timeout=timeout)
            actual = _sha256_file(artifact)
            if actual != sha256:
                raise InstallerError(f"Checksum artifact tidak cocok (diharapkan {sha256}, aktual {actual})")
            extract_dir = tmp_root / "extract"
            extract_dir.mkdir()
            self._safe_extract(artifact, extract_dir)
            version_file = extract_dir / "VERSION"
            if not version_file.is_file():
                raise InstallerError("Artifact tidak memiliki file VERSION; versi tidak dapat diverifikasi")
            artifact_version = version_file.read_text().strip()
            if artifact_version != version:
                raise InstallerError(
                    f"Versi artifact ({artifact_version}) tidak cocok dengan versi yang dipatok ({version})"
                )
            manifest = {
                "version": version,
                "artifact_sha256": sha256,
                "artifact_url": artifact_url if not artifact_url.startswith("file://") else artifact_url,
                "entrypoint": entrypoint,
                "installed_at": datetime.now(timezone.utc).isoformat(),
                "config_dir": str(self.config_dir),
            }
            (extract_dir / INSTALL_MANIFEST).write_text(json.dumps(manifest, indent=2))
            if target.exists():
                if not force:
                    raise InstallerError(f"Direktori instalasi {target} sudah ada")
                old = tmp_root / "old"
                os.replace(target, old)
                try:
                    os.replace(extract_dir, target)
                except Exception:
                    os.replace(old, target)  # rollback
                    raise
            else:
                os.replace(extract_dir, target)
            return {"installed": True, "reused": False, "version": version, "path": str(target),
                    "manifest": manifest}
        finally:
            shutil.rmtree(tmp_root, ignore_errors=True)

    def _fetch(self, artifact_url: str, dest: Path, *, timeout: float) -> None:
        try:
            if artifact_url.startswith("file://"):
                src = Path(artifact_url[7:])
                shutil.copyfile(src, dest)
                return
            parsed_scheme = artifact_url.split("://", 1)[0].lower() if "://" in artifact_url else ""
            if parsed_scheme in ("http", "https"):
                with urllib.request.urlopen(artifact_url, timeout=timeout) as resp:  # noqa: S310 - explicit http(s) scheme check
                    total = 0
                    with dest.open("wb") as out:
                        while True:
                            chunk = resp.read(1 << 16)
                            if not chunk:
                                break
                            total += len(chunk)
                            if total > MAX_ARTIFACT_BYTES:
                                raise InstallerError("Artifact melebihi batas ukuran maksimum")
                            out.write(chunk)
                return
            if parsed_scheme:
                raise InstallerError(f"Skema URL artifact tidak didukung: {parsed_scheme}")
            shutil.copyfile(artifact_url, dest)
        except InstallerError:
            raise
        except Exception as exc:
            raise InstallerError(f"Gagal mengunduh artifact 9Router: {exc}") from exc

    def _safe_extract(self, artifact: Path, dest: Path) -> None:
        try:
            tf = tarfile.open(artifact, "r:gz")
        except Exception as exc:
            raise InstallerError(f"Artifact bukan arsip tar.gz valid: {exc}") from exc
        total = 0
        with tf:
            for member in tf.getmembers():
                name = member.name
                if member.issym() or member.islnk():
                    raise InstallerError(f"Artifact berisi link yang ditolak: {name}")
                if not (member.isfile() or member.isdir()):
                    raise InstallerError(f"Artifact berisi tipe file tidak didukung: {name}")
                p = Path(name)
                if p.is_absolute() or ".." in p.parts:
                    raise InstallerError(f"Path traversal ditolak di artifact: {name}")
                total += max(member.size, 0)
                if total > MAX_EXTRACTED_BYTES:
                    raise InstallerError("Ukuran hasil ekstraksi melebihi batas")
            dest_resolved = dest.resolve()
            for member in tf.getmembers():
                target = (dest / member.name).resolve()
                if target != dest_resolved and dest_resolved not in target.parents:
                    raise InstallerError(f"Path di luar direktori instalasi: {member.name}")
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    src = tf.extractfile(member)
                    if src is None:
                        raise InstallerError(f"Gagal membaca member artifact: {member.name}")
                    with src, target.open("wb") as out:
                        shutil.copyfileobj(src, out)


class Router9Manager:
    """Supervises a DOVIA-started 9Router process; never touches external ones."""

    def __init__(self, settings: Settings | None = None, install_root: Path | None = None) -> None:
        self.settings = settings or resolve_settings()
        self.installer = Router9Installer(self.settings, install_root)
        self.run_dir = self.installer.run_dir
        self.pid_file = self.run_dir / "router9.pid"
        self.log_file = self.run_dir / "router9.log"
        self.pin_file = self.installer.root / "pin.json"
        self._load_persisted_pin()

    def _load_persisted_pin(self) -> None:
        """Restore the installed version/entrypoint pin after a DOVIA restart."""
        if self.settings.router9_version:
            return
        try:
            pin = json.loads(self.pin_file.read_text(encoding="utf-8"))
        except Exception:
            return
        version = str(pin.get("version") or "")
        if not version or not _valid_version(version):
            return
        manifest = self.installer.installed(version) or {}
        self.settings.router9_version = version
        self.settings.router9_entrypoint = (
            str(pin.get("entrypoint") or "") or str(manifest.get("entrypoint") or "")
        )
        self.settings.router9_artifact_url = (
            str(pin.get("artifact_url") or "") or str(manifest.get("artifact_url") or "")
        )
        self.settings.router9_artifact_sha256 = (
            str(pin.get("artifact_sha256") or "") or str(manifest.get("artifact_sha256") or "")
        )

    def _persist_pin(self, manifest: dict[str, Any]) -> None:
        try:
            self.pin_file.parent.mkdir(parents=True, exist_ok=True)
            self.pin_file.write_text(json.dumps({
                "version": manifest.get("version"),
                "entrypoint": manifest.get("entrypoint"),
                "artifact_url": manifest.get("artifact_url"),
                "artifact_sha256": manifest.get("artifact_sha256"),
            }, indent=2), encoding="utf-8")
        except OSError:
            pass

    # ---- PID bookkeeping ----
    def _read_pid_record(self) -> dict[str, Any] | None:
        if not self.pid_file.is_file():
            return None
        try:
            return json.loads(self.pid_file.read_text())
        except Exception:
            return None

    def _managed_pid(self) -> int | None:
        rec = self._read_pid_record()
        if not rec:
            return None
        pid = int(rec.get("pid", 0) or 0)
        if pid <= 0 or not _pid_alive(pid):
            return None
        # PID reuse guard: compare process start identity (cross-platform). If the
        # PID now belongs to another process, treat the PID file as stale and never signal it.
        saved_id = rec.get("start_id") or rec.get("start_ticks")
        if saved_id:
            current = _proc_start_ticks(pid)
            if current is None or current != saved_id:
                return None
        return pid

    def _health(self, api_key: str | None = None) -> GatewayHealth:
        return check_http_health(self.settings.router9_url, api_key)

    def status(self, api_key: str | None = None) -> dict[str, Any]:
        pid = self._managed_pid()
        rec = self._read_pid_record()
        healthy = self._health(api_key)
        version = (rec or {}).get("version") or self.settings.router9_version or None
        installed = self.installer.installed(version) if version and _valid_version(version) else None
        if pid:
            ownership = "managed"
        elif healthy.ok or healthy.state == "auth_error":
            ownership = "external"
        else:
            ownership = "none"
        return {
            "enabled": bool(self.settings.managed_9router),
            "ownership": ownership,
            "managed_running": bool(pid),
            "pid": pid,
            "version": version,
            "installed": installed is not None,
            "install_dir": str(self.installer.install_dir(version)) if version and _valid_version(version) else None,
            "config_dir": str(self.installer.config_dir),
            "base_url": self.settings.router9_url,
            "health": healthy.as_dict(),
            "auth_required": healthy.state == "auth_error",
            "prerequisites": check_prerequisites(self.settings.router9_entrypoint),
            "log_file": str(self.log_file),
        }

    def _base_expectations(self) -> tuple[dict[str, Any] | None, list[str]]:
        version = self.settings.router9_version
        entrypoint = self.settings.router9_entrypoint
        issues: list[str] = []
        if not version or not _valid_version(version):
            issues.append("DOVIA_ROUTER9_VERSION belum dikonfigurasi")
            return None, issues
        manifest = self.installer.installed(version)
        if not manifest:
            issues.append(f"9Router versi {version} belum terpasang")
            return None, issues
        if entrypoint and manifest.get("entrypoint") != entrypoint:
            issues.append("Entrypoint berbeda dari yang tercatat saat instalasi")
        return manifest, issues

    def install(self, **kwargs: Any) -> dict[str, Any]:
        result = self.installer.install(**kwargs)
        manifest = result.get("manifest") if isinstance(result, dict) else None
        if isinstance(manifest, dict):
            self.settings.router9_version = str(manifest.get("version") or self.settings.router9_version)
            self.settings.router9_entrypoint = str(manifest.get("entrypoint") or self.settings.router9_entrypoint)
            self.settings.router9_artifact_url = str(manifest.get("artifact_url") or self.settings.router9_artifact_url)
            self.settings.router9_artifact_sha256 = str(
                manifest.get("artifact_sha256") or self.settings.router9_artifact_sha256
            )
            self._persist_pin(manifest)
        return result

    def start(self, api_key: str | None = None, *, validate_auth: bool = True) -> dict[str, Any]:
        manifest, issues = self._base_expectations()
        if manifest is None:
            raise ManagerError("; ".join(issues))
        existing_pid = self._managed_pid()
        if existing_pid:
            health = self._health(api_key)
            if health.state == "auth_error" and validate_auth:
                raise AuthError("Autentikasi gateway ditolak; periksa credential provider 9Router")
            return {"started": False, "already_running": True, "pid": existing_pid, "health": health.as_dict()}
        health = self._health(api_key)
        if health.ok:
            return {"started": False, "external": True, "pid": None, "health": health.as_dict()}
        if health.state == "auth_error" and validate_auth:
            # An external instance is running but our credential is wrong: do not start/kill anything
            raise AuthError("Instance 9Router eksternal berjalan tetapi autentikasi ditolak")
        entrypoint = manifest.get("entrypoint") or self.settings.router9_entrypoint
        argv = split_command(entrypoint)
        host = "127.0.0.1"
        port = str(self.settings.router9_port)
        base = self.settings.router9_url.rstrip("/")
        argv = [
            a.replace("{port}", port).replace("{host}", host).replace("{base_url}", base)
             .replace("{config_dir}", str(self.installer.config_dir))
            for a in argv
        ]
        install_dir = self.installer.install_dir(manifest["version"])
        # Fail early on an occupied port that is not a healthy 9Router
        if _port_in_use(int(port)):
            raise ManagerError(f"Port {port} sudah dipakai proses lain; ubah DOVIA_ROUTER9_PORT")
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(install_dir),
            "LANG": "C.UTF-8",
            "PORT": port,
            "HOST": host,
            "ROUTER9_PORT": port,
            "ROUTER9_HOST": host,
            "DOVIA_ROUTER9_CONFIG_DIR": str(self.installer.config_dir),
            "NODE_ENV": "production",
        }
        if os.name == "nt":
            # Winsock (and Node) fail to initialize without the Windows system
            # environment (SystemRoot etc.); HOME/USERPROFILE are also needed.
            for key in (
                "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
                "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP",
            ):
                value = os.environ.get(key)
                if value:
                    env[key] = value
        self.run_dir.mkdir(parents=True, exist_ok=True)
        log = self.log_file.open("ab")
        try:
            proc = subprocess.Popen(  # noqa: S603 - argv from verified install manifest, shell=False
                argv, cwd=str(install_dir), env=env, stdout=log, stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL, start_new_session=os.name != "nt", shell=False,
            )
        except Exception as exc:
            log.close()
            raise ManagerError(f"Gagal menjalankan 9Router: {exc}") from exc
        finally:
            log.close()
        start_id = _proc_start_ticks(proc.pid)
        record = {
            "pid": proc.pid,
            "version": manifest["version"],
            "install_dir": str(install_dir),
            "start_ticks": start_id,
            "start_id": start_id,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "port": self.settings.router9_port,
        }
        self.pid_file.write_text(json.dumps(record, indent=2))
        deadline = time.time() + max(1.0, float(self.settings.router9_startup_timeout))
        last = GatewayHealth(False, "down", None, "starting")
        while time.time() < deadline:
            if proc.poll() is not None:
                self._cleanup_pid()
                raise ManagerError(
                    f"9Router berhenti saat startup (exit {proc.returncode}): {self._log_tail()}"
                )
            last = self._health(api_key)
            if last.ok or last.state == "http_error":
                break
            if last.state == "auth_error":
                break
            time.sleep(0.15)
        if validate_auth and last.state == "auth_error":
            self._terminate(proc.pid)
            self._cleanup_pid()
            raise AuthError("Autentikasi gateway ditolak setelah startup; periksa credential")
        if not last.ok:
            self._terminate(proc.pid)
            self._cleanup_pid()
            raise ManagerError(f"Gateway tidak sehat setelah startup: {last.detail}; {self._log_tail()}")
        return {"started": True, "pid": proc.pid, "health": last.as_dict(), "version": manifest["version"]}

    def stop(self) -> dict[str, Any]:
        pid = self._managed_pid()
        if not pid:
            self._cleanup_pid()
            return {"stopped": False, "reason": "tidak ada proses 9Router yang dikelola DOVIA"}
        self._terminate(pid)
        self._cleanup_pid()
        return {"stopped": True, "pid": pid}

    def _terminate(self, pid: int) -> None:
        terminate_pid(pid, timeout=5.0)

    def _cleanup_pid(self) -> None:
        try:
            self.pid_file.unlink(missing_ok=True)
        except OSError:
            pass

    def _log_tail(self, lines: int = 12) -> str:
        try:
            content = self.log_file.read_text(errors="replace").splitlines()
            return " | ".join(content[-lines:])[:600]
        except Exception:
            return ""

    def ensure_running(self, api_key: str | None = None) -> dict[str, Any]:
        """Full lifecycle: prerequisite → install if needed → start → health → auth."""
        prereq = check_prerequisites(self.settings.router9_entrypoint)
        if not prereq["ok"]:
            raise PrerequisiteError("; ".join(prereq.get("issues", [])))
        if self._health(api_key).ok:
            return {"started": False, "external": True, "status": self.status(api_key)}
        version = self.settings.router9_version
        if version and not self.installer.installed(version):
            self.installer.install()
        result = self.start(api_key)
        return {"started": result.get("started", False), "external": result.get("external", False),
                "status": self.status(api_key)}


def _port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.25)
        return s.connect_ex(("127.0.0.1", port)) == 0
