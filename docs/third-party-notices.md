# Third-Party Notices — DOVIA v0.1.0

Tanggal: 2026-12-25. Daftar ini merangkum komponen pihak ketiga utama; lisensi
lengkap setiap paket tersedia di distribusi paketnya masing-masing.

## Aset frontend yang dibundel lokal (`dovia/frontend/`)

| Komponen | Berkas | Lisensi | Catatan |
|---|---|---|---|
| Tailwind Play CDN (dibundel lokal) | `vendor/tailwind.min.js` | MIT | Runtime JIT; untuk produksi disarankan build Tailwind CLI (lihat ADR-002) |
| Lucide Icons | `vendor/lucide.min.js` | ISC | Ikon UI |
| Plus Jakarta Sans | `fonts/PlusJakartaSans-*.woff2` | SIL Open Font License 1.1 | UI font |
| JetBrains Mono | `fonts/JetBrainsMono-*.woff2` | SIL Open Font License 1.1 | Kode/metric |

Tidak ada aset yang dimuat dari CDN eksternal saat runtime.

## Dependency Python runtime (`pyproject.toml`)

| Paket | Lisensi (umum) | Fungsi |
|---|---|---|
| FastAPI / Starlette | MIT / BSD-3-Clause | REST + WebSocket |
| Uvicorn | BSD-3-Clause | ASGI server |
| Pydantic / pydantic-settings | MIT | Validasi & konfigurasi |
| SQLAlchemy | MIT | ORM |
| Alembic | MIT | Migrasi schema |
| LangGraph / langgraph-checkpoint-sqlite | MIT | Orkestrasi + checkpoint SQLite |
| Typer / Click / Rich | MIT / BSD-3-Clause | CLI |
| HTTPX | BSD-3-Clause | HTTP client provider |
| python-dotenv, PyYAML, requests, dsb. | BSD / MIT / Apache-2.0 | Transitive dependency |

Dependency dev (tidak dikirim ke pengguna runtime): pytest (MIT), ruff (MIT),
playwright (Apache-2.0), build (MIT), PyInstaller (GPL-2.0 dengan exception untuk
bundling binary — hanya dipakai saat membangun artefak, bukan dependency runtime).

## Verifikasi

- Daftar versi teruji: `requirements.lock`.
- Audit kerentanan dependency otomatis (`pip-audit`) belum dijalankan pada lingkungan ini; jalankan sebelum rilis publik.
