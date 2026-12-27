"""Managed 9Router installer + supervisor tests (DOV-034/035)."""
import hashlib
import io
import json
import shlex
import socket
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

from dovia.router9 import (
    AuthError,
    InstallerError,
    ManagerError,
    Router9Installer,
    Router9Manager,
    check_http_health,
)

FAKE_ROUTER = '''import argparse, json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

p = argparse.ArgumentParser()
p.add_argument("--port", type=int, required=True)
p.add_argument("--token", default="")
p.add_argument("--fail", action="store_true")
a = p.parse_args()
if a.fail:
    print("simulated startup failure", flush=True)
    raise SystemExit(3)

class H(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def do_GET(self):
        if self.path.endswith("/models"):
            if a.token and self.headers.get("Authorization", "") != f"Bearer {a.token}":
                body = b'{"error":"unauthorized"}'
                self.send_response(401)
            else:
                body = json.dumps({"data": [{"id": "router-model-a"}, {"id": "router-model-b"}]}).encode()
                self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
'''


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _make_artifact(tmp_path: Path, version: str = "1.2.3", *, script: str = FAKE_ROUTER,
                   extra_members: list[tuple[str, bytes | None, str]] | None = None) -> tuple[Path, str, Path]:
    src = tmp_path / f"src-{version}-{time.time_ns()}"
    src.mkdir(parents=True)
    (src / "VERSION").write_text(version + "\n")
    (src / "router.py").write_text(script)
    tar_path = tmp_path / f"router9-{version}-{time.time_ns()}.tar.gz"
    with tarfile.open(tar_path, "w:gz") as tf:
        tf.add(src, arcname=".")
        for name, content, kind in extra_members or []:
            if kind == "dir":
                info = tarfile.TarInfo(name)
                info.type = tarfile.DIRTYPE
                tf.addfile(info)
            elif kind == "symlink":
                info = tarfile.TarInfo(name)
                info.type = tarfile.SYMTYPE
                info.linkname = "/etc/passwd"
                tf.addfile(info)
            else:
                info = tarfile.TarInfo(name)
                data = content or b""
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
    sha = hashlib.sha256(tar_path.read_bytes()).hexdigest()
    return tar_path, sha, src


def _entrypoint(*extra: str, token: str = "") -> str:
    args = [sys.executable, "router.py", "--port", "{port}", *extra]
    if token:
        args += ["--token", token]
    return shlex.join(args)


def test_installer_verifies_and_is_idempotent(tmp_path):
    tar_path, sha, _ = _make_artifact(tmp_path)
    installer = Router9Installer(install_root=tmp_path / "router9")
    entry = _entrypoint(token="secret")

    bad_sha = installer.install(version="1.2.3", artifact_url=str(tar_path), sha256="0" * 64, entrypoint=entry) \
        if False else None
    assert bad_sha is None
    with pytest.raises(InstallerError):
        installer.install(version="1.2.3", artifact_url=str(tar_path), sha256="0" * 64, entrypoint=entry)
    assert not installer.install_dir("1.2.3").exists()

    res = installer.install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)
    assert res["installed"] and not res["reused"]
    target = Path(res["path"])
    manifest = json.loads((target / "INSTALLED.json").read_text())
    assert manifest["version"] == "1.2.3" and manifest["artifact_sha256"] == sha
    assert (target / "VERSION").read_text().strip() == "1.2.3"
    mtime = (target / "router.py").stat().st_mtime_ns

    # User config is outside the version dir and survives reinstall
    user_cfg = installer.config_dir / "user-config.json"
    user_cfg.write_text('{"keep": true}')

    again = installer.install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)
    assert again["reused"] is True
    assert (target / "router.py").stat().st_mtime_ns == mtime
    assert user_cfg.read_text() == '{"keep": true}'
    # Same version with different checksum refused unless forced
    with pytest.raises(InstallerError):
        installer.install(version="1.2.3", artifact_url=str(tar_path), sha256="a" * 64, entrypoint=entry)

    # Version mismatch between pinned version and artifact rejected
    other_tar, other_sha, _ = _make_artifact(tmp_path, version="9.9.9")
    with pytest.raises(InstallerError, match="tidak cocok"):
        installer.install(version="1.2.4", artifact_url=str(other_tar), sha256=other_sha, entrypoint=entry)
    assert not installer.install_dir("1.2.4").exists()
    # Missing/invalid inputs rejected
    with pytest.raises(InstallerError):
        installer.install(version="", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)
    with pytest.raises(InstallerError):
        installer.install(version="../escape", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)


def test_installer_rejects_traversal_and_symlinks(tmp_path):
    installer = Router9Installer(install_root=tmp_path / "router9")
    entry = _entrypoint()
    traversal_tar, tsha, _ = _make_artifact(tmp_path, extra_members=[("../evil.txt", b"pwn", "file")])
    with pytest.raises(InstallerError, match="traversal"):
        installer.install(version="1.2.3", artifact_url=str(traversal_tar), sha256=tsha, entrypoint=entry)
    assert not (tmp_path / "router9" / "versions" / "evil.txt").exists()
    assert not installer.install_dir("1.2.3").exists()

    link_tar, lsha, _ = _make_artifact(tmp_path, extra_members=[("link", None, "symlink")])
    with pytest.raises(InstallerError, match="link"):
        installer.install(version="1.2.3", artifact_url=str(link_tar), sha256=lsha, entrypoint=entry)
    assert not installer.install_dir("1.2.3").exists()


def _settings(tmp_path, port, token="secret"):
    from dovia.config import Settings

    return Settings(
        data_dir=tmp_path / "data",
        router9_port=port,
        router9_url=f"http://127.0.0.1:{port}/v1",
        router9_version="1.2.3",
        router9_entrypoint=_entrypoint(token=token),
        router9_startup_timeout=5.0,
    )


def test_manager_lifecycle_health_auth_and_stop(tmp_path):
    port = _free_port()
    settings = _settings(tmp_path, port)
    mgr = Router9Manager(settings)
    tar_path, sha, _ = _make_artifact(tmp_path)
    mgr.install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=settings.router9_entrypoint)
    try:
        # Wrong credential: process is stopped again and no pid remains
        with pytest.raises(AuthError):
            mgr.start("wrong-token", validate_auth=True)
        assert not mgr.pid_file.exists()
        assert check_http_health(settings.router9_url).state == "down"

        res = mgr.start("secret", validate_auth=True)
        assert res["started"] is True and res["pid"]
        assert res["health"]["ok"] is True
        assert res["health"]["models"] == ["router-model-a", "router-model-b"]
        st = mgr.status("secret")
        assert st["ownership"] == "managed" and st["managed_running"] is True
        assert mgr.status("wrong")["health"]["state"] == "auth_error"
        # Second start is a no-op
        again = mgr.start("secret")
        assert again["already_running"] is True and again["started"] is False
    finally:
        stop_res = mgr.stop()
    assert stop_res["stopped"] is True
    deadline = time.time() + 3
    while time.time() < deadline and check_http_health(settings.router9_url).state != "down":
        time.sleep(0.05)
    assert check_http_health(settings.router9_url).state == "down"
    assert mgr.status("secret")["ownership"] == "none"
    # Stopping again is harmless
    assert mgr.stop()["stopped"] is False


def test_external_instance_is_not_stopped(tmp_path):
    port = _free_port()
    settings = _settings(tmp_path, port)
    mgr = Router9Manager(settings)
    tar_path, sha, _ = _make_artifact(tmp_path)
    mgr.install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=settings.router9_entrypoint)
    ext = subprocess.Popen(
        [sys.executable, "router.py", "--port", str(port), "--token", "secret"],
        cwd=str(mgr.installer.install_dir("1.2.3")),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 5
        while time.time() < deadline and not check_http_health(settings.router9_url, "secret").ok:
            time.sleep(0.05)
        assert check_http_health(settings.router9_url, "secret").ok
        st = mgr.status("secret")
        assert st["ownership"] == "external" and st["managed_running"] is False
        res = mgr.start("secret")
        assert res["external"] is True and res["started"] is False
        assert not mgr.pid_file.exists()
        stop_res = mgr.stop()
        assert stop_res["stopped"] is False
        assert ext.poll() is None, "external 9Router must not be terminated"
        assert check_http_health(settings.router9_url, "secret").ok
    finally:
        ext.terminate()
        ext.wait(timeout=5)


def test_start_failure_is_safe_and_logged(tmp_path):
    port = _free_port()
    settings = _settings(tmp_path, port)
    mgr = Router9Manager(settings)
    failing = FAKE_ROUTER  # supports --fail
    tar_path, sha, _ = _make_artifact(tmp_path, script=failing)
    entry = _entrypoint("--fail", token="secret")
    mgr.install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)
    settings.router9_entrypoint = entry
    with pytest.raises(ManagerError) as excinfo:
        mgr.start("secret")
    assert "simulated startup failure" in str(excinfo.value)
    assert not mgr.pid_file.exists()
    assert mgr.status("secret")["ownership"] == "none"


def test_api_gateway_endpoints(isolated_env, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from dovia.api import create_app
    from dovia.config import get_settings

    port = _free_port()
    tar_path, sha, _ = _make_artifact(tmp_path)
    entry = _entrypoint(token="test-token")
    monkeypatch.setenv("DOVIA_ROUTER9_PORT", str(port))
    monkeypatch.setenv("DOVIA_ROUTER9_URL", f"http://127.0.0.1:{port}/v1")
    monkeypatch.setenv("DOVIA_ROUTER9_VERSION", "1.2.3")
    monkeypatch.setenv("DOVIA_ROUTER9_ENTRYPOINT", entry)
    monkeypatch.setenv("DOVIA_MANAGED_9ROUTER", "false")
    get_settings.cache_clear()
    app = create_app(get_settings())
    try:
        with TestClient(app) as c:
            st = c.get("/api/gateway/status").json()
            assert st["installed"] is False and st["ownership"] == "none"
            assert st["prerequisites"]["ok"] is True
            r = c.post("/api/gateway/install", json={
                "version": "1.2.3", "artifact_url": str(tar_path), "sha256": sha, "entrypoint": entry,
            })
            assert r.status_code == 200, r.text
            assert r.json()["installed"] is True
            assert c.get("/api/gateway/status").json()["installed"] is True

            prov = c.post("/api/providers", json={
                "type": "9router", "name": "Router9", "endpoint": f"http://127.0.0.1:{port}/v1",
                "api_key": "test-token", "enabled": True,
            }).json()
            r = c.post("/api/gateway/start", json={})
            assert r.status_code == 200, r.text
            body = r.json()
            assert body["started"] is True and body["status"]["ownership"] == "managed"
            assert body["status"]["health"]["state"] == "healthy"
            assert c.get("/api/gateway/status").json()["credential_configured"] is True

            r = c.post("/api/gateway/stop", json={})
            assert r.status_code == 200 and r.json()["stopped"] is True

            # Invalid stored credential -> auth_error, process not left running
            c.delete(f"/api/providers/{prov['id']}")
            c.post("/api/providers", json={
                "type": "9router", "name": "Router9Bad", "endpoint": f"http://127.0.0.1:{port}/v1",
                "api_key": "wrong-token", "enabled": True,
            })
            r = c.post("/api/gateway/start", json={})
            assert r.status_code == 401
            assert r.json()["detail"]["code"] == "auth_error"
            assert c.get("/api/gateway/status").json()["ownership"] == "none"
    finally:
        Router9Manager(get_settings()).stop()
        get_settings.cache_clear()


def test_lifespan_autostart_and_shutdown_only_managed(isolated_env, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from dovia.api import create_app
    from dovia.config import Settings

    port = _free_port()
    tar_path, sha, _ = _make_artifact(tmp_path)
    entry = _entrypoint()  # no token required for autostart check
    settings = Settings(
        data_dir=isolated_env, router9_port=port, router9_url=f"http://127.0.0.1:{port}/v1",
        router9_version="1.2.3", router9_entrypoint=entry, router9_startup_timeout=5.0,
        managed_9router=True, router9_autostart=True,
    )
    Router9Manager(settings).install(version="1.2.3", artifact_url=str(tar_path), sha256=sha, entrypoint=entry)
    app = create_app(settings)
    with TestClient(app) as c:
        st = c.get("/api/gateway/status").json()
        assert st["ownership"] == "managed", (st, app.state.gateway_error)
        assert st["health"]["state"] == "healthy"
        pid = st["pid"]
        assert pid
    # Shutdown stops the DOVIA-started gateway
    deadline = time.time() + 4
    while time.time() < deadline and check_http_health(settings.router9_url).state != "down":
        time.sleep(0.05)
    assert check_http_health(settings.router9_url).state == "down"
    assert not Router9Manager(settings).pid_file.exists()
