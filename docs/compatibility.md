# Compatibility Matrix — DOVIA v0.1.0

Tanggal: 2026-12-26 · Status: target resmi vs status verifikasi

## Target OS & arsitektur

| OS | Versi target | Arsitektur | Status verifikasi |
|---|---|---|---|
| Linux | Ubuntu 22.04/24.04 LTS (kernel dengan unprivileged user namespace untuk bwrap) | x86_64 | **Diuji** pada lingkungan Linux x86_64 (Python 3.15, bwrap tersedia) |
| macOS | 13+ (Ventura ke atas) | Apple Silicon (arm64), Intel x64 | Belum diuji di mesin macOS; skrip `.pkg` disediakan |
| Windows | 10/11 | x64 | Belum diuji di mesin Windows; `install.ps1` + `dovia.iss` disediakan |

Asumsi runtime yang tidak boleh tersembunyi:

- **Python 3.11–3.15** untuk menjalankan dari source/wheel (`pyproject.toml` `>=3.11`; CI matrix 3.11–3.13, lokal 3.15).
- **PATH pengguna**: `packaging/install.sh` menambahkan `~/.local/bin` (atau `--bin-dir`) ke `~/.bashrc`/`~/.profile`/`~/.zshrc` (fish: `~/.config/fish/config.fish`) memakai blok bertanda idempotent bila belum ada di PATH. `install.ps1` menambahkan `%LOCALAPPDATA%\DOVIA\bin` ke User PATH; `dovia.iss` menambahkan `{app}` ke User PATH. Terminal yang sudah terbuka perlu dibuka ulang atau `source` rc terkait karena proses induk tidak bisa diubah installer.
- **Node.js >= 20.18.1** diperlukan untuk menjalankan 9Router 0.6.5 resmi (managed gateway dengan entrypoint `node`/`npm`/`npx`); bukan prasyarat untuk direct provider/Ollama/demo. Instance 9Router external yang sudah berjalan di mesin pengguna dipakai lewat HTTP API tanpa instalasi tambahan oleh DOVIA. `Router9Manager` memeriksa prasyarat sebelum install/start.
- **Bubblewrap (`bwrap`)** opsional di Linux untuk isolasi sandbox command. Tanpa itu, mode `auto` memakai `restricted` (allowlist exact argv + env minimal + timeout) dan melaporkannya.
- **`sandbox-exec`** tersedia bawaan macOS untuk mode sandbox; belum diuji di macOS.
- **Windows**: belum ada wrapper sandbox OS; mode `restricted` dipakai. `DOVIA_SANDBOX_MODE=required` akan menolak command (fail-closed).
- **Browser target**: 2 versi terbaru Chrome/Edge/Firefox/Safari; UI tidak membutuhkan WebGL (ringkasan kantor berupa ilustrasi 2D statis).
- **SQLite** >= 3.35 (bundled Python cukup; backup API + WAL). Tidak Butuh server DB eksternal.
- **Playwright + Chromium** hanya untuk test browser (dev); bukan dependency runtime.

## Port & alamat default

| Komponen | Default | Dapat diubah |
|---|---|---|
| DOVIA UI/API | `127.0.0.1:3000` | `DOVIA_PORT` / `dovia start --port` |
| Managed 9Router | `127.0.0.1:20128` (`/v1`) | `DOVIA_ROUTER9_PORT`, `DOVIA_ROUTER9_URL` |
| Ollama | `http://127.0.0.1:11434` (endpoint provider) | endpoint provider di UI/API |

## Batasan yang diketahui

- Single-user, loopback-only; tidak ada SSO/RBAC/multi-user/PostgreSQL.
- Installer Windows/macOS dan binary macOS/Windows belum diuji di clean VM (lihat DOV-125/126 di `mdn/TASK.md`); update PATH otomatis di `install.ps1`/`dovia.iss` juga belum dijalankan di Windows nyata.
- Managed 9Router memakai format arsip generik (`VERSION` + entrypoint) dan belum disejajarkan dengan layout tarball npm resmi 9Router; jalur utama saat ini adalah **9Router external** (pengguna menjalankan 9Router dan menempelkan API key di DOVIA). Artefak 9Router asli tidak dibundel; operator wajib menyediakan URL, versi, SHA-256, dan entrypoint untuk managed mode.
- Discovery `/v1/models` terhadap 9Router external 0.5.104 (`127.0.0.1:20128`) sudah teruji (831 model); uji chat/end-to-end dengan model/combo nyata memerlukan API key dan model yang tersedia di instance pengguna.
- `/v1/models` 9Router dapat mengembalikan 200 tanpa auth saat `REQUIRE_API_KEY=false`; jadi validasi autentikasi dilakukan lewat chat request nyata (`POST /api/providers/{id}/test` dengan default model atau `{model}`), bukan hanya discovery.
- Adapter Anthropic dan Gemini native diuji lewat server JSON tiruan yang meniru kontrak resmi; belum diuji dengan API key publik nyata di lingkungan ini.
