"""OS sandbox tests (DOV-086): wrapper selection, bwrap isolation, required mode."""
import shlex
import shutil
import sys

import pytest

from dovia.sandbox import (
    SandboxUnavailable,
    build_sandbox_argv,
    macos_profile,
    sandbox_status,
)
from dovia.workspace import CommandRunner, WorkspaceError, WorkspaceGuard

HAS_BWRAP = bool(shutil.which("bwrap")) and sys.platform.startswith("linux")


def test_status_by_platform(monkeypatch):
    assert sandbox_status("off").kind == "off"
    monkeypatch.setattr(shutil, "which", lambda name: "/usr/bin/bwrap" if name == "bwrap" else None)
    st = sandbox_status("auto", "linux")
    assert st.kind == "bwrap" and st.available
    st = sandbox_status("auto", "darwin")
    assert st.kind == "restricted" and not st.available
    st = sandbox_status("auto", "windows")
    assert st.kind == "restricted" and "windows" in st.reason


def test_required_mode_refuses_without_sandbox(monkeypatch, workspace):
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SandboxUnavailable):
        build_sandbox_argv(["python", "-c", "print(1)"], workspace=workspace, cwd=workspace,
                           env={"PATH": "/usr/bin"}, mode="required", platform_name="linux")
    with pytest.raises(WorkspaceError):
        CommandRunner(WorkspaceGuard(workspace), ["python -c \"print(1)\""], sandbox_mode="required").run(
            ["python", "-c", "print(1)"]
        )


def test_off_mode_passthrough(workspace):
    argv, env, kind = build_sandbox_argv(["echo", "hi"], workspace=workspace, cwd=workspace,
                                         env={"PATH": "/usr/bin"}, mode="off")
    assert argv == ["echo", "hi"] and env == {"PATH": "/usr/bin"} and kind == "off"


def test_macos_profile_scopes_writes(workspace, tmp_path):
    profile = macos_profile(workspace, tmp_path / "home")
    assert "(deny default)" in profile
    assert f'(allow file-write* (subpath "{workspace}")' in profile


@pytest.mark.skipif(not HAS_BWRAP, reason="bubblewrap tidak tersedia")
def test_bwrap_isolates_filesystem_and_network(workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    cmd = (
        "import pathlib, socket, sys\n"
        "pathlib.Path('inside.txt').write_text('ok')\n"
        "try:\n"
        "    pathlib.Path(%r).write_text('bad'); print('OUTSIDE_WRITE_ALLOWED')\n"
        "except Exception as exc:\n"
        "    print('outside_blocked', type(exc).__name__)\n"
        "try:\n"
        "    socket.create_connection(('1.1.1.1', 80), timeout=1); print('NET_ALLOWED')\n"
        "except Exception as exc:\n"
        "    print('net_blocked', type(exc).__name__)\n"
    ) % str(outside / "escape.txt")
    runner = CommandRunner(WorkspaceGuard(workspace), [shlex.join(["python", "-c", cmd])], sandbox_mode="auto")
    res = runner.run(["python", "-c", cmd])
    assert res["returncode"] == 0, res["stderr"]
    assert res["sandbox"] == "bwrap"
    assert "OUTSIDE_WRITE_ALLOWED" not in res["stdout"]
    assert "NET_ALLOWED" not in res["stdout"]
    assert "net_blocked" in res["stdout"]
    assert (workspace / "inside.txt").read_text() == "ok"
    assert not (outside / "escape.txt").exists()
