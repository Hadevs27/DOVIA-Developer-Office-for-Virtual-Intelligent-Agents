#!/usr/bin/env python3
"""Build/verify DOVIA source release artifacts with checksums and optional signature.

Usage:
  python scripts/release.py build [--sign]
  python scripts/release.py verify [--signature dist/SHA256SUMS.minisig|.asc]
  python scripts/release.py sign [target]
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dovia import __version__  # noqa: E402
from dovia.release import (  # noqa: E402
    ReleaseIntegrityError,
    build_manifest,
    sign_file,
    verify_checksums,
    verify_signature,
    write_checksums,
)


def _dist_files(dist: Path) -> list[Path]:
    return sorted([p for p in dist.iterdir() if p.is_file() and (p.suffix in (".whl", ".gz", ".exe", ".dmg", ".AppImage", ".deb", ".rpm", ".msi", ".pkg"))])


def cmd_build(args: argparse.Namespace) -> int:
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for old in _dist_files(dist):
        old.unlink()
    for old in (dist / "SHA256SUMS", dist / "release-manifest.json", dist / "SHA256SUMS.minisig", dist / "SHA256SUMS.asc"):
        old.unlink(missing_ok=True)
    subprocess.run([sys.executable, "-m", "build", "--outdir", str(dist)], cwd=ROOT, check=True)
    files = _dist_files(dist)
    checksums = write_checksums(files, dist / "SHA256SUMS")
    commit = None
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False).stdout.strip() or None
    except Exception:
        pass
    manifest = build_manifest(version=__version__, artifacts=files, out_path=dist / "release-manifest.json", source_commit=commit)
    print(f"Built {len(files)} artifact(s) for DOVIA {__version__}:")
    for a in manifest["artifacts"]:
        print(f"  {a['sha256']}  {a['file']} ({a['bytes']} bytes)")
    print(f"Checksums: {checksums}")
    if args.sign:
        sig = sign_file(checksums)
        print(f"Signature: {sig['signature']} ({sig['tool']})")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    dist = ROOT / "dist"
    checksums = Path(args.checksums) if args.checksums else dist / "SHA256SUMS"
    info = verify_checksums(checksums)
    print(f"Checksums OK: {info['count']} file(s) terverifikasi")
    sig_path = Path(args.signature) if args.signature else None
    if not sig_path:
        for cand in ("SHA256SUMS.minisig", "SHA256SUMS.asc"):
            if (dist / cand).is_file():
                sig_path = dist / cand
                break
    if sig_path:
        res = verify_signature(checksums, sig_path)
        print(f"Signature OK ({res['tool']}): {sig_path}")
    else:
        print("Signature: tidak ditemukan (checksum sha256 saja)")
    return 0


def cmd_sign(args: argparse.Namespace) -> int:
    target = Path(args.target) if args.target else ROOT / "dist" / "SHA256SUMS"
    sig = sign_file(target)
    print(f"Signed {target} -> {sig['signature']} ({sig['tool']})")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--sign", action="store_true")
    v = sub.add_parser("verify")
    v.add_argument("--checksums", default="")
    v.add_argument("--signature", default="")
    s = sub.add_parser("sign")
    s.add_argument("target", nargs="?", default="")
    args = parser.parse_args()
    try:
        if args.cmd == "build":
            return cmd_build(args)
        if args.cmd == "verify":
            return cmd_verify(args)
        return cmd_sign(args)
    except (ReleaseIntegrityError, subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"release error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":

    raise SystemExit(main())
