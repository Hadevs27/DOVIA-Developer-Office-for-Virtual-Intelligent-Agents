# DOVIA — Developer Office for Virtual Intelligent Agents

DOVIA adalah **kantor pengembangan software virtual lokal** di mana tiga AI agent
(PM, Fullstack, QA) bekerja di dalam *workspace* proyek yang disetujui pengguna,
dengan **approval gate** sebelum implementasi, **validasi QA**, **checkpoint
persisten**, **sandbox command OS-level**, serta dashboard dan ringkasan kantor 2D
berbasis event backend. Menu utama terdiri dari enam halaman: **Dashboard**,
**Projects**, **Workflows** (Runs / Task Board / QA / Activity), **AI Agents**,
**Code Workspace** (file, diff, Git checkpoint), dan **AI Providers & Models**.

> Local-first · loopback-only (`127.0.0.1`) · vanilla JS + FastAPI + LangGraph

---

## Quick Start

Prasyarat: Python **3.11+** (diuji di 3.15), `pip`. Opsional: `bubblewrap` (Linux)
untuk sandbox command, Node.js 20.18.1+ bila menjalankan 9Router 0.6.5 resmi (external
maupun managed), dan Chrome/Chromium untuk test browser.

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/dovia doctor      # cek environment
.venv/bin/dovia start       # http://127.0.0.1:3000/
```

Perintah CLI:

| Perintah | Fungsi |
|---|---|
| `dovia start [--port N] [--auto-port]` | Jalankan runtime lokal + dashboard |
| `dovia stop` / `dovia status` / `dovia doctor` | Hentikan / cek status / diagnostik |
| `dovia config` / `dovia version` | Konfigurasi efektif (tanpa secret) / versi |
| `dovia backup [--out DIR]` | Backup SQLite online (konsisten) + SHA-256 |
| `dovia restore FILE [--yes]` | Validasi integritas + restore + safety backup |
| `dovia gateway status\|install\|start\|stop` | Kelola managed 9Router (opsional) |

Jika port 3000 terpakai, DOVIA memberi pesan jelas atau memilih port berikutnya
dengan `--auto-port`. Host selalu loopback.

## Mode Demo (tanpa API key)

Saat pertama dijalankan, DOVIA membuat:

- data dir `~/.dovia/` (atau `DOVIA_DATA_DIR`), database `dovia.db` (dimigrasi via Alembic),
  secret store `secrets.json` (0600), checkpoint `checkpoints.sqlite`;
- provider **Demo Local** (`type=demo`) — deterministik, tanpa jaringan, untuk demo/test;
- tiga agent (`pm`, `fullstack`, `qa`) yang memakai provider Demo Local;
- project contoh **Sample Project** dengan workspace di data dir.

Alur cepat di dashboard:

0. Untuk project baru, buka **Projects**, isi nama, lalu klik **Pilih Folder** untuk menelusuri folder lokal (atau ketik path absolut).
1. Klik **+ New Task**, pilih project, tulis kebutuhan → PM Agent membuat rencana.
2. **Review Plan** muncul → **Approve** / **Revise** / **Reject** (tombol menunggu respons backend).
3. Setelah approve, Fullstack Agent menulis file ke workspace `dovia_generated/` lalu QA memverifikasi.
   Jika QA fail, Fullstack memperbaiki berdasarkan bug report lalu QA diuji ulang (bounded loop).
4. Pantau di **Workflows** (tab **Runs**, **Task Board**, **QA**, **Activity**) dan **Code Workspace** (file, diff, Git checkpoint).

## Provider Nyata, 9Router, dan Fallback

Tambahkan provider di **AI Providers & Models** atau lewat API:

```bash
curl -X POST http://127.0.0.1:3000/api/providers \
  -H 'Content-Type: application/json' \
  -d '{"type":"direct","name":"OpenAI","endpoint":"https://api.openai.com/v1","api_key":"sk-..."}'
```

Tipe provider yang didukung:

- `direct` / `openai_compatible` — OpenAI-compatible `/chat/completions` (OpenAI atau relay/endpoint custom);
- `anthropic` — Anthropic Claude native `/v1/messages` (`x-api-key`, `anthropic-version`);
- `gemini` — Google Gemini native `generateContent` (`x-goog-api-key`);
- `ollama` — Ollama local `/api/chat` + `/api/tags`;
- `9router` — 9Router external OpenAI-compatible `/v1` (base default `http://127.0.0.1:20128/v1`);
- `demo` — deterministik tanpa jaringan.

Di **AI Providers & Models** tersedia preset OpenAI, Anthropic Claude, Google Gemini,
9Router, Ollama, dan Custom OpenAI-compatible. Alur umum:

1. Pilih preset, isi API key (dan base URL untuk Custom), lalu **Save & Ambil Model**.
2. DOVIA memanggil endpoint model discovery (`/models`, `/v1/models`, atau `/v1beta/models`)
   dan menyimpan cache daftar model di DB (bukan credential).
3. Pilih **default model** provider. Agent dengan field `model` kosong otomatis mewarisi
   default provider; override per agent tetap opsional. Model default 9Router sebaiknya
   berupa combo/alias di 9Router (mis. `auto`/`dovia-default`) agar 9Router yang memilih
   model aktual berdasarkan kuota/token.
4. Token usage dari respons dicatat di `UsageRecord` dan `/api/usage`.

Endpoint: `GET /api/providers`, `POST /api/providers`, `PATCH /api/providers/{id}`,
`GET /api/providers/{id}/models`, `POST /api/providers/{id}/discover`,
`POST /api/providers/{id}/test` (opsional `{model}`), `DELETE /api/providers/{id}`.

**9Router external (jalur utama)** — cukup jalankan 9Router sendiri, salin API key
dari dashboard 9Router, lalu pilih preset **9Router** di DOVIA dan tempel key tersebut.
DOVIA hanya memakai API terdokumentasi (`/v1/models`, `/v1/chat/completions`), tidak
menginstal, tidak menjalankan ulang, dan tidak menghentikan instance external serta
tidak membaca DB/credential internal 9Router. Jika 9Router berjalan tanpa API key
(`REQUIRE_API_KEY=false`), field key boleh kosong; test chat tetap memverifikasi
autentikasi melalui request nyata. Discovery model 9Router 0.5.104 yang berjalan di
`127.0.0.1:20128` sudah diverifikasi (831 model, termasuk `ollama/*` dan model cloud;
daftar model bukan bukti semua model tersedia lokal).

**Fallback policy** (`DOVIA_DIRECT_FALLBACK_ENABLED=true`): jika 9Router connection
error / 429 / 5xx / timeout, DOVIA retry terbatas lalu memakai provider `direct`
yang credential-nya ada **dan** `direct_model` dikonfigurasi eksplisit. API key
invalid dan model tidak ditemukan tidak di-retry dan tidak di-fallback diam-diam.

**Policy `local_only`**: hanya `ollama`/`demo`, atau provider `9router` yang
endpoint-nya loopback **dan** model efektifnya tercantum di `local_models` (allowlist
eksplisit di provider, dipisah koma di UI). Provider cloud (`direct`, `anthropic`,
`gemini`) selalu ditolak.

**Managed 9Router (opsional/advanced)** — DOVIA dapat memasang versi terpatok ke
`<data_dir>/router9/versions/<versi>` dengan checksum wajib, ekstraksi aman, dan
config pengguna di `<data_dir>/router9/config` yang tidak diganggu. Isi konfigurasi:

```bash
export DOVIA_MANAGED_9ROUTER=true
export DOVIA_ROUTER9_VERSION=1.2.3                 # versi yang dipin
export DOVIA_ROUTER9_ARTIFACT_URL=https://.../router9.tar.gz
export DOVIA_ROUTER9_ARTIFACT_SHA256=<64-hex>
export DOVIA_ROUTER9_ENTRYPOINT='node server.js --port {port}'
export DOVIA_ROUTER9_PORT=20128
export DOVIA_ROUTER9_AUTOSTART=true                # opsional
.venv/bin/dovia gateway install && .venv/bin/dovia gateway start
```

Process manager menyimpan PID + process start time (anti PID reuse), hanya
menghentikan proses yang dijalankannya, mendeteksi instance eksternal lewat health
check `/models` dan **tidak menyentuhnya**, serta memverifikasi autentikasi dengan
credential provider 9Router milik pengguna. API/CLI: `/api/gateway/*`.
Artefak 9Router asli tidak dibundel; URL/versi/checksum harus disediakan operator.

## Database, Backup, dan Recovery

- **Migrasi**: Alembic (`dovia/migrations/`), dijalankan otomatis saat startup dan
  tersedia via CLI `alembic upgrade head` (DB lama tanpa `alembic_version` di-stamp).
  Backup `.pre-migrate.bak` dibuat sebelum upgrade.
- **Backup/restore**: `dovia backup` memakai SQLite online backup API + integritas +
  SHA-256; `dovia restore <file>` menolak file korup, membuat safety backup DB lama,
  dan menghapus WAL/SHM basi. Hentikan DOVIA sebelum restore (CLI menolak jika jalan).
- **Checkpoint**: LangGraph `SqliteSaver` menyimpan checkpoint per node di
  `checkpoints.sqlite`; inspeksi via `GET /api/workflows/{id}/checkpoints?kind=plan|exec`.
- **Crash/restart recovery**: saat startup, workflow yang tertinggal di state
  eksekusi transien diubah ke `paused` dengan pesan jelas (bisa di-`resume`), yang
  tertinggal saat perencanaan menjadi `failed`; `awaiting_approval` dan state terminal
  tidak disentuh.

## Sandbox Command

Command QA/hanya allowlist exact-match project, `shell=False`, env minimal, timeout,
dan dibungkus sandbox OS-level:

| OS | Mekanisme | Catatan |
|---|---|---|
| Linux | `bwrap` (bubblewrap) | Root read-only, hanya workspace + sandbox HOME writable, `/tmp` tmpfs privat, network/pid/ipc/uts namespace dipisah |
| macOS | `sandbox-exec` profile | Read-only sistem, write hanya workspace + HOME sandbox (belum diuji di mesin macOS) |
| Windows | belum ada wrapper | Mode `restricted` (allowlist + env minimal + timeout) |

`DOVIA_SANDBOX_MODE=auto|required|off` (default `auto`). Pada `auto` tanpa sandbox,
command tetap dibatasi allowlist dan hasilnya melaporkan `sandbox: "restricted"`.
Pada `required`, command ditolak jika sandbox OS tidak tersedia.

## Instalasi & Packaging

Build artefak rilis (wheel + sdist + SHA256SUMS + manifest, opsional tanda tangan):

```bash
.venv/bin/pip install build
.venv/bin/python scripts/release.py build            # tambah --sign bila kunci tersedia
.venv/bin/python scripts/release.py verify
```

Installer user-level (tanpa root) untuk Linux/macOS dan Windows:

```bash
bash packaging/install.sh --wheel dist/dovia-0.1.0-py3-none-any.whl
bash packaging/install.sh --uninstall              # data ~/.dovia dipertahankan
powershell -ExecutionPolicy Bypass -File packaging\install.ps1
```

Installer menaruh launcher `dovia` di `~/.local/bin` (Linux/macOS) atau
`%LOCALAPPDATA%\DOVIA\bin` (Windows) dan otomatis menambahkan direktori itu ke
PATH pengguna bila belum ada (blok bertanda di `~/.bashrc`/`~/.profile`/`~/.zshrc`
untuk Linux/macOS; User PATH untuk Windows). Setelah install, buka terminal baru
(atau `source ~/.bashrc` pada terminal Linux/macOS yang sama), lalu langsung jalankan:

```bash
dovia doctor && dovia start
```

`--uninstall` menghapus launcher dan blok PATH tersebut. Installer tidak pernah
menghapus data pengguna kecuali `--purge-data`/`-PurgeData` dengan konfirmasi.
Binary mandiri Linux dibangun via PyInstaller
(`packaging/dovia.spec`, output `dist/native/dovia`); skrip `.pkg` macOS ada di
`packaging/build_macos_pkg.sh`, installer Windows Inno Setup di `packaging/dovia.iss`
(keduanya belum diuji di OS tersebut). Detail: `docs/release-checklist.md`,
`docs/compatibility.md`, `docs/third-party-notices.md`.

## Arsitektur Singkat

```
dovia/
├── config.py        # Settings pydantic-settings, loopback-only guard
├── db.py, models.py # SQLAlchemy 2 + SQLite (WAL, foreign_keys)
├── migration.py     # Runner Alembic (fresh/upgrade/stamp legacy)
├── backup.py        # Backup online, integritas, restore aman
├── sandbox.py       # bwrap / sandbox-exec / restricted
├── router9.py       # Installer + process manager managed 9Router
├── perf.py, release.py
├── schemas.py       # Kontrak Pydantic
├── services.py      # Validasi workspace + project service
├── events.py        # Event bus + persist-before-broadcast
├── providers/       # base, adapters (direct/Ollama/9Router), demo, secrets, manager
├── workspace.py     # WorkspaceGuard, file tools, CommandRunner, GitTools
├── agents.py        # PM, Fullstack, QA agent + fix context + validasi output
├── orchestrator.py  # StateGraph + SqliteSaver checkpoint + recovery + approval
├── api.py           # FastAPI app factory: REST, WebSocket, origin guard, static
├── cli.py           # Typer CLI (+ gateway, backup, restore)
└── frontend/        # index.html, css, js, bundel lokal (Tailwind, Lucide, font)
```

Lihat `mdn/` untuk PRD, UI design, dan checklist `TASK.md`.

## Keamanan (ringkas)

- Server hanya bind ke loopback; request mutasi lintas-origin ditolak (403).
- Semua path workspace di-resolve dan dibatasi di dalam root proyek; traversal & symlink escape ditolak.
- File sensitif (`.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*`, `secrets.*`) diblokir untuk baca/tulis dan disembunyikan dari listing.
- Command hanya boleh persis seperti di `allowed_commands` project; tanpa shell; dibungkus `bwrap`/`sandbox-exec` bila tersedia.
- Event dipersist sebelum dibroadcast lewat WebSocket; secret tidak pernah masuk DB/log/API.
- Detail: `docs/threat-model.md`, `docs/adr.md`, `docs/api-contract.md`, `docs/test-matrix.md`.

## Testing

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check dovia tests scripts packaging/pyinstaller_entry.py
.venv/bin/python scripts/perf_smoke.py
```

**103 test terkumpul** (96 lulus + 7 skip lingkungan/opt-in pada Windows: shell POSIX, instance 9Router nyata, artefak wheel rilis, dan bubblewrap), mencakup: workspace guard, API, project folder browser, approval lifecycle, E2E
PM→Fullstack→QA pass, **QA fail → fix → pass**, bounded fix → blocked, WebSocket,
provider live via server HTTP lokal (OpenAI-compatible, Anthropic native, Gemini native,
Ollama, 9Router, discovery/default inherit/local_only, auth error, 429, outage,
fallback + model mapping, no silent fallback), **9Router installer +
process manager** (checksum, traversal/symlink, idempotent, config preservation,
health/auth, external instance untouched), **sandbox bwrap** (filesystem + network),
**Alembic** (fresh/legacy/idempotent), **checkpoint persisten**, **restart recovery**,
**backup/restore**, **performance smoke** (25 workflow/200 task/600 event), **release
integrity**, **CLI**, aset frontend, dan **browser E2E Playwright** (desktop + mobile,
enam menu utama, tab Workflows, approval flow, Code Workspace + Git checkpoint, drawer
agent, Escape, deep-link baru & alias menu lama). Browser test otomatis di-skip bila
Chromium tidak tersedia.

Matriks lengkap & gap tersisa: `docs/test-matrix.md`. Status per task: `mdn/TASK.md`.

## Konfigurasi

Semua lewat environment `DOVIA_*` (lihat `dovia config`):

| Env | Default | Keterangan |
|---|---|---|
| `DOVIA_HOST` | `127.0.0.1` | Hanya loopback |
| `DOVIA_PORT` | `3000` | Port default |
| `DOVIA_DATA_DIR` | `~/.dovia` | Data, DB, checkpoint, log, artifacts, secret store, router9 |
| `DOVIA_QA_MAX_FIX_CYCLES` | `3` | Batas siklus fix QA |
| `DOVIA_PROVIDER_TIMEOUT_SECONDS` | `60` | Timeout provider |
| `DOVIA_PROVIDER_RETRY_ATTEMPTS` | `2` | Retry terbatas untuk error retryable |
| `DOVIA_PROVIDER_RETRY_BACKOFF_SECONDS` | `0.1` | Backoff linear dasar |
| `DOVIA_DIRECT_FALLBACK_ENABLED` | `false` | Fallback 9Router → Direct (opt-in) |
| `DOVIA_SANDBOX_MODE` | `auto` | `auto` / `required` / `off` |
| `DOVIA_MANAGED_9ROUTER` | `false` | Aktifkan lifecycle managed 9Router |
| `DOVIA_ROUTER9_PORT` / `DOVIA_ROUTER9_URL` | `20128` / `http://127.0.0.1:20128/v1` | Alamat gateway loopback |
| `DOVIA_ROUTER9_VERSION` / `_ARTIFACT_URL` / `_ARTIFACT_SHA256` / `_ENTRYPOINT` | kosong | Pin artefak 9Router (wajib untuk install) |
| `DOVIA_ROUTER9_AUTOSTART` | `false` | Jalankan gateway saat DOVIA start |
| `DOVIA_ROUTER9_STARTUP_TIMEOUT` | `15` | Detik menunggu gateway sehat |

## Troubleshooting

- **Port terpakai** → `dovia start --auto-port` atau `--port 3001`; gateway 9Router memakai `DOVIA_ROUTER9_PORT`.
- **`dovia doctor` WARN database belum ada** → jalankan `dovia start` sekali; DB dibuat/dimigrasi saat startup.
- **Provider `auth_error`** → periksa API key; tidak ada retry/fallback untuk kredensial salah. Hapus provider (`DELETE /api/providers/{id}`) bila tidak dipakai agent lalu simpan ulang. Untuk 9Router external, ambil key dari dashboard 9Router lalu simpan lewat kartu provider.
- **Daftar model 9Router besar (mis. 831 model)** → daftar `/v1/models` adalah registry, bukan jaminan model lokal tersedia. Pilih combo/alias yang sudah dikonfigurasi di 9Router; untuk `local_only` isi allowlist model lokal.
- **`Model belum diatur`** → pilih default model provider di kartu provider atau isi model override di AI Agents.
- **`connection_error` / `timeout` pada Ollama** → pastikan `ollama serve` jalan; error dilaporkan `local_provider_unavailable` bila offline.
- **Fallback tidak terjadi** → pastikan `DOVIA_DIRECT_FALLBACK_ENABLED=true`, provider `direct` enabled + credential tersimpan, dan agent punya `parameters.direct_model`.
- **Bookmark/menu lama masih terlihat** → nama menu lama (Task Board, Orchestration, Activity Monitor, QA & Testing, Git & Version Control) diarahkan otomatis ke halaman gabungan; refresh browser bila UI lama masih tersimpan di cache.
- **Command QA ditolak sandbox** → cek `dovia gateway`/`bwrap --version`; di Linux pasang `bubblewrap`, atau set `DOVIA_SANDBOX_MODE=off` hanya jika Anda memahami risikonya.
- **`dovia gateway start` gagal** → cek prasyarat (`node --version` ≥ 18), checksum artefak, port terpakai, dan log `<data_dir>/router9/run/router9.log`.
- **Test QA fail berulang** → workflow `blocked` setelah `qa_max_fix_cycles`; periksa bug report di **Workflows → QA** atau command allowlist project.
- **Restore ditolak** → hentikan DOVIA (`dovia stop`) dan pastikan file backup lolos `PRAGMA integrity_check`.

## Status Implementasi

MVP lokal berjalan end-to-end; lihat status jujur per task di `mdn/TASK.md`.
Belum selesai: uji chat/end-to-end terhadap instance 9Router nyata dengan API key dan
model/combo yang tersedia (discovery `/v1/models` 9Router 0.5.104 sudah terverifikasi),
uji provider eksternal ber-API key nyata (OpenAI/Claude/Gemini),
verifikasi managed 9Router terhadap tarball npm resmi, installer Windows/macOS teruji
di clean VM, signing key publisher, closed beta dengan pengguna, persetujuan rilis
akhir, serta sebagian task non-blocker (budget token, profiling FPS, QA test plan LLM,
pentest independen).
