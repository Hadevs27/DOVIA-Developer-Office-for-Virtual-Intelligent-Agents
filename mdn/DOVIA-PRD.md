# DOVIA — Product Requirements Document (PRD)

**Nama Produk:** DOVIA  
**Kepanjangan:** **Developer Office for Virtual Intelligent Agents**  
**Kategori:** Local-first AI Software Development Office  
**Dokumen:** Product Requirements Document (PRD)  
**Versi:** 1.0  
**Status:** Baseline kebutuhan produk untuk desain dan implementasi MVP  
**Tanggal:** 25 Desember 2026  
**Target Platform:** Windows, macOS, dan Linux  
**Bahasa UI awal:** Bahasa Indonesia dan/atau Inggris, dapat dikonfigurasi

---

# Daftar Isi

1. Ringkasan Eksekutif
2. Latar Belakang dan Masalah
3. Visi, Misi, dan Prinsip Produk
4. Tujuan, Non-Tujuan, dan Metrik Keberhasilan
5. Target Pengguna dan Persona
6. Konsep Produk dan Pengalaman Office
7. Ruang Lingkup dan Prioritas Rilis
8. Keputusan Produk dan Technology Baseline
9. Arsitektur Sistem
10. Peran dan Kontrak Tiga AI Agent
11. Information Architecture dan Menu Aplikasi
12. Functional Requirements
13. System Flow
14. User Flow
15. App Flow dan Navigasi Layar
16. Workflow State Machine dan Business Rules
17. Virtual Office 3D Requirements
18. AI Provider, 9Router, dan Local AI
19. Project Workspace, File Tools, dan Git
20. Data Model
21. API dan WebSocket Contract
22. CLI, Runtime, Instalasi, dan Distribusi
23. UX/UI Requirements
24. Non-Functional Requirements
25. Security, Privacy, dan Safety Controls
26. Error Handling, Recovery, dan Observability
27. Acceptance Criteria dan Test Strategy
28. Roadmap Implementasi
29. Risiko dan Mitigasi
30. Open Questions
31. Definition of Ready dan Definition of Done
32. Glossary
33. Ringkasan Baseline MVP

---

# 1. Ringkasan Eksekutif

DOVIA (**Developer Office for Virtual Intelligent Agents**) adalah aplikasi lokal yang menghadirkan pengalaman kantor software development virtual. Di dalam kantor tersebut, tiga AI Agent bekerja sebagai satu tim pengembangan software:

1. **PM Agent — Project Manager:** memahami permintaan pengguna, merumuskan kebutuhan, membuat spesifikasi, membagi pekerjaan, menyusun prioritas, serta mengoordinasikan proses.
2. **Fullstack Agent — Fullstack Developer:** membaca dan mengubah source code di workspace yang diizinkan, membangun fitur frontend dan backend, serta memperbaiki masalah implementasi.
3. **QA Agent — Quality Assurance:** meninjau hasil implementasi, menyusun dan menjalankan pengujian yang diizinkan, melaporkan bug, dan memberikan verdict berdasarkan bukti pengujian.

DOVIA berjalan di komputer pengguna. Pengguna menginstal aplikasi melalui package CLI atau installer, kemudian menjalankan perintah seperti:

```bash
dovia start
```

DOVIA menyalakan runtime lokal dan menyediakan dashboard melalui browser, secara default di:

```text
http://127.0.0.1:3000
```

Salah satu identitas utama DOVIA adalah **Virtual Office 3D**. Pengguna melihat tiga karakter di kantor virtual bergaya low-poly/isometric. Animasi karakter merepresentasikan status kerja aktual dari backend. Contohnya, PM sedang menyusun rencana, Fullstack sedang coding, atau QA sedang menjalankan testing. Visual 3D merupakan cara tambahan untuk memahami aktivitas. Semua fungsi penting tetap dapat diakses melalui dashboard 2D.

DOVIA menggunakan pendekatan **local-first dan hybrid AI**. Database, konfigurasi, log, dan metadata proyek disimpan lokal. Model AI dapat diakses melalui:

- 9Router sebagai gateway opsional yang dikelola oleh DOVIA.
- Direct provider API, misalnya provider cloud yang kompatibel dan telah diintegrasikan.
- Ollama atau endpoint local model yang didukung.

Keputusan inti produk adalah kontrol pengguna. PM harus menghasilkan rencana yang dapat ditinjau. Pengguna menyetujui rencana sebelum implementasi. Fullstack bekerja di workspace terbatas. QA memverifikasi hasil berdasarkan acceptance criteria. Jika QA gagal, temuan dikirim kembali ke Fullstack dengan batas iterasi yang dapat dikonfigurasi. DOVIA tidak boleh menyatakan pekerjaan lulus tanpa bukti QA.

**Janji nilai DOVIA:** satu kantor virtual lokal untuk mengatur, mengawasi, dan mengendalikan tiga AI Agent dalam proses pengembangan software dari rencana hingga pengujian.

# 2. Latar Belakang dan Masalah

## 2.1 Latar belakang

Developer menggunakan berbagai alat untuk merancang fitur, meminta bantuan coding, memeriksa perubahan, menjalankan test, dan mencatat bug. Ketika beberapa AI digunakan untuk peran berbeda, koordinasi dan pemeliharaan konteks sering harus dilakukan secara manual.

DOVIA menyatukan peran-peran tersebut ke dalam satu lingkungan kerja. Produk tidak berusaha menggantikan developer atau IDE yang sudah digunakan. DOVIA menyediakan lapisan koordinasi, eksekusi yang terkontrol, dan visibilitas aktivitas AI.

## 2.2 Masalah pengguna

- Konteks proyek tersebar di chat, file, issue, terminal, dan tools yang berbeda.
- Developer harus memecah kebutuhan menjadi task dan meneruskan konteks secara manual.
- Sulit mengetahui AI Agent mana yang sedang mengerjakan sesuatu, apa hasilnya, dan mengapa proses berhenti.
- Hasil coding terkadang dianggap selesai sebelum diuji terhadap acceptance criteria.
- Temuan QA dapat terpisah dari task dan perubahan source code yang relevan.
- Pemilihan model AI dan konfigurasi API tersebar di beberapa tempat.
- Pengguna membutuhkan kendali atas folder, command, credential, dan tindakan yang boleh dilakukan AI.
- Pengguna membutuhkan indikasi visual yang mudah dipahami tentang aktivitas agent tanpa harus membaca semua log.

## 2.3 Peluang

DOVIA dapat menyediakan satu alur kerja yang menghubungkan requirement, planning, coding, testing, bug fixing, approval, dan monitoring. Konsep office memberi representasi visual yang mudah dipahami: setiap agent memiliki peran, meja kerja, aktivitas, dan status yang terhubung dengan state sistem.

# 3. Visi, Misi, dan Prinsip Produk

## 3.1 Visi

Menjadi lingkungan kerja lokal bagi developer untuk mengoordinasikan AI Agent dalam proses pengembangan software yang transparan, terukur, dan tetap berada di bawah kendali manusia.

## 3.2 Misi

- Menyatukan tiga peran AI utama dalam satu workflow yang dapat ditelusuri.
- Mengurangi koordinasi manual dari requirement sampai QA.
- Menyediakan kontrol dan transparansi atas aktivitas AI.
- Memberikan pengalaman office virtual yang informatif tanpa mengorbankan performa.
- Memberi fleksibilitas penggunaan cloud AI maupun local AI.

## 3.3 Prinsip produk

1. **Office-first experience:** navigasi, istilah, dan visual produk konsisten dengan konsep kantor software development.
2. **Human-in-the-loop:** pengguna tetap mengambil keputusan penting.
3. **Three-role discipline:** hanya ada tiga role agent, yaitu PM, Fullstack, dan QA. Orchestrator bukan agent atau role keempat.
4. **Traceability:** setiap rencana, task, perubahan, test, approval, dan hasil dapat ditelusuri.
5. **Local-first privacy:** data proyek disimpan lokal dan pengiriman data ke cloud harus melalui konfigurasi provider yang disadari pengguna.
6. **Permission by design:** agent hanya dapat memakai tool, folder, dan command yang diizinkan.
7. **Recoverability:** workflow dapat dipause, dipulihkan, atau dibatalkan dengan status yang jelas.
8. **Progressive disclosure:** dashboard menampilkan informasi penting lebih dahulu; detail teknis tersedia saat dibutuhkan.
9. **3D is informative, not mandatory:** kantor virtual 3D memperkaya pemantauan, tetapi bukan satu-satunya cara mengakses fitur.
10. **Provider independence:** agent tidak bergantung langsung pada satu provider atau satu gateway.

# 4. Tujuan, Non-Tujuan, dan Metrik Keberhasilan

## 4.1 Tujuan produk

- Pengguna dapat menjalankan DOVIA secara lokal melalui CLI.
- Pengguna dapat membuat atau membuka proyek lokal.
- PM dapat menghasilkan requirement, acceptance criteria, dan task terstruktur.
- Pengguna dapat meninjau dan menyetujui rencana sebelum coding.
- Fullstack dapat mengimplementasikan task di dalam workspace yang diizinkan.
- QA dapat menguji hasil implementasi dan mengirim temuan kembali ke Fullstack.
- Pengguna dapat melihat seluruh proses melalui dashboard, task board, activity monitor, dan Virtual Office 3D.
- Pengguna dapat mengatur provider dan model untuk setiap agent.
- Pengguna dapat melihat riwayat workflow serta bukti hasilnya.

## 4.2 Non-tujuan MVP

- Menggantikan IDE seperti VS Code.
- Menjadi layanan SaaS multi-tenant.
- Menjalankan agent tanpa batas iterasi, waktu, atau biaya.
- Menjalankan deployment production secara otomatis.
- Menyediakan kolaborasi multiplayer di kantor virtual.
- Menambah agent keempat atau role spesialis lain pada MVP.
- Mengelola credential production atau secret deployment.
- Memberikan akses default ke seluruh filesystem komputer.
- Menyediakan editor kode penuh atau terminal bebas di dalam dashboard.

## 4.3 North Star Metric

**Jumlah workflow pengembangan yang selesai dan memiliki hasil QA terverifikasi per proyek dalam periode tertentu.**

Workflow dianggap terverifikasi jika seluruh task wajib selesai, QA memiliki verdict yang valid, bukti test tersimpan, dan tidak ada blocker terbuka.

## 4.4 KPI awal

| KPI | Definisi | Target validasi awal |
|---|---|---:|
| Workflow completion rate | Workflow selesai / workflow dimulai | ≥ 70% pada pilot |
| First-pass QA rate | Workflow lulus pada siklus QA pertama | Diukur sebagai baseline |
| Agent execution failure | Eksekusi agent error / seluruh eksekusi | < 5% setelah stabilisasi |
| Startup success rate | Startup CLI berhasil pada environment yang didukung | ≥ 99% pada beta stabil |
| Recovery success rate | Workflow yang dapat dipulihkan / workflow interrupted yang layak dipulihkan | ≥ 80% |
| UI response time | Request lokal non-AI p95 | < 200 ms pada perangkat baseline |
| 3D frame rate | FPS Virtual Office mode Balanced | Target 30 FPS pada perangkat baseline |
| User approval clarity | Pengguna dapat memahami aksi sebelum menyetujui | Validasi melalui usability test |

Angka di atas merupakan sasaran pengujian, bukan klaim performa produk saat ini.

# 5. Target Pengguna dan Persona

## 5.1 Solo Developer

- Mengembangkan aplikasi sendiri atau dalam tim kecil.
- Ingin AI membantu memecah pekerjaan, menulis kode, dan menguji hasil.
- Tetap ingin memeriksa perubahan dan mengendalikan akses file.

**Kebutuhan utama:** project workspace, approval, code diff, QA report, provider settings, dan activity history.

## 5.2 Technical Lead

- Meninjau pendekatan teknis dan kualitas implementasi.
- Memerlukan traceability atas requirement, task, dan perubahan.
- Ingin mendelegasikan pekerjaan rutin kepada AI dengan kontrol yang cukup.

**Kebutuhan utama:** task board, workflow history, approval, Git review, dan test report.

## 5.3 AI Developer / Experimenter

- Mencoba berbagai model dan provider.
- Mengatur model berbeda untuk PM, Fullstack, dan QA.
- Menggunakan local model atau gateway untuk kebutuhan privasi dan biaya.

**Kebutuhan utama:** provider configuration, model selector, connection test, fallback, token usage, dan diagnostics.

# 6. Konsep Produk dan Pengalaman Office

## 6.1 Makna nama

**DOVIA** adalah singkatan dari **Developer Office for Virtual Intelligent Agents**.

Nama ini menggambarkan kantor virtual khusus pengembangan software yang dihuni oleh tiga AI Agent. DOVIA adalah nama produk. Istilah “AI Orchestra” dapat tetap digunakan sebagai istilah internal untuk pendekatan koordinasi agent, tetapi bukan nama brand utama.

## 6.2 Konsep kantor virtual

Virtual Office merepresentasikan kantor pengembangan software yang memiliki tiga area kerja utama:

- **PM Desk / Planning Area:** tempat PM menyusun requirement, task, dan rencana.
- **Development Desk:** tempat Fullstack mengerjakan source code.
- **QA Lab:** tempat QA menjalankan testing dan memeriksa hasil.

Area tambahan dapat ditampilkan sebagai elemen dekoratif atau navigasi pada versi berikutnya:

- **Meeting Room:** menampilkan handoff atau koordinasi antaragent.
- **Project Board:** menampilkan task yang sedang berjalan.
- **Archive / Records Area:** shortcut ke workflow history dan report.

Area tambahan tersebut tidak menambah role agent.

## 6.3 Pengalaman office

Pengguna membuka DOVIA dan melihat kantor virtual dari sudut pandang isometric. Tiga karakter terlihat di workstation masing-masing. Ketika status backend berubah, visual agent ikut berubah.

Contoh:
- PM berstatus `planning`: karakter membaca dokumen atau menulis di papan.
- Fullstack berstatus `coding`: karakter mengetik di komputer.
- QA berstatus `testing`: karakter memeriksa layar atau checklist.
- Agent berstatus `waiting_approval`: tampil indikator menunggu keputusan pengguna.
- Agent berstatus `error`: tampil indikator perhatian dengan pesan yang dapat dibuka.
- Agent berstatus `success`: tampil animasi sukses singkat.

Visual harus menggunakan status aktual backend, bukan animasi acak yang memberi kesan seolah pekerjaan sedang berjalan padahal agent idle.

# 7. Ruang Lingkup dan Prioritas Rilis

## 7.1 MVP — P0

1. CLI dan local runtime. ✅
2. Backend FastAPI dan frontend HTML/CSS/Vanilla JavaScript. ✅
3. Database SQLite. ✅
4. Project creation dan workspace selection. ✅
5. Tiga agent PM, Fullstack, QA. ✅
6. LangGraph orchestration dasar. ✅
7. Approval gate untuk rencana PM. ✅
8. Fullstack file tools dengan batas workspace. — (Phase 6: DOV-081 s.d. DOV-092)
9. QA test runner dan bug report. — (Phase 6: DOV-088 s.d. DOV-092)
10. Bounded QA fix loop. — (Phase 6: DOV-089 s.d. DOV-092)
11. Provider manager dengan 9Router managed optional, direct provider, dan Ollama. — (Phase 3: DOV-030 s.d. DOV-040)
12. Dashboard dan agent status. ⚡ **Sedang dikembangkan** (Phase 4: DOV-050 s.d. DOV-060 — Integrasi UI ke API + WebSocket)
13. Virtual Office 3D low-poly/isometric. — (Phase 7: DOV-094 s.d. DOV-100 — Menyiapkan Three.js scene setelah event backend stabil)
14. WebSocket event stream. — (Phase 4: DOV-059 — Koneksi frontend ke `/ws/events`, resume/reconnect)
15. Settings dasar dan diagnostics. — (Phase 4: DOV-060 — Uji empty/loading/error state, graphics quality, data retention)

## 7.2 Setelah MVP — P1

- Task Board lengkap.
- Activity Monitor dan filter log.
- Code Workspace dan diff viewer.
- QA & Testing dashboard lebih lengkap.
- Usage/cost monitor.
- Workflow pause/resume/replay.
- Installer lintas OS yang lebih matang.
- Backup dan data retention controls.

## 7.3 Pengembangan lanjutan — P2

- Git branch, commit, rollback, dan pull request workflow dengan approval.
- Project knowledge/memory yang dapat dikelola pengguna.
- Advanced sandbox policy.
- Office layout customization.
- Karakter dan asset 3D tambahan.
- Plugin/tool integrations.
- Workflow templates.

# 8. Keputusan Produk dan Technology Baseline

| Area | Baseline | Catatan |
|---|---|---|
| Brand | DOVIA | Developer Office for Virtual Intelligent Agents |
| Deployment | Local-first | Berjalan di komputer pengguna |
| OS | Windows, macOS, Linux | Perlu build/test per platform |
| Frontend | HTML, CSS, Vanilla JavaScript | Tanpa React/Next pada baseline |
| Backend | Python + FastAPI | API dan WebSocket |
| AI orchestration | LangGraph | State graph, checkpoint, handoff |
| CLI | Python Typer | `dovia start`, `stop`, `status`, `doctor` |
| Server | Uvicorn | Local ASGI server |
| Database | SQLite + SQLAlchemy | Data metadata lokal |
| Realtime | WebSocket | Agent and workflow events |
| 3D | Three.js | Isometric low-poly office |
| 3D assets | Primitive geometry / GLB | Asset ringan |
| Gateway | 9Router | Managed integration, optional |
| Direct AI | Provider API | Fallback jika dikonfigurasi |
| Local AI | Ollama | Local model runtime |
| Code execution | Restricted subprocess / sandbox | Workspace dan command allowlist |
| Default UI port | 3000 | Dapat berubah jika port terpakai |
| 9Router default port | 20128 | Harus dapat dikonfigurasi dan diverifikasi |

### 8.1 Asumsi teknis

- Python minimum untuk pengembangan awal: 3.11+.
- Node.js diperlukan untuk instalasi/menjalankan 9Router yang dikelola jika versi 9Router yang dipakai mensyaratkannya. DOVIA harus memeriksa prasyarat dan versi yang kompatibel.
- Three.js harus dibundel secara lokal pada paket produksi/offline. Penggunaan CDN hanya boleh untuk prototipe development.
- Pengguna menyediakan API key cloud sendiri.
- Nama model dan kemampuan model harus divalidasi sebelum workflow berjalan.
- Semua port dan alamat layanan dapat dikonfigurasi.

# 9. Arsitektur Sistem

## 9.1 Lapisan sistem

1. **Presentation Layer:** dashboard, project UI, task board, agent panel, provider settings, Virtual Office 3D.
2. **API Layer:** FastAPI, REST endpoints, WebSocket, validation, local session/token management.
3. **Application Layer:** project service, task service, approval service, provider service, usage service.
4. **Orchestration Layer:** LangGraph graph, workflow state, node execution, retry policy, checkpoint, approval gate.
5. **Agent Layer:** PM, Fullstack, QA beserta system prompt, model selection, tool permissions, input/output schemas.
6. **Provider Layer:** 9Router adapter, direct provider adapters, Ollama adapter, provider health and fallback manager.
7. **Tool/Execution Layer:** workspace file tools, command runner, test runner, Git adapter.
8. **Persistence Layer:** SQLite, artifact storage, logs, project files.

## 9.2 System architecture diagram

```mermaid
flowchart TB
    USER[Developer / User] --> CLI[DOVIA CLI]
    CLI --> RUNTIME[Local Runtime Supervisor]
    USER --> BROWSER[Local Browser]
    BROWSER <-->|REST + WebSocket| API[FastAPI Backend]
    RUNTIME --> API

    API --> ORCH[LangGraph Orchestrator]
    ORCH --> PM[PM Agent]
    ORCH --> FS[Fullstack Agent]
    ORCH --> QA[QA Agent]

    PM --> LLM[LLM Provider Manager]
    FS --> LLM
    QA --> LLM

    LLM --> ROUTER[Managed 9Router]
    LLM --> DIRECT[Direct Provider APIs]
    LLM --> OLLAMA[Ollama / Local Model]

    FS --> TOOLS[Workspace Tool Layer]
    QA --> TOOLS
    TOOLS --> PROJECT[Project Workspace]
    TOOLS --> RUNNER[Restricted Command / Test Runner]

    API --> DB[(SQLite)]
    API --> ARTIFACTS[(Artifacts and Logs)]
    API --> WS[WebSocket Event Manager]
    WS --> BROWSER
```

## 9.3 Prinsip arsitektur

- Agent tidak berkomunikasi langsung dengan browser.
- Orchestrator menjadi sumber kebenaran workflow state.
- Provider manager menjadi satu jalur standar untuk semua model.
- Tool layer menegakkan izin workspace dan command.
- Database menyimpan state penting sebelum event disiarkan ke UI.
- Virtual Office mengonsumsi event backend; ia tidak menentukan status workflow.
- Service 9Router dikelola oleh process supervisor dan dapat dinonaktifkan.

# 10. Peran dan Kontrak Tiga AI Agent

## 10.1 PM Agent

**Tujuan:** mengubah permintaan pengguna menjadi rencana software yang dapat ditinjau dan diimplementasikan.

**Tanggung jawab:**
- Memahami tujuan dan konteks project.
- Mengidentifikasi kebutuhan, constraint, asumsi, dan risiko.
- Menyusun requirement dan acceptance criteria.
- Membuat task, prioritas, estimasi kompleksitas, dan dependency.
- Menentukan urutan pengerjaan.
- Mengirim task terverifikasi ke Fullstack setelah approval.
- Meninjau ringkasan hasil QA dan membuat final summary.

**Batasan:**
- Tidak mengubah source code.
- Tidak menandai QA pass tanpa report.
- Tidak mengubah scope yang telah disetujui tanpa mencatat revisi dan meminta approval yang sesuai.

**Output minimum:** project brief, requirement, user stories bila relevan, task list, dependencies, acceptance criteria, risk list, dan approval request.

## 10.2 Fullstack Agent

**Tujuan:** mengimplementasikan task yang disetujui dalam workspace yang dipilih.

**Tanggung jawab:**
- Membaca file relevan.
- Menganalisis struktur proyek.
- Membuat atau mengubah frontend, backend, database, dan API.
- Menjalankan lint/build/test command yang diizinkan.
- Menyimpan patch/diff dan implementation summary.
- Memperbaiki bug berdasarkan report QA.

**Batasan:**
- Akses file terbatas pada workspace yang diizinkan.
- Tidak dapat membaca secret atau file di luar izin.
- Tidak boleh menjalankan command di luar allowlist tanpa approval.
- Tidak boleh push, deploy, merge, atau melakukan tindakan destructive tanpa approval eksplisit.
- Tidak boleh menandai task selesai tanpa handoff yang dapat diverifikasi.

**Output minimum:** implementation summary, changed files, diff/patch, command results, known limitations, dan QA handoff.

## 10.3 QA Agent

**Tujuan:** memverifikasi hasil implementasi terhadap acceptance criteria.

**Tanggung jawab:**
- Meninjau requirement dan acceptance criteria.
- Membuat test plan.
- Menjalankan test command yang diizinkan.
- Memeriksa hasil test dan bukti.
- Mengklasifikasikan bug berdasarkan severity.
- Menghasilkan verdict Pass, Fail, atau Blocked.
- Mengirim temuan terstruktur ke Fullstack melalui orchestrator.

**Batasan:**
- QA standar tidak mengubah source code.
- Tidak dapat mengubah acceptance criteria agar test tampak lulus.
- Tidak boleh memberikan Pass tanpa bukti yang memadai.
- Tidak boleh menjalankan test command yang tidak diizinkan.

**Output minimum:** test plan, test results, verdict, bug reports, evidence references, dan recommendation.

## 10.4 Kontrak handoff

Setiap handoff minimal memuat:

```json
{
  "workflow_id": "...",
  "project_id": "...",
  "task_id": "...",
  "from_agent": "pm|fullstack|qa",
  "to_agent": "pm|fullstack|qa",
  "objective": "...",
  "context_summary": "...",
  "acceptance_criteria": [],
  "artifacts": [],
  "constraints": [],
  "status": "submitted",
  "created_at": "ISO-8601"
}
```

Kontrak ini harus divalidasi dengan Pydantic sebelum disimpan atau diteruskan.

# 11. Information Architecture dan Menu Aplikasi

## 11.1 Navigasi utama

| Kelompok | Menu | Fungsi | Prioritas |
|---|---|---|---|
| Office Overview | Dashboard | Ringkasan kantor, proyek, task, agent, workflow | P0 |
| Office Overview | Virtual Office | Dunia 3D tempat tiga agent bekerja | P0 |
| Workspace | Projects | Membuat/membuka dan mengelola proyek | P0 |
| Workspace | Task Board | Memantau task berdasarkan status | P1 |
| Team Management | AI Agents | Konfigurasi PM, Fullstack, QA | P0 |
| Team Management | Orchestration | Mengatur workflow, approval, retry, history | P0 |
| Team Management | Activity Monitor | Log, event, komunikasi, error | P1 |
| Development | Code Workspace | File tree, diff, hasil implementasi | P1 |
| Development | QA & Testing | Test plan, result, bug report | P1 |
| Development | Git & Version Control | Branch, commit, diff, rollback | P2 |
| System | AI Providers & Models | 9Router, direct APIs, Ollama, model | P0 |
| System | Settings | Workspace, runtime, graphics, data, preferences | P1 |

## 11.2 Struktur sidebar

```text
DOVIA
├── OFFICE
│   ├── Dashboard
│   └── Virtual Office
│
├── WORKSPACE
│   ├── Projects
│   └── Task Board
│
├── TEAM
│   ├── AI Agents
│   ├── Orchestration
│   └── Activity Monitor
│
├── DEVELOPMENT
│   ├── Code Workspace
│   ├── QA & Testing
│   └── Git & Version Control
│
└── SYSTEM
    ├── AI Providers & Models
    └── Settings
```

## 11.3 Global layout

- **Sidebar kiri:** identitas DOVIA, menu, project switcher, dan status runtime.
- **Header:** project aktif, status workflow, tombol New Task, notification center.
- **Main content:** halaman menu aktif.
- **Agent strip:** ringkasan status PM, Fullstack, QA.
- **Notification center:** approval, warning, task selesai, dan error.

# 12. Functional Requirements

Prioritas: P0 = wajib MVP; P1 = setelah alur inti stabil; P2 = lanjutan.

## FR-001 — CLI dan Local Runtime (P0)

**Deskripsi:** pengguna mengontrol aplikasi dari terminal.

**Command awal:**

```bash
dovia start
dovia stop
dovia status
dovia doctor
dovia config
dovia version
```

**Kebutuhan:**
- `dovia start` menjalankan backend, menyiapkan service yang dikonfigurasi, dan menampilkan URL UI.
- `dovia stop` menghentikan service yang dimulai oleh DOVIA dengan aman.
- `dovia status` menampilkan backend, port, database, provider/gateway, dan proses aktif.
- `dovia doctor` memeriksa runtime, dependency, path data, port, dan konfigurasi provider.
- Port 3000 menjadi default. Jika terpakai, DOVIA mencari port alternatif atau meminta pilihan pengguna.
- Backend bind ke `127.0.0.1` secara default.
- Runtime tidak boleh mematikan proses 9Router yang dimulai secara manual oleh pengguna.
- Log startup dan shutdown tersedia.

**Acceptance criteria:** startup dan shutdown berhasil pada OS yang didukung; konflik port ditangani; data tidak rusak ketika server dihentikan.

## FR-002 — Dashboard (P0)

**Komponen:**
- Ringkasan proyek aktif.
- Workflow berjalan, selesai, blocked, failed.
- Status tiga agent.
- Task yang menunggu approval.
- Aktivitas terbaru.
- Token dan cost usage jika provider menyediakan datanya.
- Shortcut New Project, New Task, Virtual Office, dan Provider Settings.

**Acceptance criteria:** dashboard mengambil data dari API, mendukung empty/loading/error state, dan memperbarui status tanpa reload penuh.

## FR-003 — Projects dan Workspace (P0)

**Kebutuhan:**
- Create project: nama, deskripsi, workspace path, stack, dan project instructions.
- Open existing folder/repository.
- Validasi path dan permission.
- Project selector.
- Project-specific rules, allowed paths, dan allowed commands.
- Informasi project dan workflow history.
- Tidak mengunggah seluruh repository ke cloud secara otomatis.

**Acceptance criteria:** pengguna dapat membuat dan membuka proyek; path traversal dicegah; agent hanya mengakses workspace yang diizinkan.

## FR-004 — AI Agents (P0)

**Kebutuhan:**
- Tiga role tetap: PM, Fullstack, QA.
- Konfigurasi provider dan model per agent.
- System prompt editor dengan reset-to-default.
- Pengaturan parameter model yang didukung.
- Pengaturan tool permission per agent.
- Test connection/model.
- Status Idle, Working, Thinking, Waiting Approval, Error, Disabled.
- Perubahan konfigurasi memiliki audit record.

**Acceptance criteria:** agent tidak dijalankan jika konfigurasi tidak valid; tool yang tidak diizinkan tidak dapat dipanggil.

## FR-005 — Orchestration (P0)

**Kebutuhan:**
- Workflow dimulai dari prompt pengguna.
- PM menghasilkan plan terstruktur.
- Pengguna dapat approve/revise/reject.
- Fullstack hanya berjalan setelah plan disetujui.
- QA menerima code handoff dan acceptance criteria.
- QA fail menghasilkan bug report dan fix cycle.
- Retry dan QA fix cycle memiliki batas konfigurasi.
- Support pause, resume, cancel, retry.
- Checkpoint pada transisi penting.
- Seluruh transisi disimpan dan dapat ditelusuri.

**Acceptance criteria:** tidak ada implementasi sebelum approval; QA tidak dapat dilewati tanpa policy waiver eksplisit; batas iterasi bekerja; workflow dapat dipulihkan.

## FR-006 — Virtual Office 3D (P0)

**Kebutuhan:**
- Satu karakter untuk PM, Fullstack, dan QA.
- Area kantor: PM Desk, Development Desk, QA Lab.
- Interaksi memilih karakter untuk membuka detail.
- Animasi berdasarkan status backend.
- Reset camera/view.
- Mode Performance, Balanced, Quality. Balanced adalah default.
- Fallback 2D jika WebGL tidak tersedia.
- Reduced-motion preference dihormati.

**Status ke animasi:**

| Status | Visual |
|---|---|
| idle | Karakter duduk/berdiri santai |
| thinking | Indikator berpikir dan gerak ringan |
| planning | Membaca dokumen atau menulis di board |
| coding | Mengetik di workstation |
| testing | Memeriksa layar atau checklist |
| fixing | Mengetik dengan indikator bug fix |
| waiting_approval | Menampilkan ikon menunggu keputusan |
| success | Animasi sukses singkat |
| error | Indikator perhatian dan link ke detail error |

**Balanced performance baseline:**
- Low-poly geometry.
- Shared materials/geometries jika memungkinkan.
- DPR maksimum 1.5.
- No real-time shadows secara default.
- Mengurangi atau menghentikan render ketika tab tidak aktif.
- Hindari physics simulation.
- Batasi jumlah object dan draw calls.
- Asset 3D dikompresi dan dimuat seperlunya.
- Target awal 30 FPS pada perangkat baseline kelas bawah, perlu diuji.

**Acceptance criteria:** animasi karakter sesuai status aktual; klik karakter membuka detail benar; 3D gagal tidak menghalangi fungsi 2D.

## FR-007 — AI Providers & Models (P0)

**Provider baseline:**
- 9Router: managed integration, optional.
- Direct Provider API: alternatif langsung.
- Ollama: local model endpoint.

**Kebutuhan:**
- Setup, test, enable/disable provider.
- Model selection per agent.
- API key disimpan secara aman dan ditampilkan dalam bentuk masked.
- Gateway URL dan port dapat dikonfigurasi.
- Fallback ke direct API hanya jika pengguna mengaktifkannya dan credential direct tersedia.
- Local model dapat dipilih tanpa melalui 9Router.
- Menampilkan health/status dan error yang aman.
- Menampilkan usage/cost hanya jika data tersedia.
- Memberi tahu pengguna ketika konteks dikirim ke cloud.
- Mendukung project policy local-only.

**Acceptance criteria:** credential tidak tampil utuh; provider dapat diuji; fallback tidak berjalan diam-diam jika tidak diaktifkan; model capability diperiksa.

## FR-008 — Activity Monitor (P1)

- Timeline event dengan filter project, workflow, agent, severity, dan rentang waktu.
- Event start/finish/handoff/approval/retry/provider error/file change/test result.
- Correlation ID.
- Search dan export log tersanitasi.

## FR-009 — Task Board (P1)

- Kolom Backlog, Todo, In Progress, In Review, Done, Failed, Blocked.
- Task memiliki owner, priority, dependency, acceptance criteria, status, dan history.
- Task hasil PM dapat diedit sebelum approval.
- Perubahan status manual tidak boleh membypass workflow policy.

## FR-010 — Code Workspace (P1)

- File tree dalam workspace.
- Daftar file added/modified/deleted.
- Diff before/after.
- Implementation summary per task.
- Preview file read-only pada tahap awal.
- Binary dan file besar ditangani dengan batas.
- Editor utama tetap dapat berupa IDE eksternal.

## FR-011 — QA & Testing (P1)

- Test plan dan acceptance criteria.
- Daftar command test yang diizinkan.
- Status Pass/Fail/Skipped/Error.
- stdout/stderr tersanitasi.
- Bug report dengan severity, reproduction steps, expected/actual result, evidence.
- Link bug ke task dan execution Fullstack.

## FR-012 — Git & Version Control (P2)

- Detect repository dan branch.
- Status dan diff.
- Branch kerja bila diaktifkan.
- Commit history.
- Commit, push, merge, reset, checkout destructive, dan rollback memerlukan approval sesuai policy.
- Jangan menimpa perubahan lokal pengguna.

## FR-013 — Settings (P1)

- Workspace default.
- Port dan startup behavior.
- Graphics quality.
- Tema dan bahasa.
- Data retention.
- Log level dan lokasi log.
- Retry, timeout, QA iteration limit, budget.
- Database backup/restore.
- Diagnostics.

# 13. System Flow

## 13.1 Alur sistem utama

```mermaid
flowchart TD
    START([Start]) --> INPUT[Pengguna memasukkan kebutuhan]
    INPUT --> VALIDATE[Validasi project, provider, model, izin, budget]
    VALIDATE -->|Valid| PM[PM Agent menganalisis]
    VALIDATE -->|Invalid| ERROR[Tampilkan error yang dapat ditindaklanjuti]
    ERROR --> INPUT
    PM --> PLAN[PM membuat requirement, task, dependency, acceptance criteria]
    PLAN --> REVIEW[Pengguna meninjau rencana]
    REVIEW --> DECISION{Disetujui?}
    DECISION -->|Revisi| REVISE[Pengguna memberi masukan]
    REVISE --> PM
    DECISION -->|Tolak| CANCEL([Workflow dibatalkan])
    DECISION -->|Setuju| DISPATCH[Orchestrator menjadwalkan task]
    DISPATCH --> FS[Fullstack mengimplementasikan]
    FS --> HANDOFF[Fullstack menyimpan diff dan implementation report]
    HANDOFF --> QA[QA menyusun dan menjalankan test]
    QA --> RESULT{QA verdict?}
    RESULT -->|Fail| BUG[QA membuat bug report]
    BUG --> LIMIT{Fix cycle masih tersedia?}
    LIMIT -->|Ya| FIX[Fullstack memperbaiki]
    FIX --> QA
    LIMIT -->|Tidak| BLOCKED[Workflow blocked, menunggu keputusan pengguna]
    RESULT -->|Pass| SUMMARY[Orchestrator menyusun final summary]
    SUMMARY --> COMPLETE([Workflow completed])
    BLOCKED --> USERDEC{Keputusan pengguna}
    USERDEC -->|Lanjut| FS
    USERDEC -->|Batalkan| CANCEL
```

## 13.2 Detail eksekusi sistem

1. API menerima prompt dan membuat `workflow_id`.
2. Sistem memvalidasi project aktif, provider/model, izin workspace, budget, dan dependency.
3. Orchestrator membuat state awal dan menjalankan PM.
4. PM menghasilkan structured output.
5. Output divalidasi schema dan disimpan sebagai plan draft.
6. Workflow berstatus `awaiting_approval`.
7. Pengguna approve, revise, atau reject.
8. Jika approved, orchestrator menjadwalkan task berdasarkan dependency.
9. Fullstack mengambil task siap jalan dan meminta akses tool sesuai policy.
10. Fullstack menyimpan perubahan serta implementation report.
11. Orchestrator mengirimkan handoff dan acceptance criteria ke QA.
12. QA menjalankan test yang diizinkan dan menyimpan evidence.
13. Jika fail, issue terstruktur dikirim kembali ke Fullstack selama fix cycle masih tersedia.
14. Jika pass, workflow diperiksa terhadap completion policy.
15. State dan event disimpan, kemudian event disiarkan via WebSocket.
16. Dashboard dan Virtual Office memperbarui tampilan.

## 13.3 Workflow state machine

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> validating
    validating --> planning: input valid
    validating --> failed: invalid config
    planning --> awaiting_approval: PM plan ready
    planning --> failed: PM failure
    awaiting_approval --> planning: revision requested
    awaiting_approval --> scheduled: approved
    awaiting_approval --> cancelled: rejected
    scheduled --> implementing
    implementing --> implementation_review: Fullstack handoff
    implementing --> paused: user pause
    implementing --> failed: unrecoverable error
    implementation_review --> testing: handoff accepted
    testing --> fixing: QA fail, retry available
    testing --> completed: QA pass
    testing --> blocked: QA blocked or limit reached
    fixing --> testing: fix submitted
    fixing --> blocked: limit reached
    paused --> scheduled: resume
    paused --> cancelled: cancel
    blocked --> scheduled: user approves continuation
    blocked --> cancelled: user cancels
    failed --> scheduled: retry allowed
    failed --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

## 13.4 Definisi status workflow

| Status | Definisi |
|---|---|
| draft | Prompt/workflow sedang disiapkan |
| validating | Validasi project, provider, model, dan policy |
| planning | PM menyusun rencana |
| awaiting_approval | Plan/action menunggu keputusan pengguna |
| scheduled | Task siap dijalankan |
| implementing | Fullstack mengerjakan task |
| implementation_review | Handoff implementasi diperiksa |
| testing | QA menjalankan test |
| fixing | Fullstack memperbaiki temuan |
| paused | Workflow dihentikan sementara oleh pengguna |
| blocked | Proses memerlukan intervensi pengguna |
| completed | Semua kriteria wajib terpenuhi |
| failed | Eksekusi gagal dan tidak dapat dipulihkan otomatis |
| cancelled | Workflow dibatalkan |

Status agent dan task harus terpisah. Agent dapat berstatus idle ketika workflow masih berjalan karena menunggu dependency atau approval.

# 14. User Flow

## 14.1 First Run / Onboarding

**Tujuan:** pengguna menyiapkan runtime, provider, model, dan workspace.

```mermaid
flowchart TD
    A[Pengguna menjalankan dovia start] --> B[Runtime memulai backend]
    B --> C[Browser membuka Local Dashboard]
    C --> D{Setup selesai?}
    D -->|Tidak| E[Welcome Setup Wizard]
    E --> F[Pilih mode AI: 9Router, Direct API, Ollama]
    F --> G[Masukkan endpoint dan credential bila dibutuhkan]
    G --> H[Test Connection]
    H --> I{Berhasil?}
    I -->|Tidak| J[Tampilkan error dan langkah perbaikan]
    J --> F
    I -->|Ya| K[Pilih model untuk PM, Fullstack, QA]
    K --> L[Pilih workspace default]
    L --> M[Setup selesai]
    D -->|Ya| N[Dashboard]
    M --> N
```

**Langkah pengguna:**
1. Menjalankan `dovia start`.
2. Membuka URL localhost yang ditampilkan CLI.
3. Memilih 9Router, direct provider, atau Ollama.
4. Mengisi konfigurasi yang dibutuhkan.
5. Menjalankan Test Connection.
6. Memilih model PM, Fullstack, dan QA.
7. Memilih workspace.
8. Masuk ke Dashboard.

## 14.2 Membuat proyek

```mermaid
flowchart TD
    A[Dashboard] --> B[New Project]
    B --> C{Create new atau open existing?}
    C -->|Create| D[Isi nama, deskripsi, lokasi]
    C -->|Open| E[Pilih folder repository]
    D --> F[Validasi path dan permission]
    E --> F
    F --> G{Valid?}
    G -->|Tidak| H[Tampilkan alasan]
    H --> C
    G -->|Ya| I[Isi stack dan project instructions]
    I --> J[Review konfigurasi]
    J --> K[Save Project]
    K --> L[Project Office / Project Detail]
```

## 14.3 Menjalankan pekerjaan dengan tiga agent

```mermaid
flowchart TD
    A[Project Detail] --> B[New Task / New Request]
    B --> C[Pengguna memasukkan kebutuhan]
    C --> D[PM menganalisis]
    D --> E[PM Plan Review]
    E --> F{Approval?}
    F -->|Revise| G[Pengguna memberi revisi]
    G --> D
    F -->|Reject| H[Workflow cancelled]
    F -->|Approve| I[Fullstack implementasi]
    I --> J[QA testing]
    J --> K{QA pass?}
    K -->|Fail| L[Bug report]
    L --> M[Fullstack fix]
    M --> J
    K -->|Pass| N[Final Review]
    N --> O[Workflow completed]
```

## 14.4 Menangani QA failure

1. Pengguna menerima notifikasi QA Fail.
2. Pengguna membuka QA report.
3. Pengguna melihat severity, langkah reproduksi, expected/actual result, dan evidence.
4. Jika fix cycle tersedia, orchestrator mengirim temuan terstruktur ke Fullstack sesuai policy.
5. Fullstack mengerjakan perbaikan.
6. QA menjalankan ulang test terkait dan regression test yang relevan.
7. Jika Pass, workflow lanjut ke final review.
8. Jika limit tercapai, workflow menjadi Blocked dan meminta keputusan pengguna.

## 14.5 Mengatur provider dan model

1. Buka AI Providers & Models.
2. Pilih gateway, direct provider, atau local model.
3. Tambahkan endpoint dan credential.
4. Jalankan Test Connection.
5. Pilih model untuk tiap agent.
6. Aktifkan fallback jika dibutuhkan.
7. Simpan konfigurasi.
8. Sistem memvalidasi model dan menggunakannya pada workflow berikutnya.

## 14.6 Memantau Virtual Office

1. Buka Virtual Office.
2. UI mengambil snapshot status agent.
3. WebSocket menerima event status berikutnya.
4. Karakter menampilkan animasi sesuai status aktual.
5. Klik karakter untuk membuka detail.
6. Panel menunjukkan task, progress, summary, dan aktivitas.
7. Pengguna membuka task, QA report, atau log terkait.
8. Jika 3D tidak didukung, pengguna beralih ke Agent Status 2D.

# 15. App Flow dan Navigasi Layar

## 15.1 App flow keseluruhan

```mermaid
flowchart TD
    START[CLI Start] --> RUNTIME[Runtime Supervisor]
    RUNTIME --> HEALTH[Health Checks]
    HEALTH --> UI[Local Web UI]
    UI --> SETUP{First run?}
    SETUP -->|Yes| WIZARD[Onboarding]
    SETUP -->|No| DASH[Dashboard]
    WIZARD --> DASH
    DASH --> PROJECTS[Projects]
    PROJECTS --> PROJECT[Project Detail]
    PROJECT --> REQUEST[New Request]
    REQUEST --> PLAN[PM Plan Review]
    PLAN --> APPROVAL[Approval Gate]
    APPROVAL --> RUN[Orchestration Run]
    RUN <--> OFFICE[Virtual Office 3D]
    RUN <--> ACTIVITY[Activity Monitor]
    RUN --> QA[QA Result]
    QA --> FINAL[Final Review]
    FINAL --> HISTORY[Workflow History]
    HISTORY --> PROJECT
```

## 15.2 Screen inventory

| ID | Screen | Fungsi | Aksi utama |
|---|---|---|---|
| DOV-S01 | Welcome / Setup | Setup pertama kali | Konfigurasi provider dan workspace |
| DOV-S02 | Dashboard | Ringkasan kantor | New Project, New Task, Open Office |
| DOV-S03 | Projects List | Daftar proyek | Create/Open project |
| DOV-S04 | Project Detail | Overview satu proyek | New Request, lihat workflow |
| DOV-S05 | New Request | Form permintaan kerja | Submit ke PM |
| DOV-S06 | PM Plan Review | Rencana PM | Approve, Revise, Reject |
| DOV-S07 | Task Board | Status task | Filter, buka task |
| DOV-S08 | AI Agents | Konfigurasi tiga agent | Pilih model, prompt, tools |
| DOV-S09 | Orchestration Detail | Workflow graph dan state | Pause, Resume, Cancel |
| DOV-S10 | Virtual Office | Kantor 3D | Pilih karakter, reset view |
| DOV-S11 | Agent Detail | Detail satu agent | Buka task/log terkait |
| DOV-S12 | Activity Monitor | Riwayat event | Filter, search, export |
| DOV-S13 | Code Workspace | File/diff | Lihat perubahan |
| DOV-S14 | QA & Testing | Test result dan bug | Lihat report, buka task fix |
| DOV-S15 | Git & Version Control | Status repository | Lihat diff/history, approval |
| DOV-S16 | AI Providers & Models | Koneksi AI | Test, configure, select model |
| DOV-S17 | Settings | Pengaturan aplikasi | Update preference/diagnostics |

## 15.3 Wireframe konseptual Dashboard

```text
┌─────────────────────────────────────────────────────────────────────┐
│ DOVIA   [Project: Website Redesign ▼]     Runtime: Online   [New Task]│
├───────────────┬─────────────────────────────────────────────────────┤
│ OFFICE        │ Welcome back to your office                          │
│  Dashboard    │                                                     │
│  Virtual      │ [Active Workflows] [Tasks Done] [Needs Approval]     │
│               │                                                     │
│ WORKSPACE     │ ┌───────────────────────────┐ ┌────────────────────┐ │
│  Projects     │ │ YOUR AI TEAM              │ │ OFFICE ACTIVITY    │ │
│  Task Board   │ │ PM       Planning         │ │ PM created 4 tasks │ │
│               │ │ Fullstack Coding          │ │ QA found 1 issue   │ │
│ TEAM          │ │ QA       Waiting          │ │ Fullstack fixing   │ │
│  AI Agents    │ └───────────────────────────┘ └────────────────────┘ │
│  Orchestration│                                                     │
│  Activity     │ Recent Projects / Workflows                         │
│               │ Project | Workflow | Status | Updated                │
│ DEVELOPMENT  │                                                     │
│  Code         │                                                     │
│  QA           │                                                     │
│  Git          │                                                     │
│               │                                                     │
│ SYSTEM        │                                                     │
│  AI Providers │                                                     │
│  Settings     │                                                     │
└───────────────┴─────────────────────────────────────────────────────┘
```

## 15.4 Wireframe konseptual Virtual Office

```text
┌─────────────────────────────────────────────────────────────────────┐
│ VIRTUAL OFFICE                     [Balanced ▼] [Reset Camera]        │
├─────────────────────────────────────────────┬───────────────────────┤
│                                             │ AGENT DETAIL          │
│                 3D OFFICE                   │                       │
│                                             │ PM Agent              │
│        [PM DESK]       [DEV DESK]            │ Status: Planning      │
│          PM             Fullstack           │ Current task          │
│                                             │ Progress              │
│                [QA LAB]                     │ Recent activity       │
│                   QA                        │ [Open Task] [Logs]    │
│                                             │                       │
├─────────────────────────────────────────────┴───────────────────────┤
│ LIVE OFFICE ACTIVITY                                                  │
│ 10:30 PM prepared task list | 10:32 Fullstack coding | 10:35 QA test │
└─────────────────────────────────────────────────────────────────────┘
```

# 16. Workflow State Machine dan Business Rules

## 16.1 Status workflow

| Status | Definisi |
|---|---|
| draft | Permintaan disiapkan |
| validating | Validasi project, provider, model, dan policy |
| planning | PM menyusun rencana |
| awaiting_approval | Menunggu keputusan pengguna |
| scheduled | Task siap dikerjakan |
| implementing | Fullstack mengerjakan task |
| implementation_review | Handoff implementasi diperiksa |
| testing | QA menjalankan pengujian |
| fixing | Fullstack memperbaiki temuan |
| paused | Dihentikan sementara oleh pengguna |
| blocked | Memerlukan intervensi pengguna |
| completed | Semua kriteria wajib terpenuhi |
| completed_with_waiver | Pengguna menerima hasil dengan pengecualian yang tercatat |
| failed | Eksekusi gagal dan tidak dapat dipulihkan otomatis |
| cancelled | Dibatalkan pengguna |

## 16.2 Approval policy

Approval wajib untuk:
- Memulai implementasi setelah plan PM dibuat.
- Perubahan material terhadap scope yang sudah disetujui.
- Perintah di luar allowlist.
- Akses path di luar workspace yang telah disetujui.
- Tindakan Git yang berpotensi menimpa atau menghapus perubahan.
- Push, merge, deploy, atau tindakan eksternal pada fase lanjutan.
- Mengirim data sensitif ke provider cloud jika policy proyek mensyaratkannya.

## 16.3 Retry policy

- Retry teknis provider dibedakan dari fix cycle QA.
- Retry teknis menggunakan exponential backoff dan jitter dengan batas maksimum.
- Default awal fix cycle QA: maksimal tiga putaran, dapat dikonfigurasi.
- Jika batas tercapai, workflow menjadi `blocked`.
- Retry harus idempotent atau memeriksa hasil operasi sebelumnya agar tidak menggandakan perubahan.

## 16.4 Completion policy

Workflow menjadi `completed` hanya jika:
- Semua task wajib selesai.
- QA memberikan verdict Pass untuk acceptance criteria wajib.
- Tidak ada blocker terbuka.
- Artefak dan report tersimpan.
- Final summary tersedia.

Jika pengguna menerima hasil walau test gagal atau tidak dijalankan, status harus `completed_with_waiver`, bukan QA Pass. Alasan pengguna harus dicatat.

## 16.5 Progress calculation

Progress dihitung dari task/checklist terukur, bukan prediksi bebas model.

```text
workflow_progress = (weighted_completed_tasks / total_weighted_tasks) * 100
```

Jika bobot task tidak ditentukan, gunakan proporsi task selesai. Bila progress hanya perkiraan agent, UI wajib memberi label “estimasi”.

# 17. Virtual Office 3D Requirements

## 17.1 Tujuan

Virtual Office 3D memberi pemahaman visual mengenai aktivitas tiga agent dan menjadi identitas utama DOVIA. Fitur ini tidak boleh menjadi syarat untuk menyelesaikan workflow.

## 17.2 Area dan karakter

| Area | Pemilik | Fungsi visual |
|---|---|---|
| PM Desk | PM Agent | Requirement, planning, task board |
| Development Desk | Fullstack Agent | Coding, file changes, implementation |
| QA Lab | QA Agent | Test execution, review, bug reports |

Karakter dapat menggunakan gaya low-poly atau blocky yang sederhana. Tidak perlu meniru karakter atau aset berlisensi dari game lain.

## 17.3 Interaksi

- Klik karakter untuk membuka Agent Detail Panel.
- Hover dapat menampilkan nama, role, dan status.
- Klik workstation dapat membuka halaman task terkait.
- Tombol reset camera mengembalikan sudut default.
- Pengguna dapat memilih preset grafis.
- Panel aktivitas tetap terlihat pada ukuran layar desktop dan tablet.

## 17.4 Preset grafis

| Preset | Karakteristik | Default |
|---|---|---|
| Performance | DPR 1, animasi minimal, tanpa efek tambahan | Tidak |
| Balanced | Low-poly, DPR maks 1.5, pencahayaan sederhana, tanpa shadow dinamis | Ya |
| Quality | Resolusi/efek lebih tinggi sesuai kemampuan perangkat | Tidak |

## 17.5 Optimasi

- Gunakan Three.js dengan WebGL renderer.
- Hindari physics engine untuk MVP.
- Gunakan material dan geometry bersama.
- Batasi jumlah object dan draw call.
- Hindari real-time shadow pada Balanced.
- Hentikan render saat tab tidak aktif.
- Gunakan `prefers-reduced-motion`.
- Dispose geometry, material, texture, dan renderer saat scene dilepas.
- Gunakan GLB/GLTF hanya bila dibutuhkan; primitive geometry cukup untuk prototype.
- Bundel library dan asset secara lokal pada distribusi offline.

## 17.6 Fallback 2D

Jika WebGL tidak tersedia atau inisialisasi 3D gagal:
- Tampilkan daftar tiga agent.
- Gunakan avatar/icon statis dan status teks.
- Sediakan task, progress, dan activity feed.
- Jangan memblokir project, orchestration, atau approval workflow.

# 18. AI Provider, 9Router, dan Local AI

## 18.1 Provider architecture

Semua agent mengakses model melalui `LLM Provider Manager`. Agent tidak membuat koneksi khusus ke 9Router atau provider tertentu.

```mermaid
flowchart TB
    PM[PM Agent] --> M[LLM Provider Manager]
    FS[Fullstack Agent] --> M
    QA[QA Agent] --> M
    M --> ROUTER{9Router Enabled and Healthy?}
    ROUTER -->|Yes| G[Managed 9Router Gateway]
    ROUTER -->|No / Failure| FALLBACK{Direct Fallback Enabled?}
    FALLBACK -->|Yes| D[Direct Provider API]
    FALLBACK -->|No| ERR[Provider Unavailable]
    M --> LOCAL[Ollama / Local Model]
    G --> MODEL[Selected Model]
    D --> MODEL
    LOCAL --> MODEL
```

## 18.2 Keputusan integrasi 9Router

- Integrasi mode **managed**: DOVIA memeriksa prasyarat dan dapat memasang serta menjalankan 9Router sesuai versi yang diuji.
- 9Router bersifat **opsional**: pengguna dapat memakai direct provider atau Ollama tanpa 9Router.
- **Fallback**: jika 9Router tidak tersedia dan pengguna telah mengaktifkan fallback, DOVIA dapat mencoba direct provider yang credential dan model mapping-nya sudah dikonfigurasi.
- Ollama merupakan jalur local model terpisah; tidak wajib melalui 9Router.
- DOVIA tidak boleh membaca database internal 9Router untuk mengambil credential.
- DOVIA harus memakai interface dan API yang didokumentasikan oleh 9Router.
- Versi 9Router harus dipatok dan diuji untuk setiap release DOVIA.

## 18.3 Managed runtime lifecycle

1. Periksa apakah managed gateway diaktifkan.
2. Periksa prasyarat runtime 9Router.
3. Deteksi instalasi runtime DOVIA.
4. Pasang versi 9Router yang telah dipatok jika belum tersedia.
5. Jalankan gateway pada alamat loopback.
6. Periksa process health dan API health.
7. Validasi autentikasi gateway dengan credential pengguna.
8. Jika gateway gagal, coba direct fallback hanya jika diaktifkan.
9. Saat DOVIA berhenti, hentikan hanya proses gateway yang dimulai oleh DOVIA.
10. Jangan menghentikan instance 9Router eksternal yang dimulai pengguna.

## 18.4 Konfigurasi konseptual

```yaml
ai:
  gateway:
    enabled: true
    managed: true
    base_url: "http://127.0.0.1:20128/v1"
    startup_timeout_seconds: 45

  fallback:
    enabled: true
    strategy: "direct_provider"

  agents:
    pm:
      provider: "9router"
      model: "<configured-model-id>"
      direct_provider: "<configured-provider>"
      direct_model: "<provider-model-id>"

    fullstack:
      provider: "9router"
      model: "<configured-model-id>"
      direct_provider: "<configured-provider>"
      direct_model: "<provider-model-id>"

    qa:
      provider: "9router"
      model: "<configured-model-id>"
      direct_provider: "<configured-provider>"
      direct_model: "<provider-model-id>"
```

Contoh tersebut adalah struktur konfigurasi konseptual. Nama model aktual harus dipilih dari model yang tersedia. ID model pada gateway belum tentu sama dengan ID model direct provider.

## 18.5 Fallback policy

| Kondisi | Perilaku |
|---|---|
| 9Router normal | Gunakan gateway |
| Gateway connection error | Direct fallback jika aktif dan tersedia |
| Gateway 429/502/503/504 | Retry terbatas atau direct fallback sesuai policy |
| API key invalid | Tampilkan authentication error; jangan retry terus-menerus |
| Model tidak ditemukan | Tampilkan configuration error; jangan mengganti model diam-diam |
| Direct provider tidak dikonfigurasi | Berhenti dan minta konfigurasi |
| Ollama offline | Tampilkan local provider unavailable |
| Request timeout dengan hasil tidak diketahui | Jangan mengirim ulang secara buta; gunakan request tracking/idempotency bila tersedia |

## 18.6 Credential and privacy

- Simpan credential di OS keychain/credential store jika tersedia.
- Jika fallback storage diperlukan, gunakan encryption dan dokumentasikan keterbatasannya.
- Mask API key pada UI.
- Jangan menaruh secret di file YAML biasa atau log.
- Beri tahu pengguna saat file atau konteks dikirim ke cloud provider.
- Sediakan project policy `local_only`.
- Simpan provider, model, dan usage metadata pada execution record tanpa menyimpan secret.

# 19. Project Workspace, File Tools, dan Git

## 19.1 Workspace model

Setiap project memiliki satu root path yang disetujui pengguna. Seluruh operasi file agent harus melewati `WorkspaceService`.

Tool minimum:
- `list_files`
- `read_file`
- `search_in_files`
- `create_file`
- `write_file`
- `apply_patch`
- `delete_file` dengan approval
- `get_diff`

## 19.2 File access policy

- Tolak path traversal dan symlink escape dari workspace.
- Hindari membaca `.env`, private key, credential store, dan file sensitif lain secara default.
- Batasi ukuran file dan jumlah file yang dapat dibaca per operasi.
- Catat file yang dibaca/diubah pada audit event sesuai kebijakan privasi.
- Tampilkan diff sebelum perubahan diterapkan jika mode approval aktif.
- Simpan backup/checkpoint sebelum operasi berisiko.

## 19.3 Command runner

- Command harus terdaftar pada allowlist project, misalnya test, lint, atau build.
- Jalankan subprocess tanpa shell interpolation bila memungkinkan.
- Terapkan timeout, output limit, working directory, dan environment minimal.
- Blokir command destructive atau privilege escalation secara default.
- Gunakan sandbox sesuai kemampuan OS dan packaging.
- Minta approval untuk command yang tidak dikenal atau berisiko.

## 19.4 Git

Pada MVP, Git dapat digunakan secara read-only untuk mendeteksi repository dan menampilkan status jika aman. Perubahan branch/commit/push masuk iterasi lanjutan. Jangan menimpa uncommitted user changes.

# 20. Data Model

## 20.1 Entitas

| Entitas | Atribut inti | Fungsi |
|---|---|---|
| Project | id, name, description, workspace_path, stack, instructions | Data proyek |
| ProjectPolicy | id, project_id, allowed_paths, allowed_commands, data_policy | Policy proyek |
| Workflow | id, project_id, prompt, status, current_node, progress, iteration | Proses kerja end-to-end |
| Task | id, workflow_id, title, description, owner_agent, status, priority, dependencies, criteria | Unit pekerjaan |
| AgentConfig | id, role, provider_id, model, prompt, parameters, enabled | Konfigurasi agent |
| ProviderConfig | id, type, endpoint, credential_ref, enabled | Konfigurasi provider |
| Execution | id, workflow_id, task_id, agent_role, status, timestamps, input_ref, output_ref | Eksekusi agent |
| Approval | id, workflow_id, task_id, action_type, status, requested_at, decided_at | Keputusan pengguna |
| QAReport | id, task_id, verdict, summary, test_results, bugs, evidence_ref | Hasil QA |
| Artifact | id, workflow_id, task_id, type, path_or_ref, checksum | File/diff/report/log |
| Event | id, workflow_id, task_id, agent_role, event_type, payload, timestamp, correlation_id | Audit dan event |
| UsageRecord | id, execution_id, provider_id, input_tokens, output_tokens, estimated_cost | Penggunaan AI |

## 20.2 Relasi konseptual

```mermaid
erDiagram
    PROJECT ||--o{ WORKFLOW : contains
    PROJECT ||--o| PROJECT_POLICY : configures
    WORKFLOW ||--o{ TASK : contains
    WORKFLOW ||--o{ EVENT : emits
    WORKFLOW ||--o{ APPROVAL : requires
    WORKFLOW ||--o{ ARTIFACT : produces
    TASK ||--o{ EXECUTION : runs
    TASK ||--o{ QA_REPORT : verifies
    TASK ||--o{ ARTIFACT : produces
    EXECUTION ||--o{ EVENT : emits
    EXECUTION ||--o| USAGE_RECORD : records
    PROVIDER_CONFIG ||--o{ USAGE_RECORD : bills
    AGENT_CONFIG ||--o{ EXECUTION : configures
```

## 20.3 Storage policy

- SQLite menyimpan metadata, state workflow, event, konfigurasi non-secret, dan referensi artefak.
- File proyek tetap di lokasi workspace pengguna.
- Artefak internal disimpan di direktori data aplikasi terpisah dari source project.
- Credential disimpan melalui OS credential store atau encrypted storage.
- Log disanitasi sebelum ditulis.
- Pengguna dapat melakukan backup dan menghapus history berdasarkan retention policy.

# 21. API dan WebSocket Contract

## 21.1 REST API awal

Prefix: `/api`

| Method | Endpoint | Fungsi |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/status` | Status runtime |
| GET | `/api/projects` | Daftar proyek |
| POST | `/api/projects` | Membuat proyek |
| GET | `/api/projects/{id}` | Detail proyek |
| PATCH | `/api/projects/{id}` | Update proyek |
| GET | `/api/agents` | Status tiga agent |
| GET | `/api/agents/{role}` | Detail agent |
| PATCH | `/api/agents/{role}/config` | Update konfigurasi agent |
| GET | `/api/providers` | Daftar provider |
| POST | `/api/providers` | Tambah provider |
| POST | `/api/providers/{id}/test` | Test provider |
| POST | `/api/workflows` | Membuat workflow |
| GET | `/api/workflows` | Daftar workflow |
| GET | `/api/workflows/{id}` | Detail workflow |
| POST | `/api/workflows/{id}/approve` | Approve action/plan |
| POST | `/api/workflows/{id}/revise` | Revisi plan |
| POST | `/api/workflows/{id}/pause` | Pause |
| POST | `/api/workflows/{id}/resume` | Resume |
| POST | `/api/workflows/{id}/cancel` | Cancel |
| GET | `/api/workflows/{id}/events` | Event history |
| GET | `/api/tasks` | Daftar task |
| GET | `/api/tasks/{id}` | Detail task |
| GET | `/api/qa/reports/{id}` | QA report |
| GET | `/api/usage` | Usage summary |

Skema payload, pagination, API versioning, error schema, dan idempotency key harus ditentukan dalam technical design.

## 21.2 WebSocket

Endpoint awal: `/ws/events`

Event minimum:

| Event | Payload minimum | Tujuan |
|---|---|---|
| `workflow.created` | workflow_id, project_id, status | Workflow baru |
| `workflow.status_changed` | workflow_id, old_status, status | State berubah |
| `workflow.progress` | workflow_id, progress, source | Progress |
| `agent.status_changed` | role, status, task_id | Status karakter |
| `agent.activity` | role, activity, summary, task_id | Activity feed |
| `task.created` | task_id, workflow_id, title, owner | Task dibuat |
| `task.status_changed` | task_id, status | Task berubah |
| `approval.required` | approval_id, workflow_id, action | Approval diperlukan |
| `qa.completed` | task_id, verdict, report_id | QA selesai |
| `provider.error` | provider_id, code, safe_message | Provider error |
| `workflow.completed` | workflow_id, summary | Selesai |
| `workflow.error` | workflow_id, code, safe_message | Workflow error |

**Ketentuan:**
- Setiap event memiliki `event_id`, `timestamp`, dan `correlation_id`.
- Event dikirim setelah perubahan state penting tersimpan.
- WebSocket bukan satu-satunya sumber data; UI harus mengambil ulang snapshot REST saat reconnect.
- Pesan error harus disanitasi.

# 22. CLI, Runtime, Instalasi, dan Distribusi

## 22.1 CLI commands

```bash
dovia start
dovia start --port 3000
dovia stop
dovia status
dovia doctor
dovia config
dovia version
```

## 22.2 Startup sequence

```mermaid
flowchart TD
    A[dovia start] --> B[Load DOVIA config]
    B --> C[Check Python/runtime and data directory]
    C --> D[Check database and migrations]
    D --> E{Managed 9Router enabled?}
    E -->|No| K[Initialize API]
    E -->|Yes| F[Check Node/9Router prerequisite]
    F --> G{Gateway available?}
    G -->|No| H[Install pinned compatible version]
    H --> I[Start managed gateway]
    G -->|Yes| J[Validate gateway health]
    I --> J
    J --> L{Gateway healthy?}
    L -->|Yes| K
    L -->|No| M{Direct fallback configured?}
    M -->|Yes| K
    M -->|No| N[Start in limited mode and show provider setup]
    N --> K
    K --> O[Start FastAPI/Uvicorn]
    O --> P[Serve local frontend]
    P --> Q[Print/open local URL]
```

## 22.3 9Router managed lifecycle

- DOVIA memeriksa apakah managed mode aktif.
- DOVIA menginstal versi yang telah dipatok ke direktori runtime milik DOVIA, bukan mengubah instalasi global tanpa izin.
- DOVIA memulai gateway pada loopback.
- DOVIA melakukan health check dan authentication test.
- DOVIA menghentikan gateway hanya jika proses tersebut dimulai oleh DOVIA.
- Jika proses 9Router eksternal sudah berjalan, DOVIA tidak mengambil alih lifecycle proses tersebut.

## 22.4 Distribusi

Dua metode distribusi harus didukung:

1. **CLI package:** instalasi melalui package manager Python seperti pipx.
2. **Installer:** installer per sistem operasi yang dapat membawa runtime/dependency yang diperlukan.

Build artifact harus dibuat dan diuji pada masing-masing OS. Jangan mengasumsikan satu executable berlaku untuk Windows, macOS, dan Linux.

## 22.5 Offline behavior

- Frontend, Three.js, CSS, JavaScript, dan asset kantor harus tersedia lokal pada distribusi produksi.
- Cloud provider membutuhkan internet.
- Local model dapat berjalan tanpa internet jika model sudah diunduh dan service lokal aktif.
- DOVIA tetap dapat membuka UI serta project history meskipun provider AI offline.

# 23. UX/UI Requirements

## 23.1 Gaya visual

- Nuansa kantor digital modern, hangat, dan profesional.
- Sidebar yang jelas dan tidak padat.
- Warna status konsisten di seluruh aplikasi.
- Gunakan ikon dan label teks, jangan mengandalkan warna saja.
- Virtual Office memakai low-poly/isometric dengan palet yang selaras dengan UI.

## 23.2 Status visual

| Status | Visual UI |
|---|---|
| Idle | Neutral/gray |
| Planning | Blue |
| Coding | Green/teal |
| Testing | Amber |
| Waiting Approval | Purple/blue indicator |
| Success | Green |
| Error/Blocked | Red/orange |

## 23.3 Notification priority

- **Critical:** risiko keamanan, database error, risiko data loss.
- **Action Required:** approval, workflow blocked, provider credential invalid.
- **Warning:** fallback provider, test sebagian gagal, budget hampir habis.
- **Information:** task dimulai, agent handoff, workflow selesai.

## 23.4 UI states

Setiap halaman harus memiliki empty, loading, success, dan error state. Error harus memberikan informasi dan tindakan yang aman. Retry hanya ditampilkan jika operasi dapat diulang dengan aman.

# 24. Non-Functional Requirements

## 24.1 Performance

- UI utama tampil tanpa menunggu model AI.
- API lokal non-AI ditargetkan p95 < 200 ms pada perangkat baseline.
- WebSocket mengirim update segera setelah state tersimpan.
- Pagination untuk daftar event dan task yang besar.
- Balanced 3D menargetkan 30 FPS pada perangkat baseline.
- Render 3D berhenti atau diperlambat ketika tab tidak aktif.
- Penggunaan memori 3D harus diprofilkan.

## 24.2 Reliability

- State penting disimpan sebelum event dipublikasikan.
- Workflow yang dapat dilanjutkan harus memiliki checkpoint.
- Execution aktif saat proses mati ditandai interrupted, bukan completed.
- Database migration harus memiliki backup plan.
- Restart tidak boleh menganggap command yang hasilnya belum diketahui telah berhasil.

## 24.3 Security

- Bind ke `127.0.0.1` secara default.
- Validasi Origin untuk WebSocket dan request sensitif.
- Gunakan local session/token untuk operasi write jika diperlukan.
- Cegah path traversal dan symlink escape.
- Terapkan command allowlist.
- Jangan menjalankan output agent sebagai shell command tanpa validasi.
- Terapkan subprocess timeout, output limit, dan environment minimal.
- Mask credential pada UI dan log.
- Terapkan CSRF/origin protection sesuai model autentikasi lokal.
- Sediakan backup/restore metadata.

## 24.4 Privacy

- Tidak mengirim seluruh repository secara default.
- Ambil konteks file secukupnya untuk task.
- Sediakan policy `local_only`.
- Jelaskan data yang dapat dikirim ke cloud provider.
- Pengguna dapat menghapus riwayat dan credential.
- Telemetry eksternal tidak aktif secara default pada versi awal.

## 24.5 Compatibility

- Windows 10/11 yang masih didukung pada saat release.
- macOS yang masih didukung pada saat release.
- Linux distro umum yang kompatibel dengan runtime.
- Browser modern dengan WebSocket dan WebGL.
- Jika WebGL tidak tersedia, gunakan tampilan 2D.

## 24.6 Accessibility

- Navigasi dasar keyboard.
- Focus state terlihat.
- Kontras teks memadai.
- Status tidak hanya dibedakan melalui warna.
- Respect `prefers-reduced-motion`.
- Approval dan detail agent dapat diakses tanpa 3D.

# 25. Security, Privacy, dan Safety Controls

## 25.1 Workspace sandbox

- Agent hanya boleh mengakses path yang disetujui.
- Tolak path traversal, symlink escape, dan akses ke area sistem.
- Batasi jumlah file, ukuran file, dan output tool.
- Gunakan policy untuk file sensitif seperti `.env`, private key, dan credential.
- Backup/checkpoint sebelum operasi file yang berisiko.

## 25.2 Command execution

- Hanya command yang diizinkan oleh project policy yang dapat berjalan otomatis.
- Command yang tidak dikenal memerlukan approval atau ditolak.
- Tidak menjalankan proses dengan privilege administrator/root.
- Batasi durasi, resource, working directory, dan environment variable.
- Sandbox harus dipilih sesuai OS dan kemampuan pengguna. Docker dapat menjadi opsi, tetapi tidak boleh diasumsikan tersedia di semua instalasi.

## 25.3 Prompt injection dan untrusted content

- Isi repository, README, issue, log, dan dokumen diperlakukan sebagai data tidak tepercaya, bukan instruksi sistem.
- Agent harus mengikuti system policy dan project permission.
- File tidak boleh mengubah approval policy atau menambahkan tool permission secara otomatis.
- Hasil eksternal harus dibatasi dan disanitasi sebelum digunakan.

## 25.4 Local service protection

- Bind localhost secara default.
- Jangan expose dashboard atau API ke LAN secara otomatis.
- Gunakan origin validation dan token/session yang memadai.
- Hindari port yang dapat diakses jaringan publik tanpa opt-in eksplisit.
- 9Router gateway juga sebaiknya bind ke loopback.

# 26. Error Handling, Recovery, dan Observability

## 26.1 Error handling matrix

| Kondisi | Perilaku | UI |
|---|---|---|
| API key salah | Hentikan request provider | Authentication error |
| Provider timeout | Retry terbatas sesuai policy | Retry/waiting |
| Rate limit | Backoff dan hormati retry-after bila ada | Rate limit warning |
| Model tidak ditemukan | Jangan ganti model diam-diam | Configuration error |
| Ollama offline | Gagal koneksi secara aman | Local provider offline |
| 9Router offline | Jalankan direct fallback jika aktif | Gateway warning/fallback active |
| WebSocket putus | Reconnect dan fetch snapshot REST | Reconnecting |
| Agent output invalid | Schema validation dan retry terbatas | Agent output error |
| Path terlarang | Blokir operasi | Permission denied |
| Command tidak diizinkan | Blokir atau minta approval | Approval required |
| QA fail | Buat report dan fix cycle | QA failed / fixing |
| Iteration limit | Hentikan auto loop | Workflow blocked |
| Database error | Hentikan write dan tampilkan recovery | Critical error |
| App crash saat workflow | Reconcile checkpoint dan tandai interrupted | Resume / needs review |

## 26.2 Recovery strategy

- Execution status `running` saat server mati ditandai `interrupted` setelah startup recovery.
- Jangan ulang command non-idempotent secara otomatis.
- Tampilkan pilihan resume, retry, atau cancel ketika hasil sebelumnya tidak diketahui.
- Operasi read-only dapat diulang jika aman.
- Setiap resume dicatat sebagai execution baru dengan relasi ke execution sebelumnya.

## 26.3 Audit trail

Catat event penting berikut:
- Workflow created/approved/revised/paused/resumed/cancelled/completed/failed.
- Agent started/finished dan provider/model.
- Handoff antaragent.
- Task state change.
- File created/modified/deleted.
- Command requested/approved/rejected/executed dan exit code.
- QA result dan bug report.
- Provider fallback.
- Penggunaan token/biaya jika tersedia.
- Perubahan konfigurasi agent/provider/policy.

Setiap event harus memiliki timestamp, actor/source, event_type, correlation_id, dan entity reference yang relevan.

# 27. Acceptance Criteria dan Test Strategy

## 27.1 End-to-end acceptance criteria

MVP dianggap memenuhi alur inti apabila:

1. DOVIA dapat dijalankan melalui CLI pada OS target.
2. Dashboard terbuka pada localhost.
3. Pengguna dapat mengatur provider dan menguji koneksi.
4. Pengguna dapat membuat atau membuka workspace proyek lokal.
5. PM menghasilkan plan, task, dependency, dan acceptance criteria terstruktur.
6. Pengguna dapat approve, revise, atau reject plan.
7. Fullstack hanya berjalan setelah approval.
8. Fullstack menghasilkan perubahan file dan report.
9. QA menjalankan test yang diizinkan dan menyimpan report.
10. QA fail menghasilkan bug report yang dikirim ke Fullstack sesuai fix-cycle limit.
11. QA pass menghasilkan final summary.
12. Dashboard dan Virtual Office menampilkan status backend secara realtime.
13. Klik karakter menampilkan detail agent yang benar.
14. Workflow history dapat dibuka kembali.
15. Akses path di luar workspace dicegah.
16. Credential tidak masuk log atau tampilan setelah disimpan.
17. UI 2D tetap berfungsi jika WebGL tidak tersedia.
18. Workflow yang terputus tidak otomatis dianggap selesai.

## 27.2 Test levels

- **Unit tests:** schema, state transition, permission guard, provider routing, progress calculation.
- **Integration tests:** FastAPI, SQLite, LangGraph, provider adapters dengan mock, workspace tool layer.
- **Workflow tests:** PM → approval → Fullstack → QA → fix loop → completed.
- **Security tests:** path traversal, symlink escape, command injection, credential masking, origin validation.
- **UI tests:** project flow, approval, status updates, agent detail, 3D fallback.
- **Cross-platform tests:** CLI startup, installer, process lifecycle, file path behavior.
- **Performance tests:** local API latency, WebSocket load, 3D FPS dan memory profile.

## 27.3 Test scenarios minimum

| ID | Skenario | Expected result |
|---|---|---|
| TC-001 | Start DOVIA pada port tersedia | Server berjalan dan URL tampil |
| TC-002 | Start saat port default terpakai | Port alternatif atau pesan jelas |
| TC-003 | Provider credential invalid | Koneksi gagal dengan error aman |
| TC-004 | PM menghasilkan plan | Plan disimpan dan menunggu approval |
| TC-005 | User menolak plan | Workflow cancelled, Fullstack tidak berjalan |
| TC-006 | User approve plan | Task dikirim ke Fullstack |
| TC-007 | Fullstack mencoba path di luar workspace | Operasi ditolak |
| TC-008 | Fullstack menyelesaikan task | Handoff dan diff tersimpan |
| TC-009 | QA menemukan bug | Bug report dibuat dan fix cycle dimulai |
| TC-010 | QA pass | Workflow dapat diselesaikan |
| TC-011 | QA fix-cycle limit tercapai | Workflow blocked |
| TC-012 | 9Router mati dengan fallback aktif | Direct provider dicoba sesuai mapping |
| TC-013 | 9Router mati tanpa fallback | Workflow berhenti dengan provider error |
| TC-014 | WebSocket terputus | UI reconnect dan mengambil snapshot |
| TC-015 | WebGL tidak tersedia | Dashboard 2D tetap dapat dipakai |
| TC-016 | Browser tab tidak aktif | 3D rendering diperlambat/dihentikan |
| TC-017 | DOVIA berhenti saat workflow aktif | Execution ditandai interrupted saat recovery |

# 28. Roadmap Implementasi

Roadmap berikut merupakan urutan fase. Estimasi kalender perlu disesuaikan dengan jumlah developer, jam kerja, dan cakupan platform.

## Phase 0 — Foundation

**Pekerjaan:**
- Repository dan struktur modular.
- Python environment, FastAPI, Uvicorn.
- CLI Typer.
- SQLite dan SQLAlchemy.
- Frontend HTML/CSS/Vanilla JavaScript.
- Static file serving.
- Health check, configuration, logging.

**Exit criteria:** `dovia start` menyalakan server lokal dan UI dapat memanggil API.

## Phase 1 — Core Workflow

**Pekerjaan:**
- Kontrak tiga agent dan structured output.
- LLM Provider Manager.
- Integrasi provider pertama.
- PM planning dan approval gate.
- Fullstack workspace tools.
- QA runner dasar.
- QA fix loop dengan limit.
- LangGraph state dan persistence.

**Exit criteria:** satu workflow sample dapat berjalan dari prompt sampai QA pass.

## Phase 2 — DOVIA Office Experience

**Pekerjaan:**
- Dashboard.
- WebSocket event stream.
- Activity feed.
- Agent status panel.
- Three.js low-poly office.
- Status-to-animation mapping.
- Performance/Balanced/Quality preset.
- 2D fallback.

**Exit criteria:** karakter menampilkan status aktual backend dan tidak menjadi sumber status palsu.

## Phase 3 — Developer Experience

**Pekerjaan:**
- Task Board.
- Code Workspace dan diff.
- QA report UI.
- Provider settings lengkap.
- Usage monitor.
- Workflow pause/resume/retry.
- Log filter dan export.

**Exit criteria:** pengguna dapat mengelola, meninjau, dan mendiagnosis workflow dari UI.

## Phase 4 — Hardening dan Distribution

**Pekerjaan:**
- Managed 9Router lifecycle.
- Direct fallback tests.
- Local Ollama integration.
- Installer/package lintas OS.
- Bundling Three.js dan asset secara lokal.
- Security hardening.
- Backup, migration, recovery.
- Cross-platform test matrix.

**Exit criteria:** build beta dapat diinstal pada OS target dan menjalankan alur utama tanpa setup developer yang rumit.

## Phase 5 — Advanced Office and Developer Tools

**Pekerjaan:**
- Git workflow lebih lengkap.
- Workflow replay.
- Project knowledge/memory terkelola.
- Advanced sandbox.
- Office layout customization.
- Workflow templates.

# 29. Risiko dan Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Output model tidak konsisten | Workflow gagal | Structured schema, validation, bounded retry |
| Provider cloud tidak tersedia | Agent berhenti | Provider health, optional direct fallback, local model |
| Model lokal lambat | Waktu kerja bertambah | Capability check dan model recommendation |
| Agent mengubah file salah | Kerusakan project | Workspace boundary, diff, checkpoint, approval |
| Command berbahaya | Risiko sistem | Allowlist, approval, sandbox, timeout |
| QA tidak akurat | Bug lolos/false fail | Acceptance criteria, bukti, deterministic test, review |
| 3D berat | UX buruk | Low-poly, capped DPR, no default shadows, 2D fallback |
| Credential bocor | Risiko keamanan | Keychain/encryption, masking, log sanitization |
| Workflow interrupted | State tidak konsisten | Checkpoint, interrupted status, recovery flow |
| Scope creep | Biaya/waktu naik | Approval ulang, budget, scope event |
| Perbedaan OS | Instalasi gagal | Build dan test pada masing-masing OS |
| Ketergantungan 9Router | Gateway menjadi single point of failure | Gateway optional, provider adapter, direct fallback |

# 30. Open Questions

Keputusan berikut perlu dikunci sebelum public beta:

1. Apakah installer membawa Python runtime atau menggunakan Python yang sudah terpasang?
2. Bagaimana credential disimpan pada OS yang tidak memiliki keychain kompatibel?
3. Provider cloud mana yang menjadi integrasi resmi pertama?
4. Capability registry apa yang digunakan untuk tool calling, JSON output, vision, dan context window?
5. Berapa default budget token/biaya per workflow?
6. Berapa timeout default untuk agent, provider, dan test command?
7. Apakah QA fix-cycle default tetap tiga iterasi setelah pilot?
8. Apakah diff preview dan backup otomatis masuk P0 atau P1?
9. Apakah mode offline penuh menjadi persyaratan untuk rilis pertama?
10. Metode sandbox command runner apa yang disediakan untuk setiap OS?
11. Apakah telemetry opt-in diperlukan untuk beta?
12. Apakah DOVIA akan membawa asset karakter 3D sendiri atau menggunakan karakter berbasis primitive geometry untuk rilis awal?

# 31. Definition of Ready dan Definition of Done

## 31.1 Definition of Ready (DoR)

Task engineering siap dikerjakan jika:
- Tujuan dan ruang lingkup jelas.
- Acceptance criteria dapat diuji.
- Dependensi diketahui.
- API/data contract tersedia jika diperlukan.
- Risiko keamanan dan data ditinjau.
- Tidak ada pertanyaan blocker yang belum diputuskan.

## 31.2 Definition of Done (DoD)

Fitur selesai jika:
- Acceptance criteria terpenuhi.
- Unit dan integration test relevan lulus.
- Permission guard dan error state ditangani.
- Credential tidak bocor ke log.
- Dokumentasi diperbarui.
- QA menyimpan hasil pemeriksaan.
- Tidak ada blocker terbuka.
- Perubahan direview dan disetujui sesuai repository policy.

# 32. Glossary

| Istilah | Definisi |
|---|---|
| DOVIA | Developer Office for Virtual Intelligent Agents |
| Agent | Komponen AI dengan tanggung jawab dan izin tertentu |
| PM | Project Manager Agent |
| Fullstack | Agent yang mengimplementasikan frontend dan backend |
| QA | Quality Assurance Agent |
| Orchestrator | Komponen pengatur workflow, bukan agent keempat |
| Workflow | Rangkaian pekerjaan dari prompt sampai hasil akhir |
| Task | Unit pekerjaan yang memiliki owner dan acceptance criteria |
| Handoff | Pemindahan konteks dan hasil antaragent |
| Approval Gate | Titik yang menunggu keputusan pengguna |
| Provider | Layanan/model runtime yang menerima request AI |
| Gateway | Lapisan perantara untuk akses model, misalnya 9Router |
| Workspace | Direktori proyek lokal yang disetujui |
| Artifact | File, diff, report, atau output workflow |
| Fix Cycle | Satu putaran perbaikan berdasarkan temuan QA |
| Local-first | Data dan proses utama berada lokal dengan kontrol eksplisit untuk koneksi cloud |
| Virtual Office | Visualisasi kantor 3D yang merepresentasikan status kerja agent |

# 33. Ringkasan Baseline MVP

MVP DOVIA harus membuktikan alur utama berikut:

1. Pengguna menjalankan `dovia start`.
2. Dashboard lokal terbuka.
3. Pengguna membuat atau membuka project.
4. Pengguna mengatur provider/model AI.
5. Pengguna memberi instruksi kepada PM.
6. PM menghasilkan requirement, task, dependency, dan acceptance criteria.
7. Pengguna menyetujui plan.
8. Fullstack mengubah kode di workspace terbatas.
9. QA menjalankan pengujian dan menghasilkan report.
10. Jika gagal, Fullstack memperbaiki sesuai batas fix cycle.
11. Jika lulus, workflow diselesaikan dan PM menyajikan ringkasan.
12. Dashboard dan Virtual Office 3D menampilkan aktivitas yang sama dengan state backend.

**Urutan prioritas implementasi:**

1. Stabilkan CLI, local runtime, project workspace, dan database.
2. Bangun provider manager dan tiga agent.
3. Bangun LangGraph workflow, approval, file permission, dan QA loop.
4. Bangun dashboard serta WebSocket event stream.
5. Tambahkan Virtual Office 3D yang ringan sebagai representasi aktivitas agent.
6. Tambahkan task board, activity monitor, code diff, dan QA dashboard.
7. Perkuat 9Router managed lifecycle, fallback, installer lintas OS, security, backup, dan recovery.

**Prinsip rilis DOVIA:** pengalaman kantor virtual harus membuat aktivitas AI lebih mudah dipahami, tetapi keandalan workflow, keamanan workspace, dan kontrol pengguna tetap menjadi prioritas utama. Pengguna harus dapat menyelesaikan pekerjaan melalui UI 2D meskipun fitur 3D tidak tersedia.

---

**Akhir Dokumen — DOVIA PRD v1.0**
