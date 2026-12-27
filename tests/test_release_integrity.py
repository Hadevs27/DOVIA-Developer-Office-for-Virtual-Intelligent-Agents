"""Release integrity tests (DOV-127): checksums, manifest, failure/tamper, signing hook."""
import json
import subprocess
from pathlib import Path

import pytest

from dovia.release import (
    ReleaseIntegrityError,
    build_manifest,
    sign_file,
    verify_checksums,
    verify_signature,
    write_checksums,
)


def test_checksums_roundtrip_and_tamper_detection(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    a = dist / "dovia-0.1.0-py3-none-any.whl"
    b = dist / "dovia-0.1.0.tar.gz"
    a.write_bytes(b"wheel-bytes")
    b.write_bytes(b"sdist-bytes")
    sums = write_checksums([a, b], dist / "SHA256SUMS")
    lines = sums.read_text().strip().splitlines()
    assert len(lines) == 2 and all(len(line.split()[0]) == 64 for line in lines)
    info = verify_checksums(sums)
    assert info["ok"] and info["count"] == 2

    # Tampered artifact is detected
    b.write_bytes(b"sdist-bytes-modified")
    with pytest.raises(ReleaseIntegrityError, match="tidak cocok"):
        verify_checksums(sums)
    b.write_bytes(b"sdist-bytes")
    assert verify_checksums(sums)["ok"]

    # Missing file detected
    a.unlink()
    with pytest.raises(ReleaseIntegrityError, match="hilang"):
        verify_checksums(sums)


def test_manifest_matches_artifacts(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    files = []
    for name in ("dovia-0.1.0-py3-none-any.whl", "dovia-0.1.0.tar.gz"):
        p = dist / name
        p.write_bytes(name.encode() * 10)
        files.append(p)
    manifest = build_manifest(version="0.1.0", artifacts=files, out_path=dist / "release-manifest.json", source_commit="abc123")
    on_disk = json.loads((dist / "release-manifest.json").read_text())
    assert on_disk["version"] == "0.1.0" and on_disk["source_commit"] == "abc123"
    assert [a["file"] for a in manifest["artifacts"]] == sorted(f.name for f in files)
    for art in manifest["artifacts"]:
        assert len(art["sha256"]) == 64 and art["bytes"] > 0


def test_signature_requires_available_tool_and_verifies(tmp_path, monkeypatch):
    target = tmp_path / "SHA256SUMS"
    target.write_text("abc  file\n")
    # No minisign/gpg in PATH -> clear error, never silently succeed
    monkeypatch.setattr("dovia.release.shutil.which", lambda name: None)
    with pytest.raises(ReleaseIntegrityError, match="Tidak ada alat signing"):
        sign_file(target)
    with pytest.raises(ReleaseIntegrityError, match="tidak tersedia"):
        verify_signature(target, tmp_path / "SHA256SUMS.asc", tool="gpg")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "ok", "")

    monkeypatch.setattr("dovia.release.shutil.which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr("dovia.release.subprocess.run", fake_run)
    sig = tmp_path / "SHA256SUMS.asc"
    sig.write_text("sig")
    res = verify_signature(target, sig, tool="gpg")
    assert res["ok"] is True and calls[0][:4] == ["gpg", "--batch", "--verify", str(sig)]
    # Bad signature fails closed
    monkeypatch.setattr("dovia.release.subprocess.run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 1, "", "bad sig"))
    with pytest.raises(ReleaseIntegrityError, match="verifikasi tanda tangan gagal"):
        verify_signature(target, sig, tool="gpg")


def test_built_dist_checksums_verify_if_present():
    root = Path(__file__).resolve().parents[1]
    sums = root / "dist" / "SHA256SUMS"
    if not sums.is_file():
        pytest.skip("dist belum dibuild")
    info = verify_checksums(sums, base_dir=root / "dist")
    assert info["ok"] and info["count"] >= 2
