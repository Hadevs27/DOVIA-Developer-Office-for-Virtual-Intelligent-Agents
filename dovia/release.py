"""Release integrity helpers: checksums, manifest, signing hooks (DOV-127).

Signing is delegated to an external tool that owns the publisher key:
- minisign (`minisign -Sm`) preferred if available
- GnuPG (`gpg --armor --detach-sign`) as fallback
The private key never lives in this repository; CI/release operators provide it
via their normal secret store. Verification is read-only and public-key based.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ReleaseIntegrityError(Exception):
    pass


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_checksums(files: list[Path], out_path: Path, *, base_dir: Path | None = None) -> Path:
    lines = []
    for f in sorted(files, key=lambda p: p.name):
        rel = f.name if base_dir is None else str(Path(f).resolve().relative_to(Path(base_dir).resolve()))
        lines.append(f"{sha256_file(f)}  {rel}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def verify_checksums(checksum_file: Path, base_dir: Path | None = None) -> dict[str, Any]:
    base = Path(base_dir) if base_dir else Path(checksum_file).parent
    checked: list[str] = []
    errors: list[str] = []
    for raw in Path(checksum_file).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2 or len(parts[0]) != 64:
            errors.append(f"baris tidak valid: {line[:80]}")
            continue
        expected, name = parts
        target = base / name.strip().lstrip("*")
        if not target.is_file():
            errors.append(f"file hilang: {name}")
            continue
        actual = sha256_file(target)
        if actual != expected.lower():
            errors.append(f"checksum tidak cocok: {name}")
            continue
        checked.append(name.strip())
    if errors:
        raise ReleaseIntegrityError("; ".join(errors))
    if not checked:
        raise ReleaseIntegrityError("tidak ada checksum untuk diverifikasi")
    return {"ok": True, "files": checked, "count": len(checked)}


def signing_tool() -> str | None:
    for tool in ("minisign", "gpg"):
        if shutil.which(tool):
            return tool
    return None


def sign_file(path: Path, *, tool: str | None = None) -> dict[str, Any]:
    path = Path(path)
    tool = tool or signing_tool()
    if tool not in ("minisign", "gpg"):
        raise ReleaseIntegrityError("Tidak ada alat signing (minisign/gpg) di environment ini")
    if tool == "minisign":
        if not shutil.which("minisign"):
            raise ReleaseIntegrityError("minisign tidak tersedia")
        sig = path.with_name(path.name + ".minisig")
        proc = subprocess.run(["minisign", "-Sm", str(path)], capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not sig.is_file():
            raise ReleaseIntegrityError(f"minisign gagal: {(proc.stderr or proc.stdout).strip()[:300]}")
        return {"tool": "minisign", "signature": str(sig)}
    if not shutil.which("gpg"):
        raise ReleaseIntegrityError("gpg tidak tersedia")
    sig = path.with_name(path.name + ".asc")
    proc = subprocess.run(
        ["gpg", "--batch", "--yes", "--armor", "--detach-sign", "--output", str(sig), str(path)],
        capture_output=True, text=True, check=False,
    )
    if proc.returncode != 0 or not sig.is_file():
        raise ReleaseIntegrityError(f"gpg signing gagal: {(proc.stderr or proc.stdout).strip()[:300]}")
    return {"tool": "gpg", "signature": str(sig)}


def verify_signature(path: Path, signature: Path, *, tool: str | None = None) -> dict[str, Any]:
    tool = tool or ("minisign" if str(signature).endswith(".minisig") else "gpg")
    if tool == "minisign":
        cmd = ["minisign", "-Vm", str(path), "-x", str(signature)]
    elif tool == "gpg":
        cmd = ["gpg", "--batch", "--verify", str(signature), str(path)]
    else:
        raise ReleaseIntegrityError(f"alat verifikasi tidak dikenal: {tool}")
    if not shutil.which(cmd[0]):
        raise ReleaseIntegrityError(f"{cmd[0]} tidak tersedia untuk verifikasi tanda tangan")
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise ReleaseIntegrityError(f"verifikasi tanda tangan gagal: {(proc.stderr or proc.stdout).strip()[:300]}")
    return {"ok": True, "tool": tool}


def build_manifest(*, version: str, artifacts: list[Path], out_path: Path, source_commit: str | None = None) -> dict[str, Any]:
    manifest = {
        "name": "dovia",
        "version": version,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source_commit": source_commit,
        "python_requires": ">=3.11",
        "artifacts": [
            {"file": Path(a).name, "bytes": Path(a).stat().st_size, "sha256": sha256_file(Path(a))}
            for a in sorted(artifacts, key=lambda p: p.name)
        ],
    }
    out_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest
