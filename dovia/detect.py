"""Project stack detection and stack/command presets for vibecoder onboarding."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .services import ProjectValidationError, validate_workspace_path
from .workspace import WorkspaceError, WorkspaceGuard

# Presets fill Projects form Stack + Allowed commands. They do not install toolchains
# or scaffold files; users should adjust commands to the tools available locally.
STACK_PRESETS: list[dict[str, Any]] = [
    {
        "id": "web-react-vite",
        "label": "Web · React + Vite",
        "platform": "web",
        "stack": "React + Vite",
        "commands": ["npm install", "npm test", "npm run build"],
    },
    {
        "id": "web-next",
        "label": "Web · Next.js",
        "platform": "web",
        "stack": "Next.js",
        "commands": ["npm install", "npm test", "npm run build"],
    },
    {
        "id": "web-fastapi",
        "label": "Web/API · Python FastAPI",
        "platform": "web",
        "stack": "Python · FastAPI",
        "commands": ["python -m pytest -q"],
    },
    {
        "id": "mobile-flutter",
        "label": "Mobile · Flutter",
        "platform": "mobile",
        "stack": "Flutter / Dart",
        "commands": ["flutter test", "flutter analyze"],
    },
    {
        "id": "mobile-react-native",
        "label": "Mobile · React Native / Expo",
        "platform": "mobile",
        "stack": "React Native / Expo",
        "commands": ["npm install", "npm test"],
    },
    {
        "id": "desktop-electron",
        "label": "Desktop · Electron",
        "platform": "desktop",
        "stack": "Electron",
        "commands": ["npm install", "npm test", "npm run build"],
    },
    {
        "id": "desktop-tauri",
        "label": "Desktop · Tauri",
        "platform": "desktop",
        "stack": "Tauri / Rust Desktop",
        "commands": ["cargo test --manifest-path src-tauri/Cargo.toml", "npm install", "npm test"],
    },
    {
        "id": "desktop-python",
        "label": "Desktop · Python GUI",
        "platform": "desktop",
        "stack": "Python GUI (Tkinter/PySide)",
        "commands": ["python -m pytest -q"],
    },
]


def _uniq(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        if item and item not in out:
            out.append(item)
    return out


def _read_manifest(guard: WorkspaceGuard, rel: str) -> str:
    try:
        return guard.read_file(rel)
    except WorkspaceError:
        return ""


def inspect_project(raw_path: str, data_dir: Path | None = None) -> dict[str, Any]:
    """Detect stack/platform and suggest exact allowlisted commands for a workspace."""
    resolved = validate_workspace_path(raw_path, data_dir)
    guard = WorkspaceGuard(resolved)
    try:
        file_rows = guard.list_files(max_depth=5)
    except WorkspaceError as exc:
        raise ProjectValidationError(str(exc)) from exc
    # Normalize to POSIX separators so manifest checks work on Windows too.
    files = {str(row["path"]).replace("\\", "/") for row in file_rows}
    top = {p.split("/", 1)[0] for p in files}

    evidence: list[str] = []
    hints: list[str] = []
    commands: list[str] = []
    stack = ""
    platform = "unknown"

    package: dict[str, Any] = {}
    if "package.json" in files:
        raw_pkg = _read_manifest(guard, "package.json")
        try:
            parsed = json.loads(raw_pkg) if raw_pkg else {}
            if isinstance(parsed, dict):
                package = parsed
        except (ValueError, TypeError):
            package = {}
        evidence.append("package.json")
    deps: dict[str, Any] = {}
    if package:
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            value = package.get(key)
            if isinstance(value, dict):
                deps.update(value)
    scripts = package.get("scripts") if isinstance(package.get("scripts"), dict) else {}

    manager = "npm"
    if "pnpm-lock.yaml" in files or (resolved / "pnpm-lock.yaml").exists():
        manager = "pnpm"
    elif "yarn.lock" in files or (resolved / "yarn.lock").exists():
        manager = "yarn"
    elif "bun.lockb" in files or "bun.lock" in files:
        manager = "bun"

    def _npm_script(script: str) -> str:
        if script == "test":
            return {"npm": "npm test", "pnpm": "pnpm test", "yarn": "yarn test", "bun": "bun test"}[manager]
        if manager == "pnpm":
            return f"pnpm {script}"
        if manager == "yarn":
            return f"yarn {script}"
        if manager == "bun":
            return f"bun run {script}"
        return f"npm run {script}"

    # JS/TS ecosystem (prefer desktop/mobile markers before generic web framework).
    if package:
        if not (resolved / "node_modules").is_dir():
            commands.append({
                "npm": "npm install", "pnpm": "pnpm install",
                "yarn": "yarn install", "bun": "bun install",
            }[manager])
        if (
            "electron" in deps
            or "electron-builder" in deps
            or "electron-forge" in deps
        ):
            stack, platform = "Electron", "desktop"
            evidence.append("dependency: electron")
        elif (
            "@tauri-apps/api" in deps
            or "@tauri-apps/cli" in deps
            or "src-tauri/Cargo.toml" in files
        ):
            stack, platform = "Tauri / Rust Desktop", "desktop"
            evidence.append("dependency: tauri")
        elif "react-native" in deps or "expo" in deps:
            stack, platform = "React Native / Expo", "mobile"
            evidence.append("dependency: react-native/expo")
        elif "next" in deps:
            stack, platform = "Next.js", "web"
            evidence.append("dependency: next")
        elif "vite" in deps and "react" in deps:
            stack, platform = "React + Vite", "web"
            evidence.append("dependency: react + vite")
        elif "vite" in deps and "vue" in deps:
            stack, platform = "Vue + Vite", "web"
            evidence.append("dependency: vue + vite")
        elif "vite" in deps and "svelte" in deps:
            stack, platform = "Svelte + Vite", "web"
            evidence.append("dependency: svelte + vite")
        elif "vite" in deps:
            stack, platform = "Vite", "web"
            evidence.append("dependency: vite")
        elif "react" in deps:
            stack, platform = "React", "web"
            evidence.append("dependency: react")
        elif "vue" in deps:
            stack, platform = "Vue", "web"
            evidence.append("dependency: vue")
        elif "svelte" in deps:
            stack, platform = "Svelte", "web"
            evidence.append("dependency: svelte")
        elif any(name in deps for name in ("express", "fastify", "koa", "@nestjs/core", "hono")):
            fw = next(name for name in ("express", "fastify", "koa", "@nestjs/core", "hono") if name in deps)
            stack, platform = f"Node.js · {fw}", "web"
            evidence.append(f"dependency: {fw}")
        else:
            stack, platform = "Node.js", "web"
        if "test" in scripts:
            commands.append(_npm_script("test"))
        if "build" in scripts:
            commands.append(_npm_script("build"))
        if "lint" in scripts and len(commands) < 3:
            commands.append(_npm_script("lint"))
        if not commands:
            hints.append("package.json belum punya script test/build/lint; tambahkan command manual.")
        if platform in {"mobile", "desktop"}:
            hints.append(f"Toolchain {platform} harus terpasang lokal sebelum command dijalankan QA.")

    # Tauri can exist without package.json.
    if not stack and ("src-tauri/Cargo.toml" in files or "src-tauri" in top):
        stack, platform = "Tauri / Rust Desktop", "desktop"
        evidence.append("src-tauri/Cargo.toml")
    if stack == "Tauri / Rust Desktop" and "src-tauri/Cargo.toml" in files:
        commands.append("cargo test --manifest-path src-tauri/Cargo.toml")

    # Flutter/Dart
    if not stack and "pubspec.yaml" in files:
        stack, platform = "Flutter / Dart", "mobile"
        evidence.append("pubspec.yaml")
        commands.extend(["flutter test", "flutter analyze"])
        hints.append("Flutter mendukung mobile/desktop/web; butuh Flutter SDK terpasang lokal.")

    # Android native Gradle
    if not stack and (
        "app/src/main/AndroidManifest.xml" in files
        or ("settings.gradle" in files and ("build.gradle" in files or "build.gradle.kts" in files))
        or ("settings.gradle.kts" in files and ("build.gradle" in files or "build.gradle.kts" in files))
    ):
        stack, platform = "Android (Gradle)", "mobile"
        evidence.append("Gradle Android")
        commands.append("./gradlew test" if (resolved / "gradlew").exists() else "gradle test")
        hints.append("Butuh JDK/Android SDK; emulator/device test belum otomatis.")

    # Python web/API/desktop
    python_manifest = next(
        (name for name in ("pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "Pipfile", "manage.py") if name in files),
        "",
    )
    if not stack and python_manifest:
        evidence.append(python_manifest)
        text = "\n".join(
            _read_manifest(guard, name)
            for name in ("pyproject.toml", "requirements.txt", "setup.py", "setup.cfg", "Pipfile")
            if name in files
        ).lower()
        has_tests = any(
            p.startswith("tests/") or Path(p).name.startswith("test_") or Path(p).name.endswith("_test.py")
            for p in files
        )
        if "django" in text or "manage.py" in files:
            stack, platform = "Django", "web"
            commands.append("python manage.py test")
        elif "fastapi" in text:
            stack, platform = "Python · FastAPI", "web"
        elif "flask" in text:
            stack, platform = "Python · Flask", "web"
        elif "streamlit" in text:
            stack, platform = "Python · Streamlit", "web"
        elif any(name in text for name in ("pyside", "pyqt", "tkinter", "kivy")):
            stack, platform = "Python GUI (Tkinter/PySide)", "desktop"
            hints.append("Butuh library GUI dan display/headless test yang sesuai.")
        else:
            stack, platform = "Python", "unknown"
        pytest_detected = "pytest" in text or has_tests
        if pytest_detected and "python manage.py test" not in commands:
            commands.append("python -m pytest -q")
        if not commands:
            commands.append("python -m compileall -q .")
            hints.append("Tidak ada pytest/tests terdeteksi; command default hanya cek sintaks.")
        if stack == "Python · FastAPI" or stack == "Python · Flask":
            hints.append("Jalankan dependency Python terlebih dahulu; QA berjalan di sandbox tanpa jaringan.")

    # Rust (non-Tauri)
    if not stack and "Cargo.toml" in files:
        stack, platform = "Rust", "unknown"
        evidence.append("Cargo.toml")
        commands.append("cargo test")

    # Go
    if not stack and "go.mod" in files:
        stack, platform = "Go", "unknown"
        evidence.append("go.mod")
        commands.append("go test ./...")

    # Static web fallback
    if not stack and any(p.lower().endswith((".html", ".htm")) for p in files):
        stack, platform = "HTML / CSS / JavaScript", "web"
        evidence.append("HTML statis")
        hints.append("Tambahkan command test/build (mis. Playwright/Node) bila tersedia.")

    if not stack:
        hints.append("Stack belum terdeteksi; isi Stack dan Allowed commands secara manual.")

    if platform == "unknown" and stack:
        hints.append("Jenis platform belum dapat dipastikan; pilih/test command sesuai platform target.")

    return {
        "path": str(resolved),
        "stack": stack,
        "platform": platform,
        "suggested_commands": _uniq(commands),
        "evidence": _uniq(evidence),
        "hints": _uniq(hints),
        "presets": STACK_PRESETS,
    }
