# Engineering Policy — Repository, Branching, Quality Gate

Tanggal: 2026-12-25

## Repository

- Satu repository (`dovia`) berisi package Python `dovia/` (termasuk `dovia/frontend/`), test `tests/`, dokumen `docs/`, dan rencana produk `mdn/`.
- Artefak runtime (`.dovia/`, `*.db`, `.venv/`, `dist/`) tidak di-commit (lihat `.gitignore`).
- Secret tidak pernah di-commit; hanya `.env.example`/dokumentasi variabel.

## Branching policy

| Branch | Fungsi |
|---|---|
| `main` | Selalu hijau: lint + seluruh test lulus; siap rilis |
| `feat/<task-id>-<slug>` | Fitur/task baru (mis. `feat/dov-052-router`) |
| `fix/<task-id>-<slug>` | Perbaikan bug |
| `chore/<slug>` | Tooling/dependency/docs |

Aturan:
1. Perubahan masuk `main` lewat pull request dengan checklist test + bukti (log/screenshot).
2. Satu PR fokus pada satu task ID atau sekumpulan task yang saling bergantung.
3. Wajib lulus `ruff check dovia tests scripts packaging/pyinstaller_entry.py` dan `pytest -q` sebelum merge.
4. Perubahan kontrak API/event/schema memperbarui `docs/api-contract.md` dan test pada PR yang sama; perubahan schema wajib disertai migrasi Alembic baru (jangan edit migrasi yang sudah dirilis).
5. Perubahan baseline arsitektur wajib menambah ADR di `docs/adr.md`.

## Quality gate lokal & CI

```bash
.venv/bin/ruff check dovia tests scripts packaging/pyinstaller_entry.py
.venv/bin/python -m pytest -q
.venv/bin/dovia doctor
.venv/bin/python scripts/perf_smoke.py
```

Test browser (Playwright) memerlukan Chromium; pasang dengan `playwright install chromium`
atau sediakan Chrome/Chromium sistem. Test di-skip otomatis bila browser tidak tersedia.
Test sandbox bwrap di-skip bila `bwrap` tidak terpasang (Linux: `apt install bubblewrap`).

Build rilis lokal:

```bash
.venv/bin/python scripts/release.py build     # wheel + sdist + SHA256SUMS + manifest
.venv/bin/python scripts/release.py verify
.venv/bin/pyinstaller packaging/dovia.spec --noconfirm --distpath dist/native --workpath build/pyinstaller
```

CI: `.github/workflows/ci.yml` menjalankan lint, test Python 3.11–3.13 (dengan bubblewrap),
test browser Playwright, migrasi Alembic, dan build + verifikasi checksum.
Catatan: workflow CI belum dieksekusi di remote pada lingkungan lokal ini (lihat status DOV-015).

## Dependency & lockfile

- Dependency dideklarasikan di `pyproject.toml`.
- Snapshot teruji disimpan di `requirements.lock` (hasil `pip freeze` dari `.venv` yang lulus test).
- Perubahan dependency harus disertai pembaruan lockfile dan bukti test.
