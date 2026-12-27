# Acceptance Test Matrix — DOVIA MVP

Tanggal: 2026-12-27 · Test runner: `pytest` (**103 test terkumpul: 96 lulus, 7 skip lingkungan/opt-in pada Windows**).
Perintah: `.venv/bin/python -m pytest -q` · Lint: `.venv/bin/ruff check dovia tests scripts packaging/pyinstaller_entry.py`

| Area | ID Task | Skenario | Test / Bukti | Status |
|---|---|---|---|---|
| Config/security | DOV-013, DOV-021 | Host non-loopback ditolak | Validasi `Settings.host` + `dovia doctor` | Lulus |
| Workspace traversal | DOV-081 | `../outside`, `/etc/passwd` ditolak | `tests/test_workspace.py::test_path_traversal_rejected` | Lulus |
| Symlink escape | DOV-081 | Symlink ke luar root ditolak | `test_symlink_escape_rejected` | Lulus |
| Secret files | DOV-083 | `.env`, `*.key` tidak bisa dibaca/ditulis, tersembunyi dari listing | `test_secret_files_denied` | Lulus |
| Backup & diff | DOV-084, DOV-087 | Overwrite membuat backup dan diff terdeteksi | `test_write_creates_backup_and_diff` | Lulus |
| Command allowlist | DOV-085 | Command tidak terdaftar ditolak; arg tambahan ditolak; command valid jalan tanpa shell | `test_command_allowlist`, `test_command_exact_allowlist_blocks_extra_args` | Lulus |
| Git | DOV-087 | Deteksi non-repo dan repo | `test_git_tools_non_repo`, `test_git_tools_repo` | Lulus |
| Health/status | DOV-020, DOV-025 | `/api/health`, `/api/status`, seed 3 agent | `test_health_and_status` | Lulus |
| Project API | DOV-025 | Create valid; path relatif/tidak ada/home ditolak | `test_create_project_and_validation` | Lulus |
| Directory browse API | DOV-025, DOV-058 | List subfolder non-hidden, parent/home/selectable/reason; home/root/data dir tidak selectable; path invalid 422; origin asing & klien non-loopback 403 | `tests/test_api.py::test_browse_directories_for_project_picker` | Lulus |
| Origin guard | DOV-028 | POST dengan Origin asing → 403 | `test_cross_origin_post_rejected` | Lulus |
| E2E pass | DOV-110, DOV-111 | Plan → approval → implementasi file nyata → QA pass → 100% | `test_e2e_plan_approve_complete` | Lulus |
| E2E fail loop | DOV-092 | Command gagal → QA fail → fix cycle → `blocked` setelah batas | `test_qa_failure_blocks_after_fix_cycles` | Lulus |
| E2E fail→fix→pass | DOV-112 | QA fail → Fullstack fix dengan bug context → QA rerun pass → completed, `iteration=1`, `handoff.submitted` | `tests/test_reliability.py::test_qa_fail_then_fix_passes` | Lulus |
| Approval lifecycle | DOV-074 | Revise → re-plan; Reject → cancelled; transisi invalid → 409; terminal | `test_revise_and_reject` | Lulus |
| Pause/resume/cancel | DOV-079 | Transisi invalid → 409; cancel terminal; resume setelah restart | `tests/test_api.py`, `test_restart_recovery_pauses_then_resume_completes` | Lulus |
| Task/QA/usage/artifact | DOV-026, DOV-040, DOV-090, DOV-091 | Endpoint task, QA report, usage, artifact, file/diff/git project | `test_task_qa_usage_artifact_endpoints` | Lulus |
| Provider config/secret | DOV-031, DOV-037 | Tambah/hapus provider; API key tidak muncul di API | `test_agent_and_provider_config` | Lulus |
| Provider live (OpenAI-compatible/Ollama) | DOV-031, DOV-032 | HTTP nyata ke fake server loopback; auth error tanpa retry; Ollama `/api/chat`, `/api/tags` | `tests/test_providers_live.py` (9 test); `tests/test_provider_protocols.py::test_openai_compatible_discovery_default_and_secret`, `test_ollama_model_discovery_and_default` | Lulus |
| Provider native Anthropic & Gemini | DOV-031, DOV-038 | Discovery model, default otomatis, test koneksi, workflow penuh/inherit model kosong, header auth native, payload system/JSON, error auth; server JSON loopback meniru kontrak resmi | `tests/test_provider_protocols.py::test_anthropic_native_full_workflow_and_auth`, `test_gemini_native_discovery_and_agent_plan` | Lulus (fake protocol; belum API key publik nyata) |
| 9Router external & model discovery | DOV-033, DOV-036, DOV-038 | Discovery `/v1/models`, default combo `auto`, agent mewarisi default, workflow penuh via 9Router, API key Bearer, auth discovery/test, `local_only` allowlist loopback, instance external tidak diadopsi | `tests/test_provider_protocols.py::test_9router_external_discover_combo_full_workflow_and_local_only`, `test_9router_discover_auth_error_and_wrong_key_test`; discovery nyata 9Router 0.5.104: 831 model (manual, membaca `/v1/models`) | Lulus (discovery nyata; chat nyata butuh key/model pengguna) |
| Agent default inheritance | DOV-038 | `model=""` → warisi `default_model` provider; tanpa default → error terstruktur | `tests/test_provider_protocols.py::test_empty_agent_model_without_provider_default_is_structured_error` | Lulus |
| 9Router fallback policy | DOV-039, DOV-113 | 9Router 503 → retry terbatas → direct fallback dengan `direct_model`; tanpa fallback gagal; 401 tanpa retry/fallback; 429 bounded; `local_only` blokir cloud; direct/Ollama offline terstruktur | `tests/test_providers_live.py` | Lulus |
| Managed 9Router installer | DOV-034 | Checksum wajib; versi diverifikasi; idempotent; config user terjaga; traversal/symlink ditolak; kegagalan bersih | `tests/test_router9.py::test_installer_*` | Lulus |
| Managed 9Router process manager | DOV-035, DOV-036 | Start/stop, PID + start-time guard, health/auth, startup gagal + log, instance eksternal tidak dihentikan, autostart lifespan, API `/api/gateway/*` | `tests/test_router9.py` (7 test) | Lulus |
| Sandbox OS-level | DOV-086 | Deteksi platform; `required` fail-closed; bwrap: tulis hanya workspace, di luar root diblokir, network diblokir, `/tmp` privat | `tests/test_sandbox.py` (5 test; bwrap di-skip bila tidak ada) | Lulus |
| Migrasi Alembic | DOV-023 | DB kosong → head; idempotent; DB legacy (create_all) di-stamp + `.pre-migrate.bak`; CLI `alembic upgrade head` | `tests/test_reliability.py::test_migrations_idempotent_and_stamp` | Lulus |
| Checkpoint persisten | DOV-079 | Checkpoint plan langkah 0..2 dan exec tersimpan di `checkpoints.sqlite`; API `/checkpoints` | `test_persistent_checkpoints` | Lulus |
| Backup/restore | DOV-117 | Backup online + integritas; file korup ditolak; restore mengembalikan data + safety backup | `test_backup_restore_roundtrip`; CLI `dovia backup/restore` (smoke) | Lulus |
| Restart/crash recovery | DOV-115 | Workflow `implementing` saat crash → `paused` + pesan; resume → completed; data persisten | `test_restart_recovery_pauses_then_resume_completes` | Lulus |
| Performance smoke | DOV-116 | 25 workflow / 200 task / 600 event: list workflow ~96ms, detail ~14ms, events ~20ms, status ~12ms, agents ~10ms (median lokal) | `tests/test_performance.py`, `scripts/perf_smoke.py` | Lulus (angka lokal, bukan benchmark perangkat minimum) |
| Release integrity | DOV-127 | SHA256SUMS roundtrip + tamper/missing; manifest; signing tool absent → error; verifikasi signature | `tests/test_release_integrity.py` (4 test); `scripts/release.py verify` | Lulus (checksum); signing belum |
| WebSocket | DOV-027, DOV-096 | Connect → terima event `approval.required` | `test_websocket_events_stream` | Lulus |
| Frontend asset | DOV-012, DOV-123 | `/` + semua JS/CSS/vendor lokal 200 | `test_frontend_assets_served` | Lulus |
| State machine | DOV-070, DOV-079 | Transisi invalid ditolak; state terminal; tabel state lengkap | `tests/test_orchestrator.py` | Lulus |
| CLI | DOV-120..122 | version, config tanpa secret, stop tanpa pid, doctor | `tests/test_cli.py` | Lulus |
| Browser E2E desktop | DOV-060, DOV-099, DOV-100 | Dashboard live + ringkasan kantor 2D; New Task → modal review → Escape → Approve → backend completed + QA pass; reload persisten; Workflows dengan tab Runs/Task Board/QA/Activity; 6 menu tanpa console error; Code Workspace + Git checkpoint; AI Agents tanpa editor JSON tool_permissions; preset provider fokus; deep-link `#/Workflows/qa` + alias menu lama | `tests/test_browser.py::test_desktop_full_flow_and_all_views` (Playwright + Chromium) | Lulus |
| Browser E2E folder picker project | DOV-025, DOV-058, DOV-060 | Projects → Pilih Folder → modal browse (Home/Naik/breadcrumb/list), pilih folder mengisi `workspace_path` + nama project, Escape menutup, simpan project nyata via API, screenshot | `tests/test_browser.py::test_project_folder_picker` | Lulus |
| Browser E2E mobile | DOV-060 | Viewport 390×844: sidebar off-canvas/open/close, navigasi menutup sidebar, modal folder picker & New Task muat tanpa overflow, Escape menutup, tanpa overflow horizontal | `tests/test_browser.py::test_mobile_navigation_and_modal` | Lulus |
| Packaging wheel/sdist | DOV-124 | Wheel memuat frontend (vendor+font) dan migrations; `scripts/release.py build` + verify; instalasi wheel ke venv bersih | Build nyata 2026-12-25 + `scripts/release.py verify` | Lulus |
| Installer user-level Linux | DOV-125 | `packaging/install.sh`: install wheel → blok PATH idempotent → login/interactive shell baru menemukan `dovia` + `dovia version`; uninstall menghapus launcher/blok PATH dan mempertahankan data; `--purge-data --yes` menghapus data | `tests/test_installer_path.py` (4 test) + smoke nyata dengan HOME sementara & PATH tanpa `~/.local/bin` | Lulus (Linux; Windows/macOS belum clean VM) |
| Binary mandiri Linux | DOV-124/125 | PyInstaller one-file: `version`, `doctor`, `start`, `/api/health`, `/`, vendor/font 200, workflow planning, migrasi Alembic | Smoke nyata `dist/native/dovia` (SHA-256 `d4c57911…13c48fd`, ~51MB, rebuilt 2026-12-26) | Lulus (Linux) |
| Manual smoke | DOV-121 | `dovia start --port 3123` → POST workflow → approve → completed | Log smoke lokal | Lulus |

## Belum tercakup / gap yang diketahui

- **9Router chat/end-to-end nyata**: discovery `/v1/models` sudah diverifikasi terhadap instance 9Router 0.5.104 yang berjalan (831 model, termasuk `ollama/*` dan cloud). Chat/end-to-end nyata belum dijalankan karena belum ada API key/combo default/model lokal terpasang yang boleh dipakai; semua alur chat diuji lewat server HTTP tiruan. Test opt-in `test_real_9router_optional_discovery_and_chat` tersedia (`DOVIA_TEST_REAL_9ROUTER=1`, opsional `DOVIA_TEST_9ROUTER_MODEL`). DOV-033 tetap IN_REVIEW.
- **Provider eksternal ber-API key**: adapter OpenAI-compatible, Anthropic native, Gemini native, Ollama, dan 9Router diuji lewat server HTTP loopback yang meniru kontrak API; belum diuji dengan API key publik nyata.
- **Installer Windows/macOS & `sandbox-exec` macOS**: skrip tersedia (termasuk update PATH otomatis Windows/Inno dan blok PATH shell Linux/macOS), tetapi belum dijalankan di OS asli/clean VM (DOV-125/126).
- **Signing & notarization**: kunci publisher tidak tersedia; checksum + hook signing ada, signature nyata belum (DOV-127).
- **Closed beta & approval rilis**: belum dijalankan (DOV-132..135).
- **FPS/GPU profiling** perangkat kelas bawah dan **WebGL context-loss** runtime belum diukur (DOV-100).
- **Budget token per workflow**, retry non-provider, **QA test plan generator LLM** (DOV-088), **pentest independen/audit dependency** (DOV-114), dan **CI remote** (DOV-015) belum selesai.
- Batas sandbox: Windows belum punya wrapper OS; bwrap memerlukan user namespace; resource CPU/memory limit berbasis cgroup belum diterapkan.
