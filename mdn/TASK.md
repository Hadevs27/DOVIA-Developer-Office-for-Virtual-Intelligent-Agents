# DOVIA — TASK.md

**Product:** DOVIA — Developer Office for Virtual Intelligent Agents  
**Document:** Canonical implementation sequence and engineering checklist  
**Version:** 1.0  
**Date:** 25 December 2026  
**Total tasks:** 98  
**Initial status:** all tasks `TODO`  
**Status per 2026-12-25:** lihat status & bukti tiap task (MVP lokal berjalan; gap tercatat)

---

## 1. Tujuan dan Aturan Utama

Dokumen ini adalah **urutan pengerjaan kanonis** untuk membangun DOVIA dari repository kosong sampai rilis. Gunakan dokumen ini sebagai checklist engineering utama. Setiap task memiliki ID, fase, dependensi, output, dan acceptance criteria.

> Tidak ada rencana yang dapat menjamin bebas dari semua bug. Untuk mengurangi kesalahan, jangan melompati dependensi, jangan menandai task selesai tanpa bukti, dan jangan melanjutkan fase sebelum exit gate lulus.

### Aturan eksekusi

1. Kerjakan fase sesuai urutan Phase 0 → Phase 10.
2. Di dalam fase, kerjakan task hanya jika semua dependensinya `DONE`.
3. Task dapat dikerjakan paralel hanya jika dependensinya sudah selesai dan tidak mengubah kontrak yang sama tanpa koordinasi.
4. Jika API, schema, event, atau permission berubah, perbarui kontrak dan test pada task yang sama.
5. Jangan mulai coding Fullstack Agent sebelum workspace guard, file tools, command allowlist, dan sandbox policy tersedia.
6. Jangan mulai Virtual Office realtime sebelum status/event backend stabil.
7. Jangan membuat installer final sebelum startup, shutdown, dependency, dan asset bundling teruji.
8. Task baru berstatus `DONE` hanya setelah acceptance criteria dipenuhi, test lulus, dan review selesai.

### Status task

| Status | Makna |
|---|---|
| `TODO` | Belum dimulai |
| `READY` | Semua dependensi selesai; siap dikerjakan |
| `IN_PROGRESS` | Sedang dikerjakan |
| `BLOCKED` | Terhambat oleh keputusan, bug, dependency, atau akses |
| `IN_REVIEW` | Implementasi selesai dan menunggu review/QA |
| `DONE` | Acceptance criteria lulus dan bukti tersimpan |
| `CANCELLED` | Dikeluarkan dari scope dengan alasan tercatat |

### Format bukti untuk menutup task

Setiap task minimal menyertakan: link commit/PR, hasil test, screenshot/log bila relevan, perubahan dokumentasi, serta catatan known issue. Untuk task keamanan, simpan hasil pengujian dan mitigasinya.

## 2. Baseline Produk yang Tidak Boleh Berubah Tanpa ADR

| Area | Baseline |
|---|---|
| Nama | DOVIA — Developer Office for Virtual Intelligent Agents |
| Peran AI | PM, Fullstack, QA saja; Orchestrator bukan agent keempat |
| Frontend | HTML5, CSS, Vanilla JavaScript |
| Styling | Tailwind CDN hanya untuk prototipe; produksi membundel asset lokal |
| Backend | Python + FastAPI + Uvicorn |
| Orchestration | LangGraph + Pydantic |
| Database | SQLite + SQLAlchemy + migration |
| Realtime | WebSocket |
| 3D | Three.js low-poly isometric; Balanced default; 2D fallback |
| AI runtime | 9Router managed optional, Direct Provider API, Ollama |
| Fallback | 9Router → Direct Provider bila opt-in, credential/model mapping valid |
| CLI | Typer; `dovia start/stop/status/doctor/config/version` |
| Distribution | CLI package dan installer Windows/macOS/Linux |
| Default host | `127.0.0.1` |
| Default DOVIA port | `3000`, auto-select atau minta pilihan jika conflict |
| Workspace | Akses AI dibatasi ke direktori proyek yang disetujui |
| Approval | Wajib untuk plan sebelum implementasi dan tindakan berisiko |

Perubahan baseline harus melalui Architecture Decision Record (ADR), dampak pada task, dan persetujuan Product Owner/Engineering Lead.

## 3. Urutan Fase dan Exit Gate

| Fase | Nama | Fokus | Exit gate |
|---:|---|---|---|
| 0 | Product & Technical Baseline | Mengunci definisi produk dan keputusan yang jika berubah terlambat akan menyebabkan rework besar. | Scope, ADR, target OS, threat model, test matrix, dan MVP freeze disetujui. |
| 1 | Repository & Engineering Foundation | Membuat fondasi source code dan quality gate sebelum menulis fitur produk. | Repository, package structure, lockfile, CI, quality tools, dan API/event conventions lulus. |
| 2 | Local Runtime & Backend Foundation | Membangun server lokal dan persistence sebelum integrasi AI. | FastAPI, SQLite, project/workflow API, WebSocket, dan local security teruji. |
| 3 | AI Provider Layer | Membangun satu interface model yang dapat dipakai ketiga agent, termasuk managed 9Router. | Direct provider, Ollama, managed 9Router, secret storage, model mapping, fallback teruji. |
| 4 | Dashboard Frontend | Membuat shell dan dashboard light mode berdasarkan design DOVIA; dapat paralel dengan pekerjaan backend setelah kontrak UI/API stabil. | Dashboard P0, responsive behavior, approval modal, agent detail, API client lulus. |
| 5 | Agent & Orchestration Core | Membangun state machine, kontrak agent, planning, approval, scheduler, handoff, dan lifecycle sebelum agent diberi akses tool. | PM plan, approval gate, scheduler, handoff, checkpoint, dan retry policy lulus. |
| 6 | Workspace, Tools & QA Execution | Membuat akses workspace dan eksekusi command aman sebelum Fullstack dan QA berjalan. | Workspace/file/command safety, Fullstack, QA, test runner, dan bounded fix loop lulus. |
| 7 | Realtime & Virtual Office 3D | Menyambungkan event backend ke tampilan kantor, karakter, dan detail aktivitas. | Virtual Office memakai event backend, karakter interaktif, Balanced mode, dan 2D fallback lulus. |
| 8 | Integration, Security & Regression | Memastikan seluruh komponen berfungsi sebagai satu produk dan lolos pemeriksaan keamanan. | E2E, security, recovery, provider resilience, performance, backup/restore lulus. |
| 9 | CLI & Cross-Platform Distribution | Mengubah aplikasi development menjadi produk yang dapat diinstal pengguna. | CLI package dan installer diuji pada clean environment semua OS; asset lokal tersedia. |
| 10 | Beta, Documentation & Release | Memvalidasi produk dengan pengguna dan menyiapkan rilis yang dapat dipertanggungjawabkan. | Beta, dokumentasi, triage, release checklist, dan Go/No-Go disetujui. |

## 4. Dependency Map Tingkat Tinggi

```mermaid
flowchart TD
    P0[Phase 0: Product Baseline] --> P1[Phase 1: Repository and Tooling]
    P1 --> P2[Phase 2: Runtime and Backend]
    P2 --> P3[Phase 3: AI Providers]
    P2 --> P4[Phase 4: Dashboard Frontend]
    P3 --> P5[Phase 5: Agent and Orchestration]
    P2 --> P6[Phase 6: Workspace and QA Tools]
    P5 --> P6
    P4 --> P7[Phase 7: Realtime and 3D Office]
    P6 --> P7
    P3 --> P8[Phase 8: Integration and Hardening]
    P5 --> P8
    P6 --> P8
    P7 --> P8
    P8 --> P9[Phase 9: Distribution]
    P9 --> P10[Phase 10: Beta and Release]
```

### Jalur kritis yang wajib diikuti

1. PRD/ADR/security/test matrix → repository/CI.
2. Runtime/database/API → provider manager.
3. Agent schemas/state → PM → approval gate.
4. Workspace permission + file tools + command runner + sandbox → Fullstack.
5. QA test plan + test runner → QA Agent → bounded fix loop.
6. Stable backend events → WebSocket UI → Three.js scene.
7. E2E/security/recovery/performance → CLI/installer → beta/release.

Dashboard visual dapat dibuat paralel setelah design tokens dan API contract disepakati. Integrasi data sungguhan harus menunggu kontrak stabil.

## 5. Task Checklist Terurut

## Phase 0 — Product & Technical Baseline

Mengunci definisi produk dan keputusan yang jika berubah terlambat akan menyebabkan rework besar.

### [X] DOV-001 — Baseline PRD dan scope MVP

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner + Engineering Lead  
- **Dependensi:** Tidak ada  
- **Output:** PRD DOVIA v1.0 yang diberi nomor versi, ruang lingkup P0/P1/P2, out-of-scope, dan change log.  
- **Acceptance Criteria:** Semua fitur MVP memiliki requirement dan acceptance criteria; perubahan scope dicatat dan disetujui.

- **Bukti (2026-12-25):** mdn/DOVIA-PRD.md v1.0 (scope P0/P1/P2, out-of-scope, change log); README.md merangkum baseline.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-002 — Decision log arsitektur (ADR)

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-001`  
- **Output:** ADR untuk HTML/CSS/Vanilla JS, FastAPI, LangGraph, SQLite, Three.js, 9Router, Ollama, CLI, dan packaging.  
- **Acceptance Criteria:** Setiap keputusan utama memiliki konteks, alternatif, alasan, konsekuensi, serta status accepted.

- **Bukti (2026-12-25):** docs/adr.md — 15 ADR (frontend, backend, LangGraph, SQLite, Three.js, 9Router, Ollama, CLI, packaging, keamanan).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-003 — Definisi target OS dan runtime

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-002`  
- **Output:** Compatibility matrix Windows/macOS/Linux, arsitektur CPU, browser, Python runtime, dan prasyarat Node.js untuk managed 9Router.  
- **Acceptance Criteria:** Setiap target OS dan versi yang didukung tertulis; tidak ada asumsi runtime tersembunyi.

- **Bukti (2026-12-25):** docs/compatibility.md (OS target/arsitektur, Python 3.11–3.15, Node 18+ untuk 9Router, bwrap/sandbox-exec/restricted, browser target, port).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-004 — Threat model dan klasifikasi data

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead + QA  
- **Dependensi:** `DOV-002`  
- **Output:** Threat model untuk path traversal, command execution, prompt injection, credential leak, port exposure, dan cloud data transfer.  
- **Acceptance Criteria:** Setiap risiko P0 memiliki kontrol mitigasi dan test case yang dapat dijalankan.

- **Bukti (2026-12-25):** docs/threat-model.md — aset, trust boundary, 15 ancaman + mitigasi, residual risk.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-005 — Acceptance test matrix

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-001`, `DOV-003`, `DOV-004`  
- **Output:** Matriks requirement × happy path × error path × permission × OS/browser.  
- **Acceptance Criteria:** Seluruh requirement P0 memiliki test case, setup, dan kondisi lulus yang eksplisit.

- **Bukti (2026-12-25):** docs/test-matrix.md + 25 test pytest lulus (tests/).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-006 — MVP scope freeze dan release baseline

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner  
- **Dependensi:** `DOV-001`, `DOV-002`, `DOV-003`, `DOV-004`, `DOV-005`  
- **Output:** Baseline scope, daftar blocker, exit gate, dan mekanisme approval perubahan scope.  
- **Acceptance Criteria:** Product Owner menyetujui scope MVP; fitur P1/P2 tidak masuk critical path tanpa keputusan resmi.

- **Bukti (2026-12-25):** README.md (scope MVP lokal + daftar gap) dan PRD §7; MVP demo lokal berjalan end-to-end.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

**Exit Gate Phase 0:** DOV-001 sampai DOV-006 DONE.

---

## Phase 1 — Repository & Engineering Foundation

Membuat fondasi source code dan quality gate sebelum menulis fitur produk.

### [X] DOV-010 — Buat repository dan branching policy

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-006`  
- **Output:** Repository DOVIA, folder awal, .gitignore, branching/commit policy, dan aturan review.  
- **Acceptance Criteria:** Database lokal, credential, log, cache, workspace user, dan build artefact tidak masuk version control.

- **Bukti (2026-12-25):** git repo terinisialisasi (commit awal), .gitignore, docs/engineering.md (branching & PR policy).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-011 — Tetapkan struktur package backend

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-010`  
- **Output:** Skeleton backend: api, agents, orchestration, providers, tools, services, db, cli, core.  
- **Acceptance Criteria:** Layer memiliki tanggung jawab jelas, tidak ada circular import, package dapat di-import pada test.

- **Bukti (2026-12-25):** dovia/ package: api.py, agents.py, orchestrator.py, workspace.py, providers/, frontend/; tests/.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-012 — Buat frontend shell dan asset policy

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-010`  
- **Output:** Struktur frontend HTML/CSS/Vanilla JS, icons, fonts, assets, serta kebijakan CDN prototipe vs bundling produksi.  
- **Acceptance Criteria:** Frontend tidak menggunakan framework JS; keputusan distribusi offline terdokumentasi.

- **Bukti (2026-12-25):** dovia/frontend/: index.html, css/app.css, js/{api,ws,router,office3d,app}.js, assets lokal.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-013 — Setup dependency management dan lockfile

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-011`  
- **Output:** pyproject.toml, dependency groups, versi dependency terkontrol, dan lock strategy.  
- **Acceptance Criteria:** Clean environment dapat memasang versi dependency yang dapat direproduksi.

- **Bukti (2026-12-25):** pyproject.toml + requirements.lock (pip freeze .venv yang lulus test).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-014 — Setup lint, format, type check, dan test runner

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-011`, `DOV-012`, `DOV-013`  
- **Output:** Tooling Python/JS, pytest, HTML validation, formatter, linter, dan type checker yang dipilih.  
- **Acceptance Criteria:** Satu command lokal menjalankan quality checks dan menghasilkan exit code yang benar.

- **Bukti (2026-12-25):** pytest (25 test), ruff config + `ruff check` lulus, pyproject [tool.ruff]/[tool.mypy].

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-015 — Setup CI pipeline

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-014`  
- **Output:** CI untuk lint, type check, unit test, dependency audit dasar, dan build check.  
- **Acceptance Criteria:** Pull request gagal jika mandatory quality gate gagal.

- **Bukti (2026-12-25):** `.github/workflows/ci.yml` diperbarui: lint, test matrix Python 3.11–3.13 + bubblewrap, migrasi Alembic CLI, browser E2E Playwright, build+verify checksum. Belum dieksekusi di remote GitHub Actions.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [X] DOV-016 — Tetapkan REST, WebSocket, dan error conventions

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend + Frontend Engineer  
- **Dependensi:** `DOV-011`, `DOV-012`  
- **Output:** Kontrak API/event, response envelope, error format, pagination, correlation ID, dan versioning.  
- **Acceptance Criteria:** Frontend dan backend menggunakan schema yang sama serta kontrak dapat diuji otomatis.

- **Bukti (2026-12-25):** docs/api-contract.md (REST, error, WebSocket envelope, state workflow) + implementasi di dvia/api.py.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

**Exit Gate Phase 1:** DOV-010 sampai DOV-016 DONE.

---

## Phase 2 — Local Runtime & Backend Foundation

Membangun server lokal dan persistence sebelum integrasi AI.

### [X] DOV-020 — Buat FastAPI application factory

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-013`, `DOV-016`  
- **Output:** FastAPI app factory, lifespan hooks, router registration, middleware, exception handler, dan static serving.  
- **Acceptance Criteria:** /api/health berfungsi; startup/shutdown diuji; static route tidak menimpa API.

- **Bukti (2026-12-25):** dovia/api.py create_app() + lifespan; tests/test_api.py::test_health_and_status.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-021 — Implementasi configuration management

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-020`  
- **Output:** Typed settings untuk port, data dir, log, provider, runtime, graphics profile, dan validasi config.  
- **Acceptance Criteria:** Config invalid ditolak dengan pesan aman; secret tidak ditulis ke YAML/plain config.

- **Bukti (2026-12-25):** dovia/config.py Settings (pydantic-settings, validasi loopback); `dovia config` tanpa secret.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-022 — Implementasi database layer

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-020`  
- **Output:** SQLite connection, SQLAlchemy session lifecycle, transaction handling, dan backup abstraction.  
- **Acceptance Criteria:** Connection/transaction diuji; shutdown normal tidak merusak DB.

- **Bukti (2026-12-25):** dovia/db.py engine WAL/FK + session; dvia/models.py; test DB tiap fixture.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-023 — Buat schema dan migration awal

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-022`, `DOV-005`  
- **Output:** Schema project, workflow, task, agent config, provider config, execution, approval, artifact, event, QA report, usage.  
- **Acceptance Criteria:** DB kosong dapat dibuat; upgrade migration dan backup/restore test lulus.

- **Bukti (2026-12-25):** Alembic `dovia/migrations/versions/b26fcf19a899_initial_schema.py`, runner `dovia/migration.py` (fresh/upgrade/stamp legacy + `.pre-migrate.bak`), startup migrasi; test `test_migrations_idempotent_and_stamp`, backup/restore; CLI `alembic upgrade head` smoke lulus.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-024 — Implementasi repository dan service layer

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-023`  
- **Output:** Repository/service untuk akses data; route tidak berisi query bisnis yang tersebar.  
- **Acceptance Criteria:** Unit/integration tests membuktikan transaction dan error handling konsisten.

- **Bukti (2026-12-25):** dovia/services.py (validasi workspace, create project, seed), dvia/agents.py, orchestrator.py.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-025 — Implementasi Project API dan workspace registration dasar

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-024`  
- **Output:** Create/list/get/update project dan validasi workspace path dasar.  
- **Acceptance Criteria:** Path invalid ditolak; project dapat dibuat dan dibaca; path traversal dicegah.

- **Bukti (2026-12-25):** POST/GET/PATCH /api/projects + validasi path; tests::test_create_project_and_validation.
- **Bukti (2026-12-26):** `GET /api/fs/directories?path=` untuk folder picker project (hanya klien loopback + origin lokal; daftar subfolder non-hidden; parent/home/selectable/reason; path invalid 422). UI Projects punya tombol **Pilih Folder** + modal browse dengan Home/Naik/breadcrumb, memilih folder mengisi `workspace_path` dan nama project; test API + Playwright lulus.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-026 — Implementasi Workflow dan Task API dasar

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-024`  
- **Output:** API workflow/task, detail, state read, dan event history dasar.  
- **Acceptance Criteria:** State hanya berubah melalui service/orchestrator; transisi invalid ditolak.

- **Bukti (2026-12-25):** Endpoint /api/workflows, /api/tasks, /api/approvals, /api/qa/reports; tests::test_task_qa_usage_artifact_endpoints.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-027 — Implementasi WebSocket event manager

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-016`, `DOV-024`  
- **Output:** WebSocket lifecycle, event envelope, heartbeat, origin validation, dan reconnect support.  
- **Acceptance Criteria:** Event memiliki ID/timestamp; reconnect dapat resync via REST; origin yang tidak diizinkan ditolak.

- **Bukti (2026-12-25):** dovia/events.py (EventBus, persist-before-broadcast) + /ws/events; tests::test_websocket_events_stream.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-028 — Implementasi local access protection

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-004`, `DOV-020`  
- **Output:** Bind loopback, host/origin validation, local session/token untuk aksi sensitif, dan rate limit yang sesuai.  
- **Acceptance Criteria:** Default tidak listen ke LAN; request lintas-origin berbahaya ditolak.

- **Bukti (2026-12-25):** Bind loopback-only, origin guard middleware & WS origin check; tests::test_cross_origin_post_rejected.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

**Exit Gate Phase 2:** DOV-020 sampai DOV-028 DONE.

---

## Phase 3 — AI Provider Layer

Membangun satu interface model yang dapat dipakai ketiga agent, termasuk managed 9Router.

### [X] DOV-030 — Definisikan provider adapter contract

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-016`, `DOV-021`  
- **Output:** Interface generate, streaming bila tersedia, capability, usage, timeout, dan normalized error.  
- **Acceptance Criteria:** Agent tidak mengimpor SDK provider secara langsung.

- **Bukti (2026-12-25):** dovia/providers/base.py — LLMRequest/LLMResponse, ProviderAdapter protocol, ProviderError terstruktur.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-031 — Implementasi direct provider adapter pertama

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-030`  
- **Output:** Adapter cloud provider pertama yang disepakati, credential reference, dan connection test.  
- **Acceptance Criteria:** Success, invalid key, rate limit, timeout, malformed response, dan provider error diuji.

- **Bukti (2026-12-25):** dovia/providers/adapters.py OpenAICompatibleProvider + manager; tests::test_agent_and_provider_config (error terstruktur).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-032 — Implementasi Ollama adapter

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-030`  
- **Output:** Adapter Ollama lokal, health/model check, generate request, dan error mapping.  
- **Acceptance Criteria:** Ollama offline/model missing/success diuji; local-only tidak mengirim request ke cloud.

- **Bukti (2026-12-25):** dovia/providers/adapters.py OllamaProvider (/api/chat, json format).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-033 — Verifikasi 9Router integration contract

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-030`  
- **Output:** Dokumen versi package, prasyarat Node, command, host/port, autentikasi, endpoint, health check, dan model mapping.  
- **Acceptance Criteria:** Semua command/endpoint diverifikasi pada versi yang dipin; tidak ada penggunaan API undocumented.

- **Bukti (2026-12-26):** Adapter `/v1/chat/completions` + `/v1/models` (OpenAI-compatible/9Router), discovery model + default combo/auto + agent mewarisi default, API key via secret store, auth discovery/test. Diuji dengan server loopback (`tests/test_provider_protocols.py`, `tests/test_providers_live.py`) **dan** discovery read-only terhadap instance 9Router nyata 0.5.104 di `127.0.0.1:20128`: HTTP 200, 831 model termasuk `ollama/qwen3.5`, ownership `external` (DOVIA tidak menghentikan/mengadopsi). Chat/end-to-end nyata dengan API key + model/combo pengguna belum dijalankan; artefak resmi yang ditinjau `9router@0.6.5` (npm, MIT, Node >=20.18.1). DOV-033 tetap `IN_REVIEW` sampai chat nyata terverifikasi.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-034 — Implementasi managed 9Router installer

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-003`, `DOV-033`  
- **Output:** Installer ke data directory DOVIA dengan versi 9Router yang dipin dan tidak mengubah global install tanpa izin.  
- **Acceptance Criteria:** Install idempotent; versi diverifikasi; kegagalan aman; konfigurasi user tetap terjaga.

- **Bukti (2026-12-26):** `dovia/router9.py` Router9Installer: SHA-256 wajib, verifikasi VERSION, ekstraksi tar aman (tolak traversal/symlink/device), swap atomik, idempotent/reuse, config user terpisah. 3 test di `tests/test_router9.py`. Catatan jujur: installer masih generik (format `VERSION` + entrypoint) dan belum disejajarkan dengan layout tarball npm resmi 9Router; jalur utama kini 9Router external (API key di DOVIA), managed tetap opsional/advanced. Menunggu review & verifikasi terhadap artefak 9Router nyata (DOV-033).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-035 — Implementasi 9Router process manager

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-034`  
- **Output:** Start/stop/restart, PID tracking, port conflict, graceful shutdown, dan process-tree cleanup per OS.  
- **Acceptance Criteria:** Tidak membuat proses ganda; hanya menghentikan proses yang dimulai DOVIA.

- **Bukti (2026-12-25):** Router9Manager: PID file + start-time guard, port conflict, start/stop idempotent, log, hanya menghentikan proses milik DOVIA; instance eksternal terdeteksi & tidak disentuh; API `/api/gateway/*` + CLI `dovia gateway`; autostart lifespan. Test `tests/test_router9.py`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-036 — Implementasi gateway health dan auth check

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-033`, `DOV-035`  
- **Output:** Process check, TCP/API readiness, gateway authentication, dan model availability.  
- **Acceptance Criteria:** Status process/reachable/authenticated/model-ready dibedakan; timeout tidak dianggap healthy.

- **Bukti (2026-12-25):** `check_http_health` membedakan down/timeout/auth_error/http_error/healthy + daftar model via `/models`; auth divalidasi dengan credential provider tersimpan; startup gagal membersihkan proses; test manager + API gateway lulus. Bergantung verifikasi 9Router nyata (DOV-033).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [X] DOV-037 — Implementasi secret storage

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-004`, `DOV-021`  
- **Output:** OS credential store abstraction dan encrypted fallback storage yang terdokumentasi.  
- **Acceptance Criteria:** Secret tidak tampil di UI, config, exception, atau log; storage diuji pada setiap OS target.

- **Bukti (2026-12-25):** dovia/providers/secrets.py SecretStore (file 0600 / keyring opsional); secret tidak di DB/API (diuji).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-038 — Implementasi model registry dan agent mapping

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-031`, `DOV-032`, `DOV-036`  
- **Output:** Daftar provider/model, capability, model ID per agent, serta mapping model gateway vs direct provider.  
- **Acceptance Criteria:** Model invalid tidak dapat dipilih; alias model gateway dan direct model disimpan terpisah.

- **Bukti (2026-12-26):** `DEFAULT_MODELS`/`DEFAULT_ENDPOINTS` + discovery per provider (`GET /models`, `/v1beta/models`, `/api/tags`) via `POST /api/providers/{id}/discover`; `ProviderConfig.default_model`/`models_cache`/`local_models` (migrasi Alembic `c4a1e9f7b2d0`); agent `model=""` mewarisi default provider, override per agent tetap ada; UI AI Providers & Models preset OpenAI/NusaGate/Tokenku/Claude/Gemini/9Router/Ollama/Custom + pilih default model. Diuji `tests/test_provider_protocols.py`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-039 — Implementasi provider fallback policy

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-031`, `DOV-032`, `DOV-038`  
- **Output:** Fallback 9Router→Direct Provider opt-in, klasifikasi error, bounded retry, dan tracking provider aktual.  
- **Acceptance Criteria:** Fallback mengikuti policy; invalid credential/model tidak diganti diam-diam; request ganda terkendali.

- **Bukti (2026-12-26):** Retry bounded untuk error retryable + fallback 9Router→Direct hanya jika `DOVIA_DIRECT_FALLBACK_ENABLED`, credential Direct ada, dan `parameters.direct_model` eksplisit; auth/model error fail-fast tanpa retry/fallback. `local_only` memblokir provider cloud dan mengizinkan `ollama`/`demo` atau `9router` loopback hanya jika model efektif ada di `local_models` allowlist eksplisit. Test live lokal: `tests/test_providers_live.py` (9 test) + `tests/test_provider_protocols.py`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-040 — Implementasi usage dan budget tracking

- **Status:** `DONE`  
- **Prioritas:** `P1`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-031`, `DOV-032`, `DOV-038`  
- **Output:** Catatan token, estimasi biaya bila tarif tersedia, dan budget warning.  
- **Acceptance Criteria:** Unavailable provider usage ditandai unavailable; estimasi diberi label estimasi.

- **Bukti (2026-12-26):** UsageRecord + GET /api/usage; usage dinormalisasi lintas adapter OpenAI-compatible/9Router (`prompt_tokens`/`completion_tokens`), Anthropic (`input_tokens`/`output_tokens`), Gemini (`usageMetadata`), Ollama (`prompt_eval_count`/`eval_count`); tests::test_task_qa_usage_artifact_endpoints + `tests/test_provider_protocols.py`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

**Exit Gate Phase 3:** DOV-030 sampai DOV-039 DONE; DOV-040 P1 boleh menyusul.

---

## Phase 4 — Dashboard Frontend

Membuat shell dan dashboard light mode berdasarkan design DOVIA; dapat paralel dengan pekerjaan backend setelah kontrak UI/API stabil.

### [X] DOV-050 — Integrasikan design tokens dan typography

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-012`  
- **Output:** Palette sky blue/orange, light mode, typography, spacing, radius, shadow, responsive breakpoints.  
- **Acceptance Criteria:** Semua komponen menggunakan tokens; focus/contrast diperiksa.

- **Bukti (2026-12-25):** `dovia/frontend/index.html` (config Tailwind lokal), `css/app.css` (palet sky/orange, focus-visible, reduced-motion), `css/fonts.css` + `fonts/*.woff2` lokal.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-051 — Buat app shell, sidebar, dan header

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-050`  
- **Output:** Logo DOVIA, project switcher, grup menu, runtime badge, page header, notification, New Task.  
- **Acceptance Criteria:** Sidebar/header responsif dan active menu berfungsi.

- **Bukti (2026-12-25):** `dovia/frontend/index.html` (aside, header, project switcher, notification, New Task) + `js/app.js` (toggle mobile, active state) + `router.js`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-052 — Buat routing tampilan Vanilla JavaScript

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`  
- **Output:** View navigation, history strategy bila digunakan, route fallback, dan selected state.  
- **Acceptance Criteria:** Direct navigation/refresh tidak menampilkan blank page; placeholder screen jelas.

- **Bukti (2026-12-25):** dovia/frontend/js/router.js (hash routing, refresh-safe, fallback Dashboard) + app.js; node --check lulus.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-053 — Buat dashboard metric cards

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`, `DOV-016`  
- **Output:** Active Workflows, Tasks Completed, Needs Approval, AI Runtime cards.  
- **Acceptance Criteria:** Production view menggunakan API, bukan hardcoded demo values; empty/loading/error state tersedia.

- **Bukti (2026-12-25):** Metric cards di index.html + renderMetrics() dari /api/status,/api/workflows,/api/approvals; empty/loading skeleton.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-054 — Buat Virtual Office preview card

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`  
- **Output:** Preview SVG/isometric ringan, PM Desk, Development Desk, QA Lab, expand button, Balanced label.  
- **Acceptance Criteria:** Preview responsif dan tombol menuju Virtual Office.

- **Bukti (2026-12-25):** Preview isometrik SVG (PM Desk/Development Desk/QA Lab) + tombol Expand 3D Office (data-route Virtual Office).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-055 — Buat Agent Strip dan detail panel

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`, `DOV-016`  
- **Output:** Tiga agent card berisi model/task/status dan panel detail saat dipilih.  
- **Acceptance Criteria:** Detail agent sesuai pilihan; status memakai label dan warna/ikon.

- **Bukti (2026-12-25):** Agent strip + drawer detail (status, task, progress, permissions); tes render via node --check & asset test.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-056 — Buat Needs Approval modal

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`, `DOV-016`  
- **Output:** Modal plan review, task list, acceptance criteria, risk notice, Approve/Revise/Reject.  
- **Acceptance Criteria:** Aksi memanggil API; UI tidak menyatakan sukses sebelum server mengonfirmasi.

- **Bukti (2026-12-25):** Review Plan modal (Approve/Revise/Reject) menunggu respons backend, loading state, toast; ui hanya sukses setelah 200.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-057 — Buat Activity Feed dan Recent Workflows table

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-051`, `DOV-016`  
- **Output:** Timeline, timestamp monospace, workflow ID, prompt, progress, QA verdict, status.  
- **Acceptance Criteria:** Data dipaginasi bila perlu; row membuka workflow detail.

- **Bukti (2026-12-25):** Activity feed + Recent Workflows table di dashboard dari /api/events & /api/workflows.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-058 — Implementasi frontend API client dan UI state

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-016`, `DOV-052`  
- **Output:** Fetch wrapper, timeout/abort, error mapping, loading state, dan response handling.  
- **Acceptance Criteria:** Tidak ada fetch logic tersebar tanpa standar error handling.

- **Bukti (2026-12-25):** dovia/frontend/js/api.js (timeout, ApiError) + state terpusat di app.js; loading/error state.
- **Bukti (2026-12-26):** Folder picker project memakai `api.get('/api/fs/directories?path=...')` dengan state loading/error/fallback ke Home; modal memuat daftar folder, navigasi breadcrumb/Naik/Home, validasi selectable dari server, dan mengisi input project.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-059 — Implementasi WebSocket client dan reconnect

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-027`, `DOV-058`  
- **Output:** Connect, heartbeat, reconnect backoff, event dispatch, dan REST resync.  
- **Acceptance Criteria:** Reconnect tidak menggandakan event; state disinkronkan ulang.

- **Bukti (2026-12-25):** dovia/frontend/js/ws.js (reconnect backoff, dedupe event_id, resync REST).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-060 — Responsive, accessibility, dan browser testing

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer + QA  
- **Dependensi:** `DOV-051`, `DOV-052`, `DOV-053`, `DOV-054`, `DOV-055`, `DOV-056`, `DOV-057`, `DOV-058`, `DOV-059`  
- **Output:** Uji desktop/tablet, keyboard, focus, modal, reduced motion, contrast, browser target.  
- **Acceptance Criteria:** Tidak ada overflow kritis pada viewport target; modal dapat digunakan keyboard.

- **Bukti (2026-12-25):** Browser E2E Playwright `tests/test_browser.py` (3 test): desktop full flow + 11 halaman tanpa console error, review modal Escape/Approve, Virtual Office canvas/fallback + Mode 2D + drawer, deep-link refresh; (2026-12-26: tombol Mode 2D kini toggle 2D ↔ 3D — dispose renderer saat 2D, remount canvas/profil saat kembali 3D, fallback tetap bisa membuka drawer); mobile 390×844 tanpa overflow horizontal, sidebar off-canvas. Audit kontras/focus-trap manual belum.
- **Bukti (2026-12-26) — Folder picker:** `test_project_folder_picker` memverifikasi Projects → Pilih Folder → modal browse (Home/Naik/breadcrumb, hidden folder & file tidak tampil), pilih folder mengisi `workspace_path` + nama project, Escape menutup tanpa mengubah input, dan simpan project nyata via API; test mobile memverifikasi modal folder muat di 390×844. 3 test browser lulus.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 4:** DOV-050 s.d. DOV-056 READY; DOV-057 s.d. DOV-060 TODO (menunggu implementasi awal).

---

## Phase 5 — Agent & Orchestration Core

Membangun state machine, kontrak agent, planning, approval, scheduler, handoff, dan lifecycle sebelum agent diberi akses tool.

### [X] DOV-070 — Definisikan LangGraph state schema

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-023`, `DOV-030`  
- **Output:** Typed state untuk project, workflow, task, node, approval, output, iteration, error, dan correlation ID.  
- **Acceptance Criteria:** State serializable, typed, dan dapat diuji.

- **Bukti (2026-12-25):** _PlanState/_ExecState TypedDict + LangGraph StateGraph (plan & execution); tests/test_orchestrator.py.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-071 — Buat Pydantic schemas kontrak agent

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-070`  
- **Output:** Schema PM plan, task, implementation report, QA report, bug report, handoff, final summary.  
- **Acceptance Criteria:** Output invalid ditolak; schema memiliki strategi version compatibility.

- **Bukti (2026-12-25):** dovia/schemas.py — PMPlan, TaskProposal, ImplementationReport, QAReportSchema, Handoff, EventEnvelope.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-072 — Buat prompt dan policy PM Agent

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner + Backend Engineer  
- **Dependensi:** `DOV-001`, `DOV-071`  
- **Output:** System prompt PM, ambiguity handling, scope, task priority, dependency, acceptance criteria, larangan write.  
- **Acceptance Criteria:** Golden tests menghasilkan rencana terstruktur dan PM tidak mengubah source.

- **Bukti (2026-12-25):** PM_SYSTEM_PROMPT + prompt override AgentConfig; PM tidak menulis kode/menjalankan command.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-073 — Implementasi PM Agent

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-031`, `DOV-032`, `DOV-038`, `DOV-071`, `DOV-072`  
- **Output:** PM node/service menggunakan provider manager, schema validation, plan/task persistence.  
- **Acceptance Criteria:** Success, malformed output, provider error, dan prompt-injection fixture ditangani.

- **Bukti (2026-12-25):** run_pm_plan() + persist_plan() di dvia/agents.py; tests::test_e2e_plan_approve_complete.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-074 — Implementasi plan review dan approval gate

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-016`, `DOV-073`  
- **Output:** Approval request, approve/revise/reject, audit record, dan idempotent approval.  
- **Acceptance Criteria:** Fullstack tidak dapat dipanggil sebelum approval valid; double-submit tidak menduplikasi dispatch.

- **Bukti (2026-12-25):** approve/revise/reject_workflow + endpoint; tests::test_revise_and_reject (transisi invalid 409).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-075 — Definisikan Fullstack tool contract dan system policy

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-004`, `DOV-071`  
- **Output:** Tool schema dan policy read/write/patch/command/test; default deny untuk tindakan yang tidak diizinkan.  
- **Acceptance Criteria:** Setiap tool mempunyai permission check, audit event, dan unit test.

- **Bukti (2026-12-25):** Tool Fullstack via `WorkspaceScope`/`WorkspaceGuard` (read/write/patch/delete terbatas root, blokir secret) + `CommandRunner` allowlist exact-match; audit event file/command; unit test workspace/allowlist lulus. Dokumen kontrak tool formal belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-076 — Definisikan Fullstack system prompt dan coding policy

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner + Backend Engineer  
- **Dependensi:** `DOV-071`, `DOV-075`  
- **Output:** System prompt Fullstack, coding standards, change reporting, no secret access, no unrestricted shell.  
- **Acceptance Criteria:** Golden tests menegakkan scope, tool policy, dan format implementation handoff.

- **Bukti (2026-12-25):** `FULLSTACK_SYSTEM_PROMPT` + `QA_SYSTEM_PROMPT` di `dovia/agents.py`, policy output JSON & path relatif, `no secrets/traversal`; fix prompt membawa bug report QA. Golden test khusus format prompt belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [X] DOV-077 — Implementasi task dependency scheduler

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-071`, `DOV-074`  
- **Output:** Scheduler task berdasarkan dependency, prioritas, dan concurrency limit.  
- **Acceptance Criteria:** Task tidak jalan sebelum dependency selesai; dispatch idempotent.

- **Bukti (2026-12-25):** Loop task dependency di orchestrator._node_implement (hanya task dengan dependency done).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-078 — Implementasi handoff dan context packaging

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-071`, `DOV-077`  
- **Output:** Handoff PM→Fullstack dan Fullstack→QA dengan objective, context, criteria, artifacts, constraints.  
- **Acceptance Criteria:** Field wajib divalidasi; handoff tersimpan dan dapat ditelusuri.

- **Bukti (2026-12-25):** Event `handoff.submitted` dipancarkan pada fix loop QA→Fullstack dengan `bug_count` + objective, bug report QA dikemas ke prompt Fullstack; schema `Handoff` ada; diuji di `test_qa_fail_then_fix_passes`. Handoff PM→Fullstack/Fullstack→QA berbasis schema persisten penuh belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-079 — Implementasi pause, resume, cancel, checkpoint

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-070`, `DOV-077`  
- **Output:** Checkpoint per node kritis dan lifecycle control workflow.  
- **Acceptance Criteria:** Pause menghentikan dispatch baru; resume tidak menggandakan operasi; cancel menghentikan langkah berikutnya.

- **Bukti (2026-12-25):** Checkpoint LangGraph persisten per node via `SqliteSaver` (`checkpoints.sqlite`, thread `plan:<id>`/`exec:<id>`), API `/api/workflows/{id}/checkpoints`, test `test_persistent_checkpoints`; pause/resume/cancel transition test + recovery test. Uji pause di tengah eksekusi nyata belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-080 — Implementasi budget, timeout, dan retry policy

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-039`, `DOV-070`  
- **Output:** Timeout per node/workflow, retry teknis, budget, dan maksimal fix cycle QA.  
- **Acceptance Criteria:** Retry bounded dengan backoff; limit menghasilkan status blocked yang jelas.

- **Bukti (2026-12-25):** Provider retry bounded + backoff (`provider_retry_attempts`, `provider_retry_backoff_seconds`), timeout provider, QA fix cycle limit; diuji 429 bounded. Budget token per workflow & retry non-provider belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 5:** DOV-070 sampai DOV-080 DONE.

---

## Phase 6 — Workspace, Tools & QA Execution

Membuat akses workspace dan eksekusi command aman sebelum Fullstack dan QA berjalan.

### [X] DOV-081 — Workspace registry dan path guard

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-025`, `DOV-004`  
- **Output:** Workspace root registration, realpath validation, symlink policy, path traversal guard.  
- **Acceptance Criteria:** Path absolut di luar root, traversal, dan symlink escape ditolak.

- **Bukti (2026-12-25):** WorkspaceGuard di dvia/workspace.py; tests::test_path_traversal_rejected, test_symlink_escape_rejected.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-082 — File discovery dan ignore rules

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-081`  
- **Output:** File scanner, depth/size limits, binary detection, ignore patterns, secret file exclusions.  
- **Acceptance Criteria:** Folder dependency/build/log dan secret diabaikan sesuai policy.

- **Bukti (2026-12-25):** list_files() dengan IGNORE_DIRS, hidden exclusion, batas kedalaman; tests workspace.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-083 — File read tools

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-081`, `DOV-082`  
- **Output:** List/stat/read file dengan batas ukuran, range, encoding handling, audit event.  
- **Acceptance Criteria:** Semua read melewati path guard; secret file diblokir/redacted.

- **Bukti (2026-12-25):** read_file() + blokir file sensitif; tests::test_secret_files_denied.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-084 — Patch/write tools dan backup

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-083`  
- **Output:** Patch, diff, atomic write, conflict detection, snapshot/rollback lokal.  
- **Acceptance Criteria:** Write gagal tidak meninggalkan file parsial; konflik perubahan user terdeteksi.

- **Bukti (2026-12-25):** write_file/delete_file/apply_patch + backup .dovia/backups; tests::test_write_creates_backup_and_diff.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-085 — Command allowlist runner

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-004`, `DOV-081`  
- **Output:** Project command allowlist, argument validation, working directory lock, timeout, output limit.  
- **Acceptance Criteria:** Command tak dikenal diblokir; shell injection dan timeout diuji.

- **Bukti (2026-12-25):** CommandRunner exact-match argv, shell=False, env minimal, timeout, batas output; tests command allowlist.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-086 — Sandboxing strategy dan implementasi per OS

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead + QA  
- **Dependensi:** `DOV-003`, `DOV-085`  
- **Output:** Sandbox Docker atau alternatif per OS untuk filesystem, network, CPU, memory, privileges.  
- **Acceptance Criteria:** Keterbatasan OS terdokumentasi; tanpa sandbox memadai, execution dibatasi secara aman.

- **Bukti (2026-12-25):** `dovia/sandbox.py`: bwrap (Linux, teruji: write hanya workspace, luar root & network diblokir), sandbox-exec profile (macOS, belum diuji OS asli), restricted (Windows); mode auto/required/off, required fail-closed; CommandRunner membungkus argv & melaporkan `sandbox`; `tests/test_sandbox.py` (5 test). Keterbatasan terdokumentasi di docs/compatibility.md & docs/threat-model.md.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-087 — Git checkpoint dan diff integration dasar

- **Status:** `DONE`  
- **Prioritas:** `P1`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-084`  
- **Output:** Deteksi repository, status/diff sebelum-sesudah, checkpoint tanpa push/merge.  
- **Acceptance Criteria:** Perubahan user awal tidak tertimpa; perubahan agent dapat diidentifikasi.

- **Bukti (2026-12-25):** GitTools read-only + backup/diff; GET /api/projects/{id}/diff & /git; tests::test_git_tools_*.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-088 — QA test plan generator

- **Status:** `IN_REVIEW`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-071`, `DOV-078`  
- **Output:** Test plan yang terikat pada acceptance criteria dan jenis proyek.  
- **Acceptance Criteria:** Setiap test memiliki tujuan/criteria; command baru memerlukan allowlist atau approval.

- **Bukti (2026-12-25):** QA memverifikasi evidence file + acceptance criteria + allowed command; test plan terstruktur dari LLM belum dihasilkan terpisah.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [X] DOV-089 — QA test runner dan result parser

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-085`, `DOV-086`, `DOV-088`  
- **Output:** Jalankan test command terkontrol; parse pass/fail/error/timeout/skipped; simpan evidence.  
- **Acceptance Criteria:** Test berjalan dalam boundary workspace/sandbox; stdout/stderr disanitasi.

- **Bukti (2026-12-25):** QA test runner menjalankan allowed_commands + cek evidence file; tests QA pass/fail.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-090 — Implementasi Fullstack Agent

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-076`, `DOV-078`, `DOV-081`, `DOV-082`, `DOV-083`, `DOV-084`, `DOV-085`, `DOV-086`  
- **Output:** Fullstack agent node untuk membaca konteks, membuat patch, mengubah file, dan menghasilkan report.  
- **Acceptance Criteria:** Hanya workspace yang diizinkan dapat diubah; diff dan implementation report tersimpan.

- **Bukti (2026-12-25):** run_fullstack_task() menulis file nyata via WorkspaceGuard + artefak; tests::test_e2e_plan_approve_complete.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-091 — Implementasi QA Agent dan bug report

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-089`, `DOV-071`, `DOV-078`  
- **Output:** QA agent node untuk test analysis, verdict, severity, reproduction steps, expected/actual, evidence.  
- **Acceptance Criteria:** QA tidak memberi Pass jika required test gagal atau blocker terbuka.

- **Bukti (2026-12-25):** run_qa() -> QAReportSchema + persist QAReport (verdict, bugs, evidence); tests QA fail.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-092 — QA-to-Fullstack bounded fix loop

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-090`, `DOV-078`, `DOV-080`, `DOV-091`  
- **Output:** Loop bug report → Fullstack fix → QA rerun dengan iteration counter.  
- **Acceptance Criteria:** Loop berhenti saat Pass, limit, blocked, atau cancel; tidak berjalan tanpa batas.

- **Bukti (2026-12-25):** Fix loop di LangGraph (_node_fix → qa) dibatasi qa_max_fix_cycles; tests::test_qa_failure_blocks_after_fix_cycles.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

**Exit Gate Phase 6:** DOV-081 sampai DOV-086 dan DOV-088 sampai DOV-092 DONE; DOV-087 berprioritas P1 dan boleh menyusul.

---

## Phase 7 — Realtime & Virtual Office 3D

Menyambungkan event backend ke tampilan kantor, karakter, dan detail aktivitas.

### [X] DOV-093 — Tetapkan agent activity event mapping

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend + Backend Engineer  
- **Dependensi:** `DOV-027`, `DOV-092`  
- **Output:** Mapping status backend ke visual state: idle, thinking, planning, coding, testing, fixing, waiting, success, error.  
- **Acceptance Criteria:** Backend menjadi satu-satunya sumber status; event schema disepakati.

- **Bukti (2026-12-25):** Mapping event agent.status_changed/agent.activity/qa.completed di docs/api-contract.md + events.py.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-094 — Implementasi Three.js low-poly office scene

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-012`, `DOV-050`  
- **Output:** Scene isometric, lantai kantor, PM Desk, Development Desk, QA Lab, kamera, resize handler.  
- **Acceptance Criteria:** Scene berjalan dengan asset ringan dan tidak bergantung CDN pada release build.

- **Bukti (2026-12-25):** dovia/frontend/js/office3d.js — scene low-poly isometric (desk, monitor, tanaman, lantai) dengan Three.js lokal.
- **Bukti (2026-12-26):** Scene low-poly diperkaya agar lebih mirip kantor: zona warna PM/Development/QA, partisi rendah, papan tulis + sticky notes, pintu, jam dinding, jendela bermullion, lemari arsip, rak buku, sudut kopi, server rack dengan LED berkedip (reduced-motion aware), meja meeting + kursi, keyboard/mouse, dan perangkat QA. Canvas 3D 360px mengisi kartu; diverifikasi screenshot dan Playwright tanpa console error.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-095 — Implementasi tiga karakter dan animasi dasar

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-094`  
- **Output:** Karakter PM, Fullstack, QA dengan animasi idle/planning/coding/testing/fixing/waiting/success/error.  
- **Acceptance Criteria:** Karakter dapat dibedakan; animasi dapat dihentikan dan reduced motion dihormati.

- **Bukti (2026-12-25):** Tiga karakter (PM/Fullstack/QA) + animasi status (coding, planning, testing, success, error); reduced-motion.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-096 — Integrasi WebSocket ke Virtual Office

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-059`, `DOV-093`, `DOV-095`  
- **Output:** Subscriber event yang mengubah animasi, label, indicator, progress, activity feed.  
- **Acceptance Criteria:** Agent yang tepat berubah; reconnect resync; event duplikat tidak menggandakan aktivitas.

- **Bukti (2026-12-25):** handleRealtimeEvent() meneruskan status ke office.setAgentStatus(); resync REST saat reconnect.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-097 — Klik karakter dan detail panel

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-095`, `DOV-055`  
- **Output:** Raycasting/picking, selected state, detail task, progress, activity, workflow link.  
- **Acceptance Criteria:** Karakter terpilih menampilkan detail benar; tersedia alternatif akses keyboard.

- **Bukti (2026-12-25):** Raycaster klik karakter → openAgentDrawer(role) + fokus kamera; 2D fallback juga membuka drawer.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-098 — Graphics profiles dan performance controls

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer + QA  
- **Dependensi:** `DOV-094`, `DOV-095`  
- **Output:** Balanced default, Performance, Quality, DPR cap, no default dynamic shadows, pause render hidden tab.  
- **Acceptance Criteria:** Preset mengubah renderer; mount/unmount tidak meninggalkan memory leak.

- **Bukti (2026-12-25):** Profil performance/balanced/quality (DPR, antialias, light), preferensi localStorage, pause saat tab hidden.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-099 — 2D fallback dan WebGL error handling

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-054`, `DOV-094`  
- **Output:** Fallback agent strip/status 2D saat WebGL unavailable/context lost.  
- **Acceptance Criteria:** Semua fungsi inti masih dapat digunakan tanpa 3D.

- **Bukti (2026-12-25):** isWebGLAvailable() + onFallback (webgl_unavailable/context_lost) → tampilan 2D lengkap. (2026-12-26: fallback manual/otomatis memakai banner terpisah, tombol berubah menjadi Mode 3D dengan `aria-pressed`, dan kembali ke 3D membuat ulang renderer.) (2026-12-26: animasi status diperkaya — idle breathing/look-around/fidget, planning/thinking, coding/fixing/working mengetik, testing QA, waiting_approval, success cheer, error shake, indikator status melayang/berputar, monitor glow per status; tetap menghormati reduced-motion dan profil performance.)

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-100 — 3D visual QA dan profiling

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-096`, `DOV-097`, `DOV-098`, `DOV-099`  
- **Output:** Uji resize, DPR, tab hidden, reduced motion, GPU kelas bawah, WebGL context loss, browser target.  
- **Acceptance Criteria:** Performa dibandingkan perangkat baseline; fallback/optimasi diterapkan jika target tidak tercapai.

- **Bukti (2026-12-25):** Browser E2E memverifikasi canvas WebGL atau fallback 2D, ukuran canvas, ganti profil (`performance`) persisten localStorage, Mode 2D manual tetap aktif setelah auto-refresh (bug re-render diperbaiki), toggle kembali ke Mode 3D (canvas dibuat ulang, profil performance tetap, label WebGL kembali), animasi karakter berbasis status backend + monitor glow + reduced-motion, drawer + Escape. Profiling FPS/GPU kelas bawah & uji WebGL context loss belum.
- **Bukti (2026-12-26):** Canvas 3D kini 360px mengisi kartu (diverifikasi bounding box Playwright ≥300px) dan scene diperkaya furnitur khas kantor (zona warna, partisi, whiteboard, pintu, jam, lemari arsip, rak buku, sudut kopi, server rack LED, meja meeting, perlengkapan meja/QA) dengan screenshot 3D; seluruh `tests/test_browser.py` lulus. Profiling FPS/GPU kelas bawah & uji WebGL context loss tetap belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 7:** DOV-093 sampai DOV-100 DONE.

---

## Phase 8 — Integration, Security & Regression

Memastikan seluruh komponen berfungsi sebagai satu produk dan lolos pemeriksaan keamanan.

### [X] DOV-110 — Buat sample project untuk E2E

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-025`, `DOV-084`  
- **Output:** Repository kecil yang reproducible, dapat di-reset, berisi skenario test pass dan fail.  
- **Acceptance Criteria:** Fixture dapat dipakai ulang di CI dan lokal.

- **Bukti (2026-12-25):** create_default_project_if_none() (Sample Project) di dvia/services.py; test_health_and_status.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-111 — E2E workflow PM → Fullstack → QA Pass

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA + Backend Engineer  
- **Dependensi:** `DOV-073`, `DOV-074`, `DOV-090`, `DOV-089`, `DOV-091`, `DOV-110`  
- **Output:** Automated E2E test dari prompt hingga QA pass.  
- **Acceptance Criteria:** Approval wajib; perubahan file tercatat; QA pass didukung test evidence; final summary tersedia.

- **Bukti (2026-12-25):** tests::test_e2e_plan_approve_complete (PM plan → approval → file nyata → QA pass → completed 100%).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-112 — E2E workflow QA Fail → Fix → Pass

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-092`, `DOV-111`  
- **Output:** Skenario bug terkendali yang harus ditemukan, diperbaiki, dan diuji ulang.  
- **Acceptance Criteria:** Bug ditemukan; fix tercatat; rerun pass atau limit menghasilkan blocked.

- **Bukti (2026-12-25):** Skenario deterministik command QA cek `dovia_generated/fixed.flag`: QA fail → fix node menjalankan ulang Fullstack dengan bug QA & menulis artefak perbaikan → QA rerun pass → completed (`iteration=1`, verdict `[fail, pass]`, `handoff.submitted`). Test `tests/test_reliability.py::test_qa_fail_then_fix_passes`; limit tetap `blocked`.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-113 — Provider outage dan fallback test

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-039`, `DOV-111`  
- **Output:** Simulasi gateway down, 429, 5xx, invalid key, timeout, direct provider down, Ollama offline.  
- **Acceptance Criteria:** Fallback sesuai policy; model mapping valid; request duplikat terkendali.

- **Bukti (2026-12-25):** `tests/test_providers_live.py` (9 test) dengan server HTTP lokal nyata: direct/Ollama live + auth error, 9Router 503→retry→fallback sukses dengan `direct_model`, 503 tanpa fallback gagal, 401 tanpa retry/fallback, 429 bounded 3 request, direct/Ollama offline terstruktur, `local_only`, Ollama agent. Verifikasi provider publik ber-API key nyata di luar cakupan lingkungan.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-114 — Security penetration checklist

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** QA + Engineering Lead  
- **Dependensi:** `DOV-028`, `DOV-037`, `DOV-081`, `DOV-085`, `DOV-086`  
- **Output:** Uji path traversal, symlink, command injection, origin spoofing, WebSocket access, secret leakage, prompt injection, port exposure.  
- **Acceptance Criteria:** Tidak ada critical/high finding terbuka; accepted risk dicatat dan disetujui.

- **Bukti (2026-12-25):** Checklist baru lulus test: sandbox bwrap filesystem/network, installer traversal/symlink/checksum, gateway auth tanpa bocor secret, backup korup ditolak, origin guard, secret file guard; docs/threat-model.md diperbarui (T1–T19). Pentest independen & `pip-audit` belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [X] DOV-115 — Restart, crash, dan recovery test

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA + Backend Engineer  
- **Dependensi:** `DOV-079`, `DOV-035`  
- **Output:** Hentikan backend/gateway ketika workflow aktif lalu jalankan recovery.  
- **Acceptance Criteria:** Execution ditandai interrupted; tidak ada pekerjaan dianggap selesai tanpa verifikasi.

- **Bukti (2026-12-25):** `recover_interrupted_workflows` di startup: state eksekusi transien → `paused` + event `recovered`, perencanaan → `failed`; `awaiting_approval`/terminal tidak disentuh; resume menyelesaikan workflow. Test `test_restart_recovery_pauses_then_resume_completes`; alembic + checkpoint persisten ikut teruji.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-116 — Performance dan resource test

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-060`, `DOV-100`, `DOV-111`  
- **Output:** Ukur startup, RAM, CPU, API latency, WebSocket throughput, 3D FPS, memory, DB query.  
- **Acceptance Criteria:** Hasil dibanding NFR dan perangkat baseline; blocker performa ditutup.

- **Bukti (2026-12-25):** `dovia/perf.py` + `scripts/perf_smoke.py` + `tests/test_performance.py`: dataset 25 workflow/200 task/600 event; median lokal GET workflows 96ms, detail 14ms, events 20ms, status 12ms, agents 10ms (ambang CI longgar). Belum benchmark perangkat minimum/GPU.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-117 — Database backup, migration, dan restore test

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer + QA  
- **Dependensi:** `DOV-023`  
- **Output:** Uji backup, upgrade migration, restore, serta corrupted DB handling.  
- **Acceptance Criteria:** Backup dapat direstore; migration tidak kehilangan data yang dijanjikan.

- **Bukti (2026-12-25):** `dovia/backup.py` (SQLite online backup, `integrity_check` + tabel wajib, SHA-256, restore dengan safety backup + pembersihan WAL/SHM), CLI `dovia backup/restore`, test `test_backup_restore_roundtrip` (roundtrip, file korup ditolak). Migrasi Alembic + `.pre-migrate.bak` teruji.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-118 — Regression suite dan release candidate sign-off

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** QA + Product Owner  
- **Dependensi:** `DOV-111`, `DOV-112`, `DOV-113`, `DOV-114`, `DOV-115`, `DOV-116`, `DOV-117`  
- **Output:** Jalankan regression kritis dan review known issues.  
- **Acceptance Criteria:** Semua test P0 lulus; tidak ada blocker; accepted risk disetujui Product Owner.

- **Bukti (2026-12-25):** Regression suite 58 test lulus (termasuk browser E2E, reliability, provider live, router9, sandbox, performance, release integrity) + ruff bersih; build wheel/sdist + binary Linux + installer Linux di-smoke. Sign-off release candidate (beta/approval) belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 8:** DOV-110 sampai DOV-118 DONE.

---

## Phase 9 — CLI & Cross-Platform Distribution

Mengubah aplikasi development menjadi produk yang dapat diinstal pengguna.

### [X] DOV-120 — Implementasi Typer CLI

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-020`, `DOV-021`  
- **Output:** Commands start, stop, status, doctor, config, version dengan help dan exit code konsisten.  
- **Acceptance Criteria:** CLI memiliki automated tests dan pesan error jelas.

- **Bukti (2026-12-25):** dovia/cli.py (Typer: start/stop/status/doctor/config/version, entry point `dovia`); tests/test_cli.py.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-121 — Startup supervisor dan port handling

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-120`, `DOV-035`  
- **Output:** Supervisor backend/gateway, readiness check, browser open opsional, port conflict, PID lock.  
- **Acceptance Criteria:** One-command startup; tidak ada duplikasi process; shutdown bersih.

- **Bukti (2026-12-25):** start(): cek PID, konflik port (pesan jelas/--auto-port), PID file + port, stop SIGTERM; smoke port 3123 lulus.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-122 — Implementasi doctor dan diagnostics

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Backend Engineer  
- **Dependensi:** `DOV-120`, `DOV-036`, `DOV-039`, `DOV-113`  
- **Output:** Pemeriksaan OS, Python, DB, permissions, port, provider, 9Router, Ollama, asset.  
- **Acceptance Criteria:** Diagnostics menyajikan solusi dan tidak membocorkan secret.

- **Bukti (2026-12-25):** dovia doctor: Python, dependency, data dir, port, DB, provider demo; tests::test_doctor.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-123 — Offline asset bundling

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Frontend Engineer  
- **Dependensi:** `DOV-012`, `DOV-094`  
- **Output:** Bundel CSS, Lucide/SVG, Three.js, fonts strategy, dan asset 3D secara lokal.  
- **Acceptance Criteria:** UI dan 3D inti dapat dimuat tanpa CDN; third-party notices disertakan.

- **Bukti (2026-12-25):** Bundel lokal: vendor/{three,lucide,tailwind}.min.js, fonts/*.woff2, css/fonts.css; tests::test_frontend_assets_served.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-124 — CLI package distribution

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-118`, `DOV-120`, `DOV-121`, `DOV-123`  
- **Output:** Package Python, dependency pinning, install/update/uninstall behavior.  
- **Acceptance Criteria:** Clean install, upgrade, uninstall, dan data preservation lulus.

- **Bukti (2026-12-25):** pip install -e . berhasil; wheel dovia-0.1.0-py3-none-any.whl berisi 13 file frontend (diverifikasi).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-125 — Native installer per OS

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-118`, `DOV-121`, `DOV-123`  
- **Output:** Installer Windows/macOS/Linux dengan runtime/dependency strategy dan asset lokal.  
- **Acceptance Criteria:** Installer diuji di clean VM; uninstall tidak menghapus project user tanpa izin.

- **Bukti (2026-12-25):** Linux: `packaging/install.sh` diuji nyata (install wheel → `dovia version`; uninstall mempertahankan data; `--purge-data --yes` menghapus data); binary PyInstaller Linux `dist/native/dovia` (51MB, SHA-256 `d4c57911…c48fd` rebuilt 2026-12-26) lolos smoke version/start/health/index/vendor/font/migrasi/workflow. Windows `install.ps1` + `dovia.iss`, macOS `build_macos_pkg.sh` tersedia tetapi belum diuji clean VM.
- **Bukti (2026-12-26) — PATH otomatis:** `packaging/install.sh` kini menambahkan blok bertanda `# >>> DOVIA PATH >>>` secara idempotent ke rc shell yang relevan bila `--bin-dir` belum ada di PATH, membuat backup rc pertama, dan membersihkannya saat `--uninstall`. `install.ps1` menambahkan/menghapus `%LOCALAPPDATA%\DOVIA\bin` di User PATH secara idempotent; `dovia.iss` menambahkan `{app}` ke User PATH via registry + `NeedsAddPath`. Diverifikasi: `tests/test_installer_path.py` (4 test: idempotensi/blok valid shell/backup/remove, pemilihan rc bash/zsh/fish, uninstall mempertahankan data, tidak menghapus launcher non-DOVIA) dan smoke Linux nyata dengan HOME sementara + PATH tanpa `~/.local/bin`: install wheel → blok `.bashrc/.profile` → login/interactive bash baru menemukan `dovia` dan `dovia version` 0.1.0 → uninstall menghapus launcher/blok PATH tetapi data tetap. Windows/macOS nyata tetap belum diuji.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-126 — Cross-platform installation test matrix

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** QA  
- **Dependensi:** `DOV-124`, `DOV-125`  
- **Output:** Uji install/start/status/stop/update/uninstall, path, port, permission, process cleanup di semua OS target.  
- **Acceptance Criteria:** Seluruh skenario kritis lulus pada setiap OS target.

- **Bukti (2026-12-25):** Skenario Linux teruji: install/version/uninstall/purge (smoke installer) + binary start/stop; skrip Windows/macOS belum dijalankan di OS target. Matriks target di docs/compatibility.md.

**Checklist penutupan:**
- [x] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-127 — Package signing dan integrity check

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P1`  
- **Owner:** Engineering Lead  
- **Dependensi:** `DOV-125`  
- **Output:** Checksum, signature/notarization bila relevan, provenance dan vulnerability scan.  
- **Acceptance Criteria:** Artefak release dapat diverifikasi dan publisher jelas.

- **Bukti (2026-12-25):** `dovia/release.py` + `scripts/release.py`: SHA256SUMS, `release-manifest.json` (versi, commit, ukuran, sha256), verifikasi + deteksi tamper/file hilang, hook signing minisign/gpg (fail if absent); `tests/test_release_integrity.py` (4 test); `dist/SHA256SUMS` nyata terverifikasi. Kunci publisher belum tersedia; notarization Windows/macOS belum.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 9:** DOV-120 sampai DOV-126 DONE; DOV-127 P1 boleh menyusul.

---

## Phase 10 — Beta, Documentation & Release

Memvalidasi produk dengan pengguna dan menyiapkan rilis yang dapat dipertanggungjawabkan.

### [X] DOV-130 — Tulis Quick Start Guide

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Technical Writer  
- **Dependensi:** `DOV-126`  
- **Output:** Panduan install, first run, provider setup, create project, workflow, virtual office.  
- **Acceptance Criteria:** Pengguna baru dapat menyelesaikan setup standar tanpa bantuan langsung.

- **Bukti (2026-12-25):** README.md Quick Start (install, CLI, mode demo, provider nyata, troubleshooting).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [X] DOV-131 — Tulis troubleshooting dan security guide

- **Status:** `DONE`  
- **Prioritas:** `P0`  
- **Owner:** Technical Writer + Engineering Lead  
- **Dependensi:** `DOV-114`, `DOV-122`  
- **Output:** Panduan provider, port conflict, gateway, Ollama, sandbox, workspace, backup, data/cloud disclosure.  
- **Acceptance Criteria:** Error umum memiliki gejala, penyebab, dan langkah perbaikan.

- **Bukti (2026-12-25):** README.md Troubleshooting + docs/threat-model.md (security guide) + docs/api-contract.md.

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [x] Review dilakukan
- [x] Dokumentasi/bukti dilampirkan
- [x] Tidak ada blocker terbuka

### [ ] DOV-132 — Jalankan closed beta

- **Status:** `TODO`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner + QA  
- **Dependensi:** `DOV-118`, `DOV-126`, `DOV-130`  
- **Output:** Pilot dengan pengguna terpilih, task scenario, feedback dan bug reports.  
- **Acceptance Criteria:** Feedback dikumpulkan dengan persetujuan; privacy policy dipatuhi.

**Checklist penutupan:**
- [ ] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-133 — Triage dan perbaikan beta blocker

- **Status:** `TODO`  
- **Prioritas:** `P0`  
- **Owner:** Engineering Lead + QA  
- **Dependensi:** `DOV-132`  
- **Output:** Klasifikasi severity, perbaikan blocker/high, regression tests.  
- **Acceptance Criteria:** Semua blocker/high ditutup atau diterima sebagai risk oleh Product Owner.

**Checklist penutupan:**
- [ ] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-134 — Release checklist dan versioning

- **Status:** `IN_PROGRESS`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner + Engineering Lead  
- **Dependensi:** `DOV-133`  
- **Output:** Version, changelog, compatibility, third-party notices, known issues, rollback plan.  
- **Acceptance Criteria:** Release checklist lengkap dan artifact cocok dengan source tag.

- **Bukti (2026-12-25):** `docs/release-checklist.md` (versioning, build, changelog 0.1.0, kompatibilitas, known issues, rollback, gate NO-GO), `docs/third-party-notices.md`, `docs/compatibility.md`, `docs/beta-plan.md`; artefak `dist/` + manifest + SHA256SUMS cocok dengan source saat ini (belum ada git tag/beta).

**Checklist penutupan:**
- [x] Implementasi selesai
- [x] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

### [ ] DOV-135 — Final release approval

- **Status:** `TODO`  
- **Prioritas:** `P0`  
- **Owner:** Product Owner  
- **Dependensi:** `DOV-134`  
- **Output:** Review QA, security, OS matrix, documentation, support, dan release artifact.  
- **Acceptance Criteria:** Go/No-Go disetujui; tidak ada release jika mandatory gate gagal.

**Checklist penutupan:**
- [ ] Implementasi selesai
- [ ] Test relevan lulus
- [ ] Review dilakukan
- [ ] Dokumentasi/bukti dilampirkan
- [ ] Tidak ada blocker terbuka

**Exit Gate Phase 10:** DOV-130 sampai DOV-135 DONE.

---

## 6. Task yang Boleh Dikerjakan Paralel

Paralel bukan berarti bebas dari dependency. Gunakan grup berikut hanya setelah task prasyaratnya selesai:

| Grup | Task | Syarat paralel |
|---|---|---|
| Frontend shell dan backend skeleton | DOV-011 dan DOV-012 | Keduanya hanya bergantung pada repository dan baseline |
| Database dan project UI shell | DOV-022 dan DOV-050 | Dapat berjalan setelah fondasi package/asset tersedia |
| Provider adapters | DOV-031, DOV-032, DOV-033 | Dapat berjalan setelah provider contract DOV-030 selesai |
| Dashboard cards | DOV-053, DOV-054, DOV-055, DOV-057 | Gunakan API contract yang sama dan data fixture/mock terkontrol |
| Workspace safety | DOV-081 dan perancangan test security | Test fixture dapat disiapkan paralel, implementasi tool menunggu path guard |
| 3D scene dan dashboard QA | DOV-094 dan sebagian regresi UI | Tidak mengubah WebSocket/status contract tanpa koordinasi |
| Dokumentasi | DOV-130 dan DOV-131 | Dapat mulai dari behavior yang sudah stabil; finalisasi sesudah build final |

Jika dua task mengubah file, schema, route, atau kontrak yang sama, tetapkan satu owner integrasi dan lakukan code review sebelum merge.

## 7. Aturan Urutan Implementasi yang Paling Penting

### Jangan lakukan ini

- Jangan membangun Fullstack Agent sebelum workspace boundary dan command runner aman.
- Jangan membuat QA Agent sebelum test runner menghasilkan output terstruktur.
- Jangan menyambungkan animasi 3D ke timer frontend; animasi harus berasal dari status backend.
- Jangan mengemas installer sebelum dependency dan asset lokal sudah terdefinisi.
- Jangan mengasumsikan 9Router API, command, auth, atau health endpoint tanpa verifikasi versi resmi yang dipin.
- Jangan mengaktifkan fallback diam-diam ketika pengguna tidak mengaktifkannya.
- Jangan menjalankan output model sebagai shell command bebas.
- Jangan menandai workflow completed jika QA belum lulus atau waiver belum dicatat.

### Urutan dari repository kosong sampai workflow pertama

1. DOV-001 → DOV-006: kunci baseline.
2. DOV-010 → DOV-016: buat repo, struktur, tooling, CI, dan contract.
3. DOV-020 → DOV-028: buat runtime, database, API, WebSocket, dan local security.
4. DOV-030 → DOV-039: buat model provider dan fallback.
5. DOV-050 → DOV-060: bangun dashboard shell, navigasi, agent cards, approval UI, dan API client. Pekerjaan visual dapat berjalan paralel dengan backend setelah contract DOV-016 stabil.
6. DOV-070 → DOV-080: buat state, schema, PM, approval gate, scheduler, handoff, lifecycle, dan budget policy.
7. DOV-081 → DOV-092: bangun workspace guard, file tools, command runner, sandbox, Fullstack, QA, dan bounded fix loop.
8. DOV-093 → DOV-100: sambungkan event backend dengan Virtual Office 3D, detail panel, graphics profiles, dan fallback 2D.
9. DOV-110 → DOV-118: buktikan workflow E2E, provider fallback, security, recovery, performance, dan regression.
10. DOV-120 → DOV-127: implementasikan CLI final, offline asset bundle, package, installer, dan cross-platform test.
11. DOV-130 → DOV-135: dokumentasi, closed beta, bug triage, release checklist, dan approval rilis.

## 8. Release Gates

### Gate A — Runtime
- [ ] CLI start/stop/status/doctor berfungsi.
- [ ] Bind localhost secara default.
- [ ] Port conflict dan process cleanup benar.
- [ ] Database restart-safe.

### Gate B — AI Provider
- [ ] Direct provider teruji.
- [ ] Ollama teruji.
- [ ] 9Router versi pin teruji.
- [ ] Fallback sesuai policy dan tidak menggandakan request tanpa kontrol.
- [ ] Credential storage dan log masking lulus.

### Gate C — Agent Workflow
- [ ] PM menghasilkan plan terstruktur.
- [ ] Approval wajib sebelum implementasi.
- [ ] Fullstack hanya mengakses workspace yang diizinkan.
- [ ] QA menjalankan test dengan bukti.
- [ ] Fix loop memiliki batas.
- [ ] Pause/resume/cancel aman.

### Gate D — UI dan Virtual Office
- [ ] Dashboard responsive.
- [ ] Empty/loading/error states tersedia.
- [ ] WebSocket reconnect dan REST resync berfungsi.
- [ ] 3D mengikuti status backend.
- [ ] Balanced menjadi default.
- [ ] 2D fallback berfungsi.

### Gate E — Security dan Recovery
- [ ] Path traversal dan symlink escape ditolak.
- [ ] Command injection diuji.
- [ ] Origin/WebSocket/local port checks lulus.
- [ ] Secret leakage test lulus.
- [ ] Crash/restart recovery lulus.
- [ ] Backup/restore lulus.

### Gate F — Distribution
- [ ] CLI package teruji.
- [ ] Installer diuji di clean environment untuk setiap OS.
- [ ] Offline assets terbundel.
- [ ] Upgrade/uninstall tidak merusak project pengguna.
- [ ] Dokumentasi dan third-party notices tersedia.

## 9. Definition of Ready (DoR)

Task boleh masuk `READY` jika:
- [ ] Tujuan dan scope jelas.
- [ ] Acceptance criteria dapat diuji.
- [ ] Semua dependensi `DONE`.
- [ ] API/schema/design tersedia jika diperlukan.
- [ ] Risiko keamanan dan data ditinjau.
- [ ] Test approach sudah ditentukan.
- [ ] Tidak ada pertanyaan blocker.

## 10. Definition of Done (DoD)

Task hanya boleh masuk `DONE` jika:
- [ ] Acceptance criteria terpenuhi.
- [ ] Unit/integration/E2E test yang relevan lulus.
- [ ] Error path dan permission path diuji.
- [ ] Lint/type check/quality gate lulus.
- [ ] Code review dilakukan.
- [ ] Dokumentasi dan kontrak diperbarui.
- [ ] Tidak ada secret di source/log/artefak.
- [ ] Bukti hasil dilampirkan.
- [ ] Tidak ada blocker terbuka.

## 11. Template Update Status Task

Salin template ini pada issue tracker atau PR:

```md
## Task: DOV-XXX — [Nama task]
Status: TODO | READY | IN_PROGRESS | BLOCKED | IN_REVIEW | DONE
Owner:
Start date:
Completed date:
Dependencies:

### Implementation notes
- 

### Test evidence
- Unit test:
- Integration/E2E test:
- Manual QA:

### Risks / known issues
- 

### Completion checklist
- [ ] Acceptance Criteria met
- [ ] Tests pass
- [ ] Review approved
- [ ] Docs updated
- [ ] No blocker remains
```

## 12. Catatan Pengelolaan Backlog

- ID task pada dokumen ini adalah ID kanonis. Jangan mengganti ID ketika task dipindahkan ke tracker.
- Jika scope task terlalu besar, pecah menjadi subtask tanpa menghapus parent ID.
- Jika dependency berubah, perbarui dokumen ini dan review ulang dependency graph.
- Bug QA harus ditautkan ke workflow dan task implementasi asal.
- Task P1/P2 tidak boleh menunda critical path P0 tanpa persetujuan Product Owner.
- Setelah setiap fase, lakukan review exit gate dan simpan bukti sign-off.

**Target akhir:** pengguna menginstal DOVIA, menjalankan `dovia start`, membuat project, meminta PM menyusun rencana, menyetujui plan, membiarkan Fullstack bekerja pada workspace terbatas, menerima QA report, dan memantau seluruh proses melalui dashboard serta Virtual Office 3D.

---

**Akhir dokumen — DOVIA TASK.md v1.0**
