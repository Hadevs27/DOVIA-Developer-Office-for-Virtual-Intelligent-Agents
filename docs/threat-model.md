# Threat Model & Klasifikasi Data — DOVIA v1.0

Tanggal: 2026-12-25 · Status: MVP lokal (single-user, loopback-only)

## 1. Aset dan klasifikasi data

| Aset | Lokasi | Klasifikasi | Catatan |
|---|---|---|---|
| Source code proyek pengguna | workspace path yang didaftarkan | **Confidential** | Hanya diakses dalam root yang disetujui |
| Secret provider (API key) | `~/.dovia/secrets.json` (0600) atau OS keyring | **Secret** | Tidak pernah di DB, config, log, atau respons API |
| Database DOVIA (workflow, task, QA, usage) | `~/.dovia/dovia.db` | Internal | Berisi prompt & output agent, bisa memuat potongan kode |
| Event & log aktivitas | DB `events` + stdout | Internal | Event dipersist sebelum broadcast |
| Prompt & instruksi proyek | DB | Internal/Confidential | Dikirim ke provider LLM yang dipilih pengguna |
| Bundel frontend & font | `dovia/frontend/` | Public | Offline, tanpa CDN eksternal |

## 2. Aktor & trust boundary

- **Pengguna lokal** (trusted) — mengontrol browser dan CLI di mesin yang sama.
- **Agent & LLM output** (untrusted) — bisa menghasilkan path berbahaya, perintah berbahaya, atau JSON tidak valid.
- **Web origin lain** (untrusted) — bisa mencoba CSRF/DNS rebinding ke server loopback.
- **Provider eksternal** (semi-trusted) — menerima prompt yang dikirim hanya bila pengguna memilih provider non-lokal.

Batas kepercayaan utama: proses FastAPI lokal ↔ workspace filesystem ↔ provider jaringan.

## 3. Ancaman dan mitigasi

| ID | Ancaman | Dampak | Mitigasi | Status |
|---|---|---|---|---|
| T1 | Path traversal (`../`) dari output agent | Baca/tulis di luar proyek | `WorkspaceGuard.resolve` via realpath + `relative_to(root)`; path absolut ditolak | Diimplementasikan + diuji |
| T2 | Symlink escape | Akses file di luar root | `resolve()` mengikuti symlink lalu containment dicek | Diuji (`test_symlink_escape_rejected`) |
| T3 | Pencurian/penulisan `.env`, `*.key`, `*.pem`, `credentials*` | Kebocoran secret | `is_secret_name` menolak baca/tulis dan menyembunyikan dari listing | Diuji |
| T4 | Command injection melalui argumen | Eksekusi kode berbahaya | `shell=False`, allowlist **exact-match argv**, env minimal, timeout, batas output, dibungkus sandbox OS (`bwrap`/`sandbox-exec`) | Diuji (`test_command_*`, `test_bwrap_isolates_filesystem_and_network`) |
| T5 | Write tanpa backup | Kehilangan perubahan pengguna | Backup `.dovia/backups` sebelum overwrite/delete; diff tersedia | Diuji |
| T6 | Origin asing memicu mutasi/WS (CSRF/rebinding) | Perubahan state / baca event | Middleware menolak POST/PUT/PATCH/DELETE dengan `Origin` non-loopback; WS menolak origin asing; bind `127.0.0.1` | Diuji (`test_cross_origin_post_rejected`) |
| T7 | Secret bocor di DB/log/API | Kompromi API key | `SecretStore` terpisah; API hanya mengembalikan `has_credential`; `dovia config` tanpa secret | Diverifikasi test |
| T8 | Prompt injection membuat agent menulis di luar scope | Perubahan tidak sah | Agent hanya memanggil tool workspace yang diguard; output JSON divalidasi Pydantic; approval gate untuk rencana | Sebagian — tidak ada LLM nyata dalam test E2E |
| T9 | Output model bukan JSON valid | Crash / data korup | Parser toleran + `model_validate`; eksekusi ditandai `failed` dengan pesan aman | Diimplementasikan |
| T10 | Provider tidak tersedia / timeout | Workflow macet | Timeout httpx; error terstruktur (`timeout`, `auth_error`, `rate_limit`, `connection_error`, …); retry terbatas untuk error retryable; fallback opt-in dengan `direct_model` eksplisit; kredensial invalid tanpa retry/fallback; workflow `failed`/`blocked` | Diuji live via server HTTP lokal (`tests/test_providers_live.py`) |
| T11 | QA meloloskan implementasi rusak | Kode buruk lolos | Evidence deterministik (file ada, command lulus) meng-override verdict Pass; bounded fix loop; `blocked` setelah batas | Diuji |
| T12 | Event hilang saat WS putus | UI tidak sinkron | Persist-before-broadcast; reconnect backoff; resync REST; dedupe `event_id` | Diimplementasikan |
| T13 | Port/host terekspos ke jaringan | Akses tidak sah | Host divalidasi loopback; konflik port → error jelas atau auto-pilih | Diuji via config validasi |
| T14 | Queue WebSocket penuh memperlambat server | DoS lokal | `Queue(maxsize=500)` + `put_nowait` dengan drop | Diimplementasikan |
| T15 | Proses anak mengakses jaringan/file di luar proyek | Eskalasi | Linux: `bwrap` (root ro, hanya workspace + sandbox HOME writable, `/tmp` tmpfs privat, network/pid/ipc/uts dipisah). macOS: `sandbox-exec` profile (belum diuji di macOS). Windows: mode `restricted` (allowlist + env minimal + timeout); `DOVIA_SANDBOX_MODE=required` fail-closed bila tidak ada sandbox | Linux diuji; macOS/Windows terbatas (lihat residual risk) |
| T16 | Artefak 9Router berbahaya / path traversal / checksum salah | Eksekusi kode saat startup gateway | Versi dipatok + SHA-256 wajib; ekstraksi tar menolak symlink/hardlink/device/path traversal dan batas ukuran; swap atomik; entrypoint dari manifest terverifikasi; config user di direktori terpisah | Diuji (`tests/test_router9.py`) |
| T17 | DOVIA menghentikan 9Router milik pengguna / PID reuse | Gangguan proses eksternal | PID file + start-time `/proc` guard; hanya PID yang dimulai DOVIA yang dihentikan; instance eksternal dideteksi via health check dan dibiarkan | Diuji (`test_external_instance_is_not_stopped`) |
| T18 | Restore backup korup / kehilangan data saat migrasi | Korupsi data lokal | Validasi `PRAGMA integrity_check` + tabel wajib; safety backup sebelum restore; `.pre-migrate.bak` sebelum upgrade; WAL/SHM dibersihkan | Diuji (`tests/test_reliability.py`) |
| T19 | Gateway/auth credential bocor lewat API/CLI | Kompromi API key | API hanya mengembalikan `credential_configured` boolean; key diambil dari secret store saat runtime; tidak pernah di-log | Diimplementasikan; tidak ada test kebocoran khusus gateway selain pola secret store |

## 4. Data keluar (egress)

- Hanya saat agent memakai provider non-demo: system prompt, prompt pengguna, ringkasan konteks, daftar path existing (bukan isi file sensitif), hasil command, dan output provider.
- Project policy `local_only` memblokir provider non-lokal (`Ollama`/`demo` saja).
- Tidak ada telemetry otomatis, CDN eksternal, atau update check.

## 5. Residual risk & rekomendasi

1. Jalankan hanya di mesin single-user tepercaya; jangan bind ke LAN.
2. Windows belum memiliki wrapper sandbox OS; `sandbox-exec` macOS belum diuji di mesin asli. CPU/memory limit berbasis cgroup belum diterapkan. Jangan aktifkan `DOVIA_SANDBOX_MODE=off` di lingkungan tidak tepercaya.
3. Tambahkan rotasi secret di UI (saat ini API `DELETE /api/providers/{id}` menghapus secret) dan enkripsi at-rest untuk DB bila menyimpan kode sensitif.
4. Audit log belum immutable; event DB dapat dihapus pemilik lokal. Backup berisi salinan penuh DB (termasuk prompt/kode) — lindungi direktori backup seperti data utama.
5. Managed 9Router hanya boleh diarahkan ke artefak resmi dengan checksum yang diverifikasi operator; DOVIA tidak memverifikasi signature artefak pihak ketiga.
