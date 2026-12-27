# Release Checklist & Versioning — DOVIA v0.1.0

Tanggal: 2026-12-26 · Status: checklist disiapkan, **belum final sign-off**

## 1. Versioning

- Versi tunggal sumber: `dovia/__init__.py` (`__version__`) dan `pyproject.toml`; harus sama.
- Skema: SemVer `MAJOR.MINOR.PATCH`; pre-release `0.x.0-beta.N` untuk closed beta.
- Database schema version mengikuti Alembic head (`b26fcf19a899` untuk 0.1.0).
- Setiap rilis diberi git tag `v<versi>`; artefak dibangun dari tag tersebut.

## 2. Build artefak

```bash
.venv/bin/pip install build
.venv/bin/python scripts/release.py build
.venv/bin/python scripts/release.py verify
# opsional bila kunci publisher tersedia (minisign/gpg):
.venv/bin/python scripts/release.py sign
.venv/bin/python scripts/release.py verify --signature dist/SHA256SUMS.asc
```

Checklist build:

- [ ] `ruff check dovia tests scripts packaging/pyinstaller_entry.py` bersih
- [ ] `pytest -q` lulus (103 test; skip lingkungan/opt-in; browser test berjalan bila Chromium tersedia)
- [ ] `dovia doctor` + smoke `start → workflow → approve → completed → stop` di data dir bersih
- [ ] `dist/` berisi wheel + sdist (atau binary per OS) + `SHA256SUMS` + `release-manifest.json`
- [ ] `scripts/release.py verify` lulus; checksum cocok dengan tag sumber
- [ ] `SHA256SUMS` ditandatangani kunci publisher (minisign/GPG). **Belum dilakukan**: kunci publisher belum tersedia di lingkungan ini.
- [ ] Wheel diverifikasi memuat `dovia/frontend/**` (termasuk vendor + font) dan `dovia/migrations/**`
- [ ] Binary mandiri Linux (`packaging/dovia.spec`) di-smoke: `version`, `start`, `/api/health`, index, migrasi; SHA-256 dicatat
- [ ] Installer user-level diuji: install → PATH otomatis + shell baru `dovia version` → uninstall (data tetap, blok PATH hilang) → purge data (dengan konfirmasi)
- [ ] Installer Windows/macOS diuji di clean VM (belum)

## 3. Changelog v0.1.0 (ringkas)

- MVP local-first: dashboard dengan ringkasan kantor 2D, 6 menu utama (Workflows dengan tab Runs/Task Board/QA/Activity, Code Workspace dengan Git checkpoint), WebSocket realtime.
- Orkestrasi LangGraph (planning + eksekusi), approval gate, QA loop dengan fail→fix→pass dan batas `blocked`.
- Provider manager: direct, Ollama, 9Router, demo; retry terbatas, fallback opt-in eksplisit, `local_only`.
- Managed 9Router: installer checksum + ekstraksi aman + idempotent, process manager PID-safe, health/auth check, tidak menyentuh instance eksternal.
- Keamanan: workspace guard realpath, blokir secret file, allowlist command exact-match, sandbox bwrap/sandbox-exec/restricted.
- Persistensi: Alembic migrations, checkpoint LangGraph SQLite per node, recovery restart, backup/restore.
- CLI: `start/stop/status/doctor/config/version/backup/restore/gateway`.
- Packaging: wheel/sdist + checksum + manifest, installer user-level Linux/macOS/Windows, PyInstaller spec.

## 4. Kompatibilitas & third-party

- Lihat `docs/compatibility.md` (OS, Python, Node, browser, bwrap).
- Lihat `docs/third-party-notices.md` (Tailwind, Lucide, font, dependency Python).
- API/event/schema berubah → perbarui `docs/api-contract.md`.

## 5. Known issues / risiko yang diterima (kandidat)

- Discovery `/v1/models` terhadap 9Router external 0.5.104 nyata sudah diverifikasi (831 model), tetapi chat/end-to-end 9Router nyata dengan API key + model/combo pengguna belum dijalankan; provider OpenAI-compatible/Anthropic/Gemini/Ollama/9Router diuji terhadap server HTTP loopback yang meniru kontrak resmi, belum dengan API key publik nyata. Managed installer 9Router generik belum disejajarkan dengan tarball npm resmi.
- Installer Windows/macOS (termasuk update PATH otomatis) dan `sandbox-exec` belum diuji di OS asli; installer Linux + blok PATH sudah di-smoke.
- Signing artefak dan notarization belum dilakukan (kunci publisher belum tersedia).
- Windows belum memiliki sandbox OS (mode `restricted`).
- Budget token per workflow dan retry non-provider belum lengkap; yang ada: timeout provider, retry provider bounded, batas fix cycle QA.
- Profiling FPS GPU kelas bawah, QA test plan generator berbasis LLM, dan pentest independen belum dilakukan.
- Closed beta dengan pengguna nyata belum dijalankan.

## 6. Rollback plan

1. Hentikan DOVIA (`dovia stop`).
2. Jika upgrade schema: restore backup otomatis `dovia.db.pre-migrate.bak` atau backup dari `~/.dovia/backups/` via `dovia restore <file> --yes` (DB dimigrasi ulang saat start bila perlu).
3. Turunkan paket ke wheel versi sebelumnya (`pip install dovia==<versi-lama>` di venv installer), atau `packaging/install.sh --uninstall` lalu install ulang.
4. Data pengguna (`~/.dovia`) tidak dihapus oleh uninstall/rollback kecuali `--purge-data`.
5. Verifikasi pasca-rollback: `dovia doctor`, `GET /api/health`, daftar workflow/project masih terbaca.

## 7. Gate rilis (belum terpenuhi)

- [ ] DOV-132 closed beta dijalankan + feedback terdokumentasi
- [ ] DOV-133 semua blocker/high ditutup atau diterima Product Owner
- [ ] DOV-134 checklist ini ditinjau Product Owner + Engineering Lead
- [ ] DOV-135 Go/No-Go disetujui Product Owner

**Keputusan saat ini: NO-GO untuk rilis publik** sampai gate beta, installer lintas OS, dan signing selesai.
