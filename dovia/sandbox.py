"""OS-level sandbox wrappers for allowed commands (PRD §19, DOV-086).

Strategy per OS:
- Linux: bubblewrap (`bwrap`) — filesystem read-only except the approved
  workspace, private /tmp tmpfs, no network, new session/pid namespace.
- macOS: `sandbox-exec` profile allowing reads system-wide and writes only to
  the workspace + a sandbox HOME.
- Windows / others: no built-in wrapper available here -> "restricted" mode
  (allowlist exact argv, shell=False, minimal env, timeout). With
  `DOVIA_SANDBOX_MODE=required` commands are refused when no OS sandbox exists.

The wrapper never changes the approved command argv; it only runs it inside the
isolation boundary. If the sandbox binary is unavailable in `auto` mode the
runner reports `sandbox_mode="restricted"` so the limitation is observable.
"""
from __future__ import annotations

import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SANDBOX_MODES = ("auto", "required", "off")


class SandboxUnavailable(Exception):
    """Raised in required mode when no OS sandbox can be enforced."""


@dataclass
class SandboxStatus:
    kind: str  # bwrap | sandbox-exec | restricted | off
    available: bool
    reason: str
    mode: str


def sandbox_status(mode: str = "auto", platform_name: str | None = None) -> SandboxStatus:
    mode = mode if mode in SANDBOX_MODES else "auto"
    system = platform_name or platform.system().lower()
    if mode == "off":
        return SandboxStatus("off", False, "sandbox mode off", mode)
    if system.startswith("linux"):
        if shutil.which("bwrap"):
            return SandboxStatus("bwrap", True, "bubblewrap tersedia", mode)
        return SandboxStatus("restricted", False, "bwrap tidak terpasang", mode)
    if system.startswith("darwin"):
        if shutil.which("sandbox-exec"):
            return SandboxStatus("sandbox-exec", True, "sandbox-exec tersedia", mode)
        return SandboxStatus("restricted", False, "sandbox-exec tidak ditemukan", mode)
    return SandboxStatus("restricted", False, f"belum ada wrapper sandbox untuk {system}", mode)


def macos_profile(workspace: Path, home: Path) -> str:
    ws = str(workspace).replace('"', '\\"')
    hm = str(home).replace('"', '\\"')
    return (
        "(version 1)\n"
        "(deny default)\n"
        "(allow process*)\n"
        "(allow sysctl-read)\n"
        "(allow mach-lookup)\n"
        "(allow file-read* (subpath \"/\"))\n"
        f"(allow file-write* (subpath \"{ws}\") (subpath \"{hm}\") (subpath \"/private/tmp\"))\n"
    )


def build_sandbox_argv(
    command: list[str],
    *,
    workspace: Path,
    cwd: Path,
    env: dict[str, str],
    mode: str = "auto",
    platform_name: str | None = None,
) -> tuple[list[str], dict[str, str], str]:
    """Return (argv, env, sandbox_kind) wrapping `command` in an OS sandbox.

    Raises SandboxUnavailable when mode=required and no sandbox is available.
    """
    status = sandbox_status(mode, platform_name)
    if status.kind == "off":
        return list(command), dict(env), "off"
    if not status.available:
        if status.mode == "required":
            raise SandboxUnavailable(f"Sandbox OS wajib tetapi tidak tersedia: {status.reason}")
        return list(command), dict(env), "restricted"

    workspace = workspace.resolve()
    cwd = cwd.resolve()
    sandbox_home = workspace / ".dovia" / "sandbox-home"
    sandbox_home.mkdir(parents=True, exist_ok=True)

    if status.kind == "bwrap":
        bwrap = shutil.which("bwrap") or "bwrap"
        argv = [
            bwrap,
            "--die-with-parent", "--unshare-all", "--new-session",
            "--ro-bind", "/", "/",
            "--dev-bind", "/dev", "/dev",
            "--proc", "/proc",
            "--tmpfs", "/tmp",
            "--bind", str(workspace), str(workspace),
            "--bind", str(sandbox_home), str(sandbox_home),
            "--chdir", str(cwd),
            "--clearenv",
            "--setenv", "PATH", env.get("PATH", "/usr/bin:/bin"),
            "--setenv", "HOME", str(sandbox_home),
            "--setenv", "LANG", env.get("LANG", "C.UTF-8"),
            "--setenv", "PYTHONUNBUFFERED", "1",
            "--",
            *command,
        ]
        clean_env = {k: v for k, v in env.items() if k in ("PATH", "LANG", "PYTHONUNBUFFERED")}
        return argv, clean_env, "bwrap"

    if status.kind == "sandbox-exec":
        profile = macos_profile(workspace, sandbox_home)
        wrapper_env = dict(env)
        wrapper_env["HOME"] = str(sandbox_home)
        argv = ["/usr/bin/sandbox-exec", "-p", profile, *command]
        return argv, wrapper_env, "sandbox-exec"

    return list(command), dict(env), "restricted"


def sandbox_env_describe(mode: str = "auto") -> dict[str, Any]:
    st = sandbox_status(mode)
    return {"kind": st.kind, "available": st.available, "reason": st.reason, "mode": st.mode}
