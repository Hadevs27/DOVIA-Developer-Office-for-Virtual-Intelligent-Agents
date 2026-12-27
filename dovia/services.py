"""Project + workflow service helpers (validation, creation)."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from .models import Project, ProjectPolicy
from .schemas import ProjectCreate


class ProjectValidationError(Exception):
    pass


def validate_workspace_path(raw_path: str, data_dir: Path | None = None) -> Path:
    if not raw_path or not raw_path.strip():
        raise ProjectValidationError("Workspace path wajib diisi")
    p = Path(raw_path).expanduser()
    if not p.is_absolute():
        raise ProjectValidationError("Workspace path harus absolut (contoh: /home/user/project)")
    resolved = p.resolve()
    if not resolved.exists():
        raise ProjectValidationError(f"Workspace tidak ditemukan: {resolved}")
    if not resolved.is_dir():
        raise ProjectValidationError(f"Workspace bukan direktori: {resolved}")
    if not resolved.is_dir() or not (resolved.exists()):
        raise ProjectValidationError("Workspace tidak valid")
    # Must not be filesystem root or home root (too broad)
    if resolved == resolved.parent:
        raise ProjectValidationError("Workspace tidak boleh root filesystem")
    if resolved == Path.home().resolve():
        raise ProjectValidationError("Workspace tidak boleh home directory langsung; pilih folder proyek")
    if data_dir is not None:
        try:
            resolved.relative_to(Path(data_dir).resolve())
            raise ProjectValidationError("Workspace tidak boleh berada di dalam data directory DOVIA")
        except ValueError:
            pass
    return resolved


def create_project(db: Session, payload: ProjectCreate) -> Project:
    from .config import resolve_settings

    settings = resolve_settings()
    resolved = validate_workspace_path(payload.workspace_path, settings.data_dir)
    project = Project(
        name=payload.name.strip(),
        description=payload.description,
        workspace_path=str(resolved),
        stack=payload.stack,
        instructions=payload.instructions,
    )
    db.add(project)
    db.flush()
    policy = ProjectPolicy(
        project_id=project.id,
        allowed_paths=payload.allowed_paths or ["."],
        allowed_commands=payload.allowed_commands,
        data_policy=payload.data_policy,
    )
    db.add(policy)
    db.commit()
    db.refresh(project)
    return project


def is_browsable_workspace_path(path: Path, data_dir: Path | None = None) -> tuple[bool, str | None]:
    try:
        validate_workspace_path(str(path), data_dir)
        return True, None
    except ProjectValidationError as exc:
        return False, str(exc)


def browse_directories(raw_path: str | None, data_dir: Path | None = None) -> dict:
    """List local subdirectories for the in-app folder picker (loopback-only API)."""
    raw = (raw_path or "").strip()
    try:
        base = Path(raw).expanduser() if raw else Path.home()
    except RuntimeError as exc:
        raise ProjectValidationError("Folder home tidak dapat ditentukan") from exc
    if not base.is_absolute():
        raise ProjectValidationError("Path folder harus absolut")
    try:
        resolved = base.resolve(strict=True)
    except FileNotFoundError:
        raise ProjectValidationError(f"Folder tidak ditemukan: {base}") from None
    except (OSError, RuntimeError, ValueError) as exc:
        raise ProjectValidationError(f"Tidak dapat mengakses folder: {base}") from exc
    if not resolved.is_dir():
        raise ProjectValidationError(f"Path bukan direktori: {resolved}")
    try:
        entries = list(resolved.iterdir())
    except PermissionError as exc:
        raise ProjectValidationError(f"Tidak memiliki izin membaca folder: {resolved}") from exc
    except OSError as exc:
        raise ProjectValidationError(f"Gagal membaca folder: {resolved}") from exc
    directories: list[dict[str, str]] = []
    for entry in entries:
        if entry.name.startswith("."):
            continue
        try:
            if not entry.is_dir():
                continue
        except OSError:
            continue
        directories.append({"name": entry.name, "path": str(entry)})
    directories.sort(key=lambda item: item["name"].casefold())
    selectable, reason = is_browsable_workspace_path(resolved, data_dir)
    try:
        home = str(Path.home().resolve())
    except (OSError, RuntimeError):
        home = str(resolved)
    return {
        "path": str(resolved),
        "parent": str(resolved.parent) if resolved != resolved.parent else None,
        "home": home,
        "selectable": selectable,
        "reason": reason,
        "directories": directories,
    }


def project_to_dict(project: Project) -> dict:
    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "workspace_path": project.workspace_path,
        "stack": project.stack,
        "instructions": project.instructions,
        "allowed_paths": project.policy.allowed_paths if project.policy else [],
        "allowed_commands": project.policy.allowed_commands if project.policy else [],
        "data_policy": project.policy.data_policy if project.policy else "local_first",
        "created_at": project.created_at,
    }


def create_default_project_if_none(db: Session) -> Project | None:
    """Create a safe sandbox sample project so the dashboard works on first run."""
    if db.query(Project).count() > 0:
        return None
    from .config import resolve_settings

    settings = resolve_settings()
    base = settings.data_dir / "workspaces" / "sample-project"
    base.mkdir(parents=True, exist_ok=True)
    (base / "README.md").write_text(
        "# Sample Project\n\nWorkspace contoh untuk DOVIA.\n", encoding="utf-8"
    )
    (base / "app.py").write_text(
        '"""Sample app for DOVIA demo."""\n\n\ndef greet(name: str) -> str:\n    return f"Halo, {name}!"\n',
        encoding="utf-8",
    )
    # Trusted internal workspace: created directly, bypassing user-input validation.
    project = Project(
        name="Sample Project",
        description="Proyek contoh lokal yang dibuat otomatis oleh DOVIA.",
        workspace_path=str(base.resolve()),
        stack="Python",
        instructions="Jaga perubahan tetap kecil dan teruji.",
    )
    db.add(project)
    db.flush()
    db.add(ProjectPolicy(
        project_id=project.id,
        allowed_paths=["."],
        allowed_commands=["python -c \"print('dovia smoke test')\""],
        data_policy="local_first",
    ))
    db.commit()
    db.refresh(project)
    return project
