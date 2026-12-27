"""Workspace guard, file tools, command allowlist runner, and Git basics.

Security model (PRD §19, TASK DOV-081..DOv-087):
- All paths resolved via realpath and must stay inside the approved workspace root.
- Symlink escape is rejected.
- Secret files are denied by default.
- Commands run without shell, only from the project allowlist, with timeout and output limit.
"""
from __future__ import annotations

import hashlib
import os
import re
import shlex
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SECRET_PATTERNS = [
    r"^\.env(\..*)?$",
    r"\.pem$",
    r"\.key$",
    r"^id_rsa",
    r"^id_ed25519",
    r"^credentials",
    r"^secrets\.(json|yaml|yml|toml)$",
]
IGNORE_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
    "dist", "build", ".next", "target", "vendor", ".dovia",
}
MAX_READ_BYTES = 256_000
MAX_OUTPUT_BYTES = 64_000
MAX_CONTEXT_FILES = 12
MAX_CONTEXT_CHARS = 26_000
MAX_CONTEXT_FILE_CHARS = 6_000
MAX_CONTEXT_SCAN_FILES = 240
TEXT_EXTENSIONS = {
    ".py", ".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".json", ".md", ".txt",
    ".toml", ".yaml", ".yml", ".html", ".htm", ".css", ".scss", ".less", ".vue",
    ".svelte", ".java", ".kt", ".kts", ".swift", ".dart", ".go", ".rs", ".c", ".h",
    ".cpp", ".hpp", ".cs", ".rb", ".php", ".sh", ".bash", ".sql", ".xml", ".gradle",
    ".properties", ".ini", ".cfg",
}
TEXT_KEY_FILENAMES = {
    "readme", "readme.md", "makefile", "dockerfile", "procfile", "gemfile", "podfile",
    "package.json", "pyproject.toml", "requirements.txt", "setup.py", "setup.cfg",
    "pubspec.yaml", "cargo.toml", "go.mod", "build.gradle", "build.gradle.kts",
    "settings.gradle", "settings.gradle.kts", "tsconfig.json", "vite.config.js",
    "vite.config.ts", "next.config.js", "next.config.mjs", "next.config.ts",
}
CONTEXT_LOCK_FILES = {
    "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb", "bun.lock",
    "poetry.lock", "cargo.lock", "composer.lock", "gemfile.lock", "pubspec.lock",
}
CONTEXT_STOPWORDS = {
    "yang", "dan", "untuk", "dengan", "atau", "pada", "dari", "dalam", "akan", "ini", "itu",
    "the", "and", "for", "with", "from", "this", "that", "into", "task", "file", "files",
    "implementation", "implementasi", "buat", "membuat", "gunakan", "menggunakan", "fitur",
    "feature", "acceptance", "criteria", "test", "tests",
}


class WorkspaceError(Exception):
    """Raised for any denied workspace operation."""


def is_secret_name(name: str) -> bool:
    return any(re.search(p, name, re.IGNORECASE) for p in SECRET_PATTERNS)


def split_command(command: str) -> list[str]:
    """Split a configured command string without mangling Windows paths.

    POSIX shlex.split strips backslashes, turning ``C:\\Program Files\\node.exe``
    into ``C:Program Filesnode.exe``. On Windows keep backslashes/quoting and
    strip surrounding quotes from each token instead.
    """
    if os.name != "nt":
        return shlex.split(command)
    tokens = shlex.split(command, posix=False)
    cleaned: list[str] = []
    for token in tokens:
        if len(token) >= 2 and token[0] == token[-1] and token[0] in ("'", '"'):
            token = token[1:-1]
        cleaned.append(token)
    return cleaned


@dataclass
class WriteResult:
    path: str
    backup_path: str | None
    bytes_written: int


class WorkspaceTransaction:
    """Capture original file contents so a multi-file task can be rolled back atomically."""

    def __init__(self, guard: "WorkspaceGuard") -> None:
        self.guard = guard
        self._dir = guard.root / ".dovia" / "transactions" / uuid.uuid4().hex
        self._entries: dict[str, Path | None] = {}
        self._closed = False

    def capture(self, rel_path: str) -> None:
        if self._closed:
            raise WorkspaceError("Transaksi workspace sudah ditutup")
        path = self.guard.resolve(rel_path)
        rel = str(path.relative_to(self.guard.root))
        if rel in self._entries:
            return
        if path.exists() and path.is_file():
            backup = self._dir / "files" / rel
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup)
            self._entries[rel] = backup
        else:
            self._entries[rel] = None

    def rollback(self) -> None:
        if self._closed:
            return
        try:
            for rel, backup in reversed(list(self._entries.items())):
                path = self.guard.resolve(rel)
                if backup is None:
                    if path.exists() and path.is_file():
                        path.unlink()
                    parent = path.parent
                    while parent != self.guard.root:
                        try:
                            parent.rmdir()
                        except OSError:
                            break
                        parent = parent.parent
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(backup, path)
        finally:
            self._closed = True
            self._entries.clear()
            shutil.rmtree(self._dir, ignore_errors=True)

    def commit(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._entries.clear()
        shutil.rmtree(self._dir, ignore_errors=True)


class WorkspaceGuard:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).expanduser().resolve(strict=False)

    def _check_root(self) -> None:
        if not self.root.exists():
            raise WorkspaceError(f"Workspace root tidak ditemukan: {self.root}")
        if not self.root.is_dir():
            raise WorkspaceError(f"Workspace root bukan direktori: {self.root}")

    def resolve(self, rel_path: str) -> Path:
        """Resolve a path inside the workspace; reject traversal and symlink escapes."""
        self._check_root()
        if not rel_path or rel_path in (".", "./"):
            return self.root
        if os.path.isabs(rel_path):
            raise WorkspaceError(f"Path absolut tidak diizinkan: {rel_path}")
        candidate = (self.root / rel_path)
        # Resolve including symlinks
        real = candidate.resolve(strict=False)
        try:
            real.relative_to(self.root)
        except ValueError as exc:
            raise WorkspaceError(f"Path keluar dari workspace: {rel_path}") from exc
        # Symlink segments must not point outside
        return real

    def rel(self, path: Path) -> str:
        return str(path.resolve().relative_to(self.root))

    def list_files(self, subdir: str = ".", max_depth: int = 6) -> list[dict[str, Any]]:
        base = self.resolve(subdir)
        if not base.exists():
            raise WorkspaceError(f"Direktori tidak ditemukan: {subdir}")
        if base.is_file():
            return [{"path": self.rel(base), "type": "file", "size": base.stat().st_size}]
        out: list[dict[str, Any]] = []
        base_depth = len(base.parts)
        for dirpath, dirnames, filenames in os.walk(base):
            current = Path(dirpath)
            depth = len(current.parts) - base_depth
            dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
            if depth >= max_depth:
                dirnames[:] = []
            for fname in sorted(filenames):
                if is_secret_name(fname):
                    continue
                fp = current / fname
                try:
                    # Skip broken symlinks and symlinks escaping the workspace.
                    if fp.is_symlink() and not fp.exists():
                        continue
                    resolved = fp.resolve()
                    rel = str(resolved.relative_to(self.root))
                    if not resolved.is_file():
                        continue
                    size = fp.stat().st_size
                except (OSError, ValueError):
                    continue
                out.append({"path": rel, "type": "file", "size": size})
        return out

    def read_file(self, rel_path: str, max_bytes: int = MAX_READ_BYTES) -> str:
        if is_secret_name(Path(rel_path).name):
            raise WorkspaceError(f"Akses file sensitif ditolak: {rel_path}")
        path = self.resolve(rel_path)
        if not path.is_file():
            raise WorkspaceError(f"File tidak ditemukan: {rel_path}")
        raw = path.read_bytes()[:max_bytes]
        return raw.decode("utf-8", errors="replace")

    def search_in_files(self, query: str, subdir: str = ".") -> list[dict[str, Any]]:
        base = self.resolve(subdir)
        matches = []
        if base.is_file():
            files = [base]
        else:
            files = [base]
            for dirpath, dirnames, filenames in os.walk(base):
                dirnames[:] = [d for d in dirnames if d not in IGNORE_DIRS and not d.startswith(".")]
                for fname in filenames:
                    if not is_secret_name(fname):
                        files.append(Path(dirpath) / fname)
        for fp in files:
            if fp.is_file() and fp.stat().st_size <= MAX_READ_BYTES:
                try:
                    text = fp.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for lineno, line in enumerate(text.splitlines(), 1):
                    if query in line:
                        matches.append({"path": self.rel(fp), "line": lineno, "text": line[:200]})
        return matches

    def _backup(self, path: Path) -> str | None:
        if not path.exists():
            return None
        rel = path.resolve().relative_to(self.root)
        backup_dir = self.root / ".dovia" / "backups"
        digest = hashlib.sha256(str(rel).encode()).hexdigest()[:10]
        backup = backup_dir / rel.parent / f"{rel.name}.{digest}.bak"
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(path, backup)
        return str(backup)

    def write_file(self, rel_path: str, content: str, *, overwrite: bool = False) -> WriteResult:
        if is_secret_name(Path(rel_path).name):
            raise WorkspaceError(f"Menulis file sensitif ditolak: {rel_path}")
        path = self.resolve(rel_path)
        if path.exists() and not overwrite:
            raise WorkspaceError(f"File sudah ada (butuh overwrite): {rel_path}")
        path.parent.mkdir(parents=True, exist_ok=True)
        backup = self._backup(path)
        # Atomic write. newline="" disables newline translation so content is written
        # byte-for-byte as given (Windows would otherwise turn \r\n into \r\r\n).
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8", newline="")
        os.replace(tmp, path)
        return WriteResult(rel_path, backup, len(content.encode()))

    def delete_file(self, rel_path: str) -> str | None:
        path = self.resolve(rel_path)
        if not path.is_file():
            raise WorkspaceError(f"File tidak ditemukan: {rel_path}")
        backup = self._backup(path)
        path.unlink()
        return backup

    def apply_edit(self, rel_path: str, old: str, new: str, *, replace_all: bool = False) -> WriteResult:
        """Apply an exact text replacement to an existing text file with backup.

        Rejects missing/ambiguous matches so an LLM cannot silently corrupt a file.
        """
        if not isinstance(old, str) or not old:
            raise WorkspaceError("Teks lama untuk edit wajib diisi")
        if not isinstance(new, str):
            raise WorkspaceError("Teks pengganti edit harus string")
        path = self.resolve(rel_path)
        if not path.is_file():
            raise WorkspaceError(f"File untuk diedit tidak ditemukan: {rel_path}")
        if path.stat().st_size > MAX_READ_BYTES:
            raise WorkspaceError(f"File terlalu besar untuk diedit: {rel_path}")
        current = self.read_file(rel_path)
        # Normalize CRLF (files created on Windows) so LLM-supplied LF snippets match,
        # then restore the file's original line ending style on write.
        crlf = "\r\n" in current
        normalized = current.replace("\r\n", "\n")
        old_norm = old.replace("\r\n", "\n")
        new_norm = new.replace("\r\n", "\n")
        count = normalized.count(old_norm)
        if count == 0:
            raise WorkspaceError(f"Teks lama tidak ditemukan di {rel_path}; baca ulang isi file sebelum edit")
        if count > 1 and not replace_all:
            raise WorkspaceError(
                f"Teks lama muncul {count}x di {rel_path}; buat lebih spesifik atau set replace_all=true"
            )
        updated = (
            normalized.replace(old_norm, new_norm) if replace_all else normalized.replace(old_norm, new_norm, 1)
        )
        if crlf:
            updated = updated.replace("\n", "\r\n")
        return self.write_file(rel_path, updated, overwrite=True)

    def build_context(
        self,
        query: str = "",
        *,
        max_files: int = MAX_CONTEXT_FILES,
        max_chars: int = MAX_CONTEXT_CHARS,
        max_file_chars: int = MAX_CONTEXT_FILE_CHARS,
    ) -> dict[str, Any]:
        """Collect bounded, relevant text-file contents for an LLM task context.

        Secret names are skipped by list_files/read_file; ignored directories are not walked.
        """
        all_files = self.list_files()
        tokens = [
            t for t in re.findall(r"[A-Za-z0-9_][A-Za-z0-9_.-]{2,}", (query or "").lower())
            if t not in CONTEXT_STOPWORDS
        ]
        tokens = sorted(set(tokens))[:24]
        candidates: list[tuple[float, str]] = []
        for meta in all_files:
            rel = str(meta.get("path", ""))
            path = Path(rel)
            size = int(meta.get("size", 0) or 0)
            if not rel or size > MAX_READ_BYTES:
                continue
            if path.name.lower() in CONTEXT_LOCK_FILES or ".min." in path.name:
                continue
            if path.suffix.lower() not in TEXT_EXTENSIONS and path.name.lower() not in TEXT_KEY_FILENAMES:
                continue
            path_lower = rel.lower()
            score = 0.0
            for tok in tokens:
                if tok in path_lower:
                    score += 5.0
                if tok in path.stem.lower():
                    score += 3.0
            if path.name.lower() in TEXT_KEY_FILENAMES or path.name.lower() == "readme":
                score += 3.0
            candidates.append((score, rel))
        candidates.sort(key=lambda item: (-item[0], item[1]))
        scored: list[tuple[float, str, str]] = []
        for path_score, rel in candidates[:MAX_CONTEXT_SCAN_FILES]:
            try:
                content = self.read_file(rel)
            except WorkspaceError:
                continue
            content_lower = content.lower()
            score = path_score + sum(1.0 for tok in tokens if tok in content_lower)
            scored.append((score, rel, content))
        scored.sort(key=lambda item: (-item[0], item[1]))
        selected: list[dict[str, Any]] = []
        used = 0
        for score, rel, content in scored:
            if len(selected) >= max_files:
                break
            remaining = max_chars - used
            if remaining <= 0:
                break
            piece = content[:max_file_chars]
            truncated = len(content) > len(piece)
            if len(piece) > remaining:
                piece = piece[:remaining]
                truncated = True
            selected.append({
                "path": rel,
                "content": piece,
                "truncated": truncated,
                "score": round(score, 2),
            })
            used += len(piece)
        return {
            "files": selected,
            "total_files": len(all_files),
            "used_chars": used,
            "truncated": len(selected) < len(scored) or any(f["truncated"] for f in selected),
        }

    def apply_patch(self, patch_text: str) -> list[str]:
        """Apply a simple unified diff using the `patch` tool is NOT used; we do a safe replace."""
        changed: list[str] = []
        # Support minimal "*** Update File: path" / "--- a/path" style via replacement blocks
        for block in re.split(r"(?m)^(?=\*\*\* (?:Update|Add) File:)", patch_text):
            m = re.match(r"\*\*\* (Update|Add) File: (.+?)\n", block)
            if not m:
                continue
            action, rel_path = m.group(1), m.group(2).strip()
            if action == "Add":
                content = block.split("\n", 1)[1] if "\n" in block else ""
                self.write_file(rel_path, content, overwrite=True)
                changed.append(rel_path)
                continue
            old = re.search(r"<<<<<<< OLD\n(.*?)\n=======\n(.*?)\n>>>>>>> NEW", block, re.S)
            if not old:
                continue
            current = self.read_file(rel_path)
            if old.group(1) not in current:
                raise WorkspaceError(f"Patch konflik (teks OLD tidak ditemukan): {rel_path}")
            new_content = current.replace(old.group(1), old.group(2), 1)
            self.write_file(rel_path, new_content, overwrite=True)
            changed.append(rel_path)
        return changed

    def get_diff(self) -> list[dict[str, str]]:
        backups = self.root / ".dovia" / "backups"
        if not backups.is_dir():
            return []
        diffs = []
        for bak in sorted(backups.rglob("*.bak")):
            rel_parent = bak.parent.relative_to(backups)
            base = bak.name.rsplit(".", 2)[0]
            original_rel = (rel_parent / base) if str(rel_parent) != "." else Path(base)
            current = self.root / original_rel
            if current.exists():
                before = bak.read_text(encoding="utf-8", errors="replace")
                after = current.read_text(encoding="utf-8", errors="replace")
                if before != after:
                    diffs.append({"path": str(original_rel), "before": before, "after": after})
        return diffs


class CommandRunner:
    def __init__(self, guard: WorkspaceGuard, allowlist: list[str], sandbox_mode: str = "auto") -> None:
        self.guard = guard
        self.allowlist = [c.strip() for c in allowlist if c.strip()]
        self.sandbox_mode = sandbox_mode
        # Normalize allowlist entries to canonical argv form; exact full-command match only.
        self._allowed_argv: set[tuple[str, ...]] = set()
        for entry in self.allowlist:
            try:
                self._allowed_argv.add(tuple(split_command(entry)))
            except ValueError:
                continue

    def _allowed(self, command: list[str]) -> bool:
        if not command:
            return False
        return tuple(command) in self._allowed_argv

    @staticmethod
    def _resolve_windows_argv(command: list[str]) -> list[str]:
        """Resolve npm/pnpm/etc. shims (.cmd/.bat) that CreateProcess cannot launch directly."""
        if os.name != "nt" or not command:
            return command
        resolved = shutil.which(command[0]) or command[0]
        if resolved.lower().endswith((".cmd", ".bat")):
            return ["cmd", "/c", resolved, *command[1:]]
        return [resolved, *command[1:]]

    def run(self, command: list[str], timeout: int = 60, cwd: str = ".") -> dict[str, Any]:
        if not isinstance(command, list) or not all(isinstance(c, str) for c in command):
            raise WorkspaceError("Command harus berupa list string")
        if not self._allowed(command):
            raise WorkspaceError(f"Command tidak ada di allowlist: {' '.join(command)}")
        workdir = self.guard.resolve(cwd)
        if os.name == "nt":
            # Inherit the Windows system environment (SystemRoot, PATHEXT, APPDATA,
            # TEMP, ...) which node/npm/git need; keep HOME inside the workspace and
            # move caches out of the project root.
            env = dict(os.environ)
            cache_dir = self.guard.root / ".dovia" / "cache"
            env["HOME"] = str(self.guard.root)
            env["USERPROFILE"] = str(self.guard.root)
            env.setdefault("npm_config_cache", str(cache_dir / "npm"))
            env.setdefault("PIP_CACHE_DIR", str(cache_dir / "pip"))
        else:
            env = {
                "PATH": os.environ.get("PATH", ""),
                "HOME": str(self.guard.root),
                "LANG": "C.UTF-8",
                "PYTHONUNBUFFERED": "1",
            }
        env["LANG"] = "C.UTF-8"
        env["PYTHONUNBUFFERED"] = "1"
        launch_argv = self._resolve_windows_argv(command)
        from .sandbox import SandboxUnavailable, build_sandbox_argv

        try:
            argv, run_env, sandbox_kind = build_sandbox_argv(
                launch_argv, workspace=self.guard.root, cwd=workdir, env=env, mode=self.sandbox_mode,
            )
        except SandboxUnavailable as exc:
            raise WorkspaceError(str(exc)) from exc
        try:
            proc = subprocess.run(
                argv,
                cwd=str(workdir),
                env=run_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                shell=False,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"command": command, "returncode": -1, "stdout": "", "stderr": "TIMEOUT",
                    "outcome": "timeout", "sandbox": sandbox_kind}
        except OSError as exc:
            return {"command": command, "returncode": -1, "stdout": "", "stderr": str(exc),
                    "outcome": "error", "sandbox": sandbox_kind}
        stdout = proc.stdout[-MAX_OUTPUT_BYTES:]
        stderr = proc.stderr[-MAX_OUTPUT_BYTES:]
        return {
            "command": command,
            "returncode": proc.returncode,
            "stdout": stdout,
            "stderr": stderr,
            "outcome": "pass" if proc.returncode == 0 else "fail",
            "sandbox": sandbox_kind,
        }


class GitTools:
    def __init__(self, guard: WorkspaceGuard) -> None:
        self.guard = guard

    def _git(self, *args: str, timeout: int = 15) -> dict[str, Any]:
        try:
            proc = subprocess.run(
                ["git", *args], cwd=str(self.guard.root), capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout, shell=False, check=False,
            )
            return {"ok": proc.returncode == 0, "stdout": proc.stdout, "stderr": proc.stderr}
        except (OSError, subprocess.TimeoutExpired) as exc:
            return {"ok": False, "stdout": "", "stderr": str(exc)}

    def status(self) -> dict[str, Any]:
        if not (self.guard.root / ".git").exists():
            return {"is_repo": False, "branch": None, "changes": []}
        branch = self._git("rev-parse", "--abbrev-ref", "HEAD")
        st = self._git("status", "--porcelain")
        changes = [line for line in st["stdout"].splitlines() if line.strip()]
        branch_name = branch["stdout"].strip() if branch.get("ok") else None
        return {"is_repo": True, "branch": branch_name or None, "changes": changes}

    def _changed_paths(self) -> list[str]:
        res = self._git("status", "--porcelain=v1", "-z", "--untracked-files=all")
        if not res["ok"]:
            raise WorkspaceError(f"Gagal membaca status Git: {res['stderr'][:200]}")
        tokens = res["stdout"].split("\0")
        paths: list[str] = []
        i = 0
        while i < len(tokens):
            entry = tokens[i]
            i += 1
            if not entry or len(entry) < 4:
                continue
            status = entry[:2]
            path = entry[3:]
            if "R" in status or "C" in status:
                i += 1  # skip original path in -z rename/copy output
            if path and path not in paths:
                paths.append(path)
        return paths

    def _safe_paths(self, paths: list[str]) -> list[str]:
        safe: list[str] = []
        for raw in paths:
            rel = raw.strip()
            if not rel:
                continue
            candidate = Path(rel)
            if candidate.is_absolute() or ".." in candidate.parts:
                continue
            if is_secret_name(candidate.name):
                continue
            if candidate.parts and candidate.parts[0] in {".git", ".dovia"}:
                continue
            try:
                self.guard.resolve(rel)
            except WorkspaceError:
                continue
            if rel not in safe:
                safe.append(rel)
        return safe

    def commit_checkpoint(self, message: str) -> dict[str, Any]:
        """Create a local Git checkpoint commit (never push/merge). Opt-in only."""
        if not (self.guard.root / ".git").exists():
            raise WorkspaceError("Workspace bukan Git repository")
        msg = " ".join((message or "").split()).strip()
        if not msg:
            raise WorkspaceError("Pesan commit wajib diisi")
        msg = msg[:200]
        paths = self._safe_paths(self._changed_paths())
        branch_res = self._git("rev-parse", "--abbrev-ref", "HEAD")
        branch = branch_res["stdout"].strip() or None
        if not paths:
            return {"committed": False, "reason": "no_changes", "branch": branch, "files": []}
        add = self._git("add", "--", *paths)
        if not add["ok"]:
            raise WorkspaceError(f"git add gagal: {add['stderr'].strip()[:200]}")
        staged_res = self._git("diff", "--cached", "--name-only", "-z")
        staged = [p for p in staged_res["stdout"].split("\0") if p]
        unsafe = [
            p for p in staged
            if is_secret_name(Path(p).name) or (Path(p).parts and Path(p).parts[0] in {".git", ".dovia"})
        ]
        if unsafe:
            self._git("reset", "-q", "--", *paths)
            raise WorkspaceError(
                "Commit dibatalkan: file sensitif/.dovia ditemukan di staging: " + ", ".join(unsafe[:5])
            )
        quiet = self._git("diff", "--cached", "--quiet")
        if quiet["ok"]:
            return {"committed": False, "reason": "no_changes", "branch": branch, "files": []}
        commit = self._git("commit", "-m", msg, timeout=30)
        if not commit["ok"]:
            raise WorkspaceError(f"git commit gagal: {(commit['stderr'] or commit['stdout']).strip()[:300]}")
        head = self._git("rev-parse", "--short", "HEAD")
        return {
            "committed": True,
            "branch": branch,
            "commit": head["stdout"].strip(),
            "message": msg,
            "files": staged,
        }
