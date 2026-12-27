"""Workspace guard, file tools, command allowlist tests (DOV-081..087)."""
from pathlib import Path

import pytest

from dovia.workspace import (
    CommandRunner,
    GitTools,
    WorkspaceError,
    WorkspaceGuard,
)


def test_path_traversal_rejected(workspace):
    g = WorkspaceGuard(workspace)
    with pytest.raises(WorkspaceError):
        g.resolve("../outside.txt")
    with pytest.raises(WorkspaceError):
        g.read_file("/etc/passwd")


def test_symlink_escape_rejected(workspace, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("rahasia", encoding="utf-8")
    (workspace / "link.txt").symlink_to(secret)
    g = WorkspaceGuard(workspace)
    with pytest.raises(WorkspaceError):
        g.resolve("link.txt")


def test_secret_files_denied(workspace):
    (workspace / ".env").write_text("API_KEY=123", encoding="utf-8")
    g = WorkspaceGuard(workspace)
    with pytest.raises(WorkspaceError):
        g.read_file(".env")
    names = [f["path"] for f in g.list_files()]
    assert ".env" not in names
    with pytest.raises(WorkspaceError):
        g.write_file("server.key", "x")


def test_write_creates_backup_and_diff(workspace):
    g = WorkspaceGuard(workspace)
    res = g.write_file("README.md", "# Updated\n", overwrite=True)
    assert res.backup_path and Path(res.backup_path).exists()
    diffs = g.get_diff()
    assert diffs and diffs[0]["path"] == "README.md"
    assert "Updated" in diffs[0]["after"]


def test_command_allowlist(workspace):
    runner = CommandRunner(WorkspaceGuard(workspace), ["python -c 'print(1)'", "python -c \"print('ok')\""])
    with pytest.raises(WorkspaceError):
        runner.run(["rm", "-rf", "/"])
    # shell metacharacters are not executed because no shell is used
    res = runner.run(["python", "-c", "print('ok')"])
    assert res["returncode"] == 0
    assert "ok" in res["stdout"]


def test_command_exact_allowlist_blocks_extra_args(workspace):
    runner = CommandRunner(WorkspaceGuard(workspace), ["python -c \"print('ok')\""])
    with pytest.raises(WorkspaceError):
        runner.run(["python", "-c", "import os; os.system('id')"])


def test_git_tools_non_repo(workspace):
    assert GitTools(WorkspaceGuard(workspace)).status()["is_repo"] is False


def test_git_tools_repo(workspace):
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    status = GitTools(WorkspaceGuard(workspace)).status()
    assert status["is_repo"] is True


def test_apply_edit_requires_unique_match_and_creates_backup(workspace):
    g = WorkspaceGuard(workspace)
    target = workspace / "app.py"
    target.write_text("value = 1\nvalue = 1\n", encoding="utf-8")
    with pytest.raises(WorkspaceError):
        g.apply_edit("app.py", "missing", "x")
    with pytest.raises(WorkspaceError):  # ambiguous unless replace_all
        g.apply_edit("app.py", "value = 1", "value = 2")
    res = g.apply_edit("app.py", "value = 1", "value = 2", replace_all=True)
    assert target.read_text(encoding="utf-8") == "value = 2\nvalue = 2\n"
    assert res.backup_path and Path(res.backup_path).exists()
    with pytest.raises(WorkspaceError):
        g.apply_edit("app.py", "", "x")
    with pytest.raises(WorkspaceError):
        g.apply_edit(".env", "a", "b")


def test_build_context_ranks_relevant_files_and_excludes_secrets(workspace, tmp_path):
    (workspace / "app.py").write_text(
        "def greet(name: str) -> str:\n    return f'Halo, {name}!'\n", encoding="utf-8"
    )
    (workspace / "notes.md").write_text("# notes\nrandom text\n", encoding="utf-8")
    (workspace / "node_modules").mkdir()
    (workspace / "node_modules" / "big.js").write_text("greet", encoding="utf-8")
    (workspace / ".env").write_text("SECRET_TOKEN=greet-secret", encoding="utf-8")
    g = WorkspaceGuard(workspace)
    ctx = g.build_context("Perbarui fungsi greet di app.py")
    paths = [f["path"] for f in ctx["files"]]
    assert paths[0] == "app.py"
    assert "README.md" in paths and "notes.md" in paths
    assert ".env" not in paths
    assert all(not p.startswith("node_modules/") for p in paths)
    assert "SECRET_TOKEN" not in "".join(f["content"] for f in ctx["files"])
    assert ctx["total_files"] == 3

    small = g.build_context("app", max_files=1, max_chars=50, max_file_chars=500)
    assert len(small["files"]) == 1
    assert small["used_chars"] <= 50
    assert small["truncated"] is True


def test_git_commit_checkpoint_excludes_secrets(workspace):
    import subprocess

    subprocess.run(["git", "init", "-q"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.email", "dovia@test.local"], cwd=workspace, check=True)
    subprocess.run(["git", "config", "user.name", "DOVIA Test"], cwd=workspace, check=True)
    (workspace / "app.py").write_text("print('hi')\n", encoding="utf-8")
    (workspace / ".env").write_text("API_KEY=secret\n", encoding="utf-8")
    (workspace / ".dovia" / "backups").mkdir(parents=True)
    (workspace / ".dovia" / "backups" / "old.bak").write_text("old", encoding="utf-8")

    tools = GitTools(WorkspaceGuard(workspace))
    res = tools.commit_checkpoint("checkpoint: initial")
    assert res["committed"] is True
    assert "app.py" in res["files"]
    assert ".env" not in res["files"]
    assert not any(f.startswith(".dovia/") for f in res["files"])
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=workspace, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert "app.py" in tracked
    assert ".env" not in tracked

    # Second call without safe changes reports no_changes (secret remains untracked).
    again = tools.commit_checkpoint("checkpoint: again")
    assert again["committed"] is False and again["reason"] == "no_changes"
    with pytest.raises(WorkspaceError):
        tools.commit_checkpoint("   ")
