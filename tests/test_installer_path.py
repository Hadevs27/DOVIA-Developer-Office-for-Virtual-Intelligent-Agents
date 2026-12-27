"""Installer PATH handling tests (DOV-125).

These tests exercise the shell helper functions without creating a venv; the
full wheel install is covered by the release smoke checklist.
"""
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
INSTALL_SH = ROOT / "packaging" / "install.sh"

# install.sh is POSIX-only (Linux/macOS); Windows uses packaging/install.ps1.
pytestmark = pytest.mark.skipif(
    sys.platform == "win32" or shutil.which("bash") is None,
    reason="install.sh tests require a POSIX shell (Linux/macOS)",
)


def _run_bash(script: str, home: Path, extra_env: dict | None = None):
    env = os.environ.copy()
    env.update({"HOME": str(home), "SHELL": "/bin/bash"})
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        ["bash", "-c", script],
        cwd=ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_path_block_idempotent_shell_valid_and_removable(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    custom_bin = str(home / "a b'q$x`y" / "bin")
    qbin = shlex.quote(custom_bin)
    script = f"""
set -euo pipefail
DOVIA_INSTALLER_LIB_ONLY=1 source "{INSTALL_SH}"
rc="$HOME/.bashrc"
printf 'export FOO=1\\n' > "$rc"
upsert_path_block "$rc" {qbin}
first="$(cat "$rc")"
upsert_path_block "$rc" {qbin}
[ "$first" = "$(cat "$rc")" ]
grep -Fq '# >>> DOVIA PATH >>>' "$rc"
grep -Fq 'export FOO=1' "$HOME/.bashrc.dovia.bak"
sh -c '. "$1"; printf "%s" "$PATH"' sh "$rc" | grep -Fq {qbin}
PATH={shlex.quote('/usr/bin:/bin:' + custom_bin)} path_contains_dir {qbin}
! PATH={shlex.quote('/usr/bin:/bin')} path_contains_dir {qbin}
remove_path_block "$rc"
[ "$(cat "$rc")" = "export FOO=1" ]
"""
    res = _run_bash(script, home)
    assert res.returncode == 0, res.stderr


def test_choose_rc_files_matches_shell(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".bash_profile").write_text("")
    script = f"""
set -euo pipefail
DOVIA_INSTALLER_LIB_ONLY=1 source "{INSTALL_SH}"
choose_rc_files
printf '%s\\n' "${{RC_FILES[@]}}"
"""
    bash = _run_bash(script, home)
    assert bash.returncode == 0, bash.stderr
    assert bash.stdout.splitlines() == [
        str(home / ".bashrc"),
        str(home / ".profile"),
        str(home / ".bash_profile"),
    ]
    zsh = _run_bash(script, home, {"SHELL": "/bin/zsh"})
    assert zsh.returncode == 0, zsh.stderr
    assert zsh.stdout.splitlines() == [str(home / ".zshrc")]
    fish = _run_bash(script, home, {"SHELL": "/usr/bin/fish"})
    assert fish.returncode == 0, fish.stderr
    assert fish.stdout.splitlines() == [
        str(home / ".config" / "fish" / "config.fish")
    ]


def test_uninstall_removes_launcher_path_block_but_keeps_data(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    prefix = tmp_path / "app"
    bin_dir = tmp_path / "bin"
    prefix.mkdir()
    bin_dir.mkdir()
    data_dir = home / ".dovia"
    data_dir.mkdir()
    (data_dir / "dovia.db").write_text("keep")
    launcher = bin_dir / "dovia"
    launcher.write_text("#!/usr/bin/env bash\n# DOVIA_LAUNCHER\nexec true\n")
    (home / ".bashrc").write_text(
        "export FOO=1\n# >>> DOVIA PATH >>>\nold\n# <<< DOVIA PATH <<<\n"
    )
    (home / ".zshrc").write_text(
        "# >>> DOVIA PATH >>>\nold\n# <<< DOVIA PATH <<<\nexport BAR=2\n"
    )

    env = {
        "HOME": str(home),
        "DOVIA_DATA_DIR": str(data_dir),
        "SHELL": "/bin/bash",
    }
    res = subprocess.run(
        [
            "bash",
            str(INSTALL_SH),
            "--uninstall",
            "--prefix",
            str(prefix),
            "--bin-dir",
            str(bin_dir),
        ],
        cwd=ROOT,
        env={**os.environ, **env},
        text=True,
        capture_output=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert not launcher.exists()
    assert not prefix.exists()
    assert (data_dir / "dovia.db").read_text() == "keep"
    bashrc = (home / ".bashrc").read_text()
    assert "DOVIA PATH" not in bashrc
    assert "export FOO=1" in bashrc
    zshrc = (home / ".zshrc").read_text()
    assert "DOVIA PATH" not in zshrc
    assert "export BAR=2" in zshrc


def test_uninstall_does_not_remove_non_dovia_launcher(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    launcher = bin_dir / "dovia"
    launcher.write_text("#!/bin/sh\necho other\n")
    res = subprocess.run(
        [
            "bash",
            str(INSTALL_SH),
            "--uninstall",
            "--prefix",
            str(tmp_path / "missing-app"),
            "--bin-dir",
            str(bin_dir),
        ],
        cwd=ROOT,
        env={**os.environ, "HOME": str(home)},
        text=True,
        capture_output=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert launcher.exists()
    assert "bukan launcher DOVIA" in res.stdout
