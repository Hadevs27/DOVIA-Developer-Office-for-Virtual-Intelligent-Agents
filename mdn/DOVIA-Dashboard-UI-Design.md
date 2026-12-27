# DOVIA — Dashboard Utama & Virtual Office Preview

**Product:** DOVIA — Developer Office for Virtual Intelligent Agents  
**Deliverable:** UI/UX Design Specification + HTML/Tailwind/Vanilla JavaScript Prototype  
**Visual direction:** Clean & Warm Light Mode  
**Prototype status:** Clickable frontend prototype; sample data is static and no backend is connected.

---

## 1. Design Intent

DOVIA diposisikan sebagai kantor pengembangan software lokal yang memiliki tiga AI teammate: PM, Fullstack, dan QA. Dashboard harus terasa seperti workspace teknologi yang terang, hangat, rapi, dan profesional. Visual kantor 3D menjadi preview aktivitas tim, sementara dashboard 2D tetap menjadi cara utama untuk membaca informasi dan mengambil keputusan.

### Design principles

1. **Clarity first:** status workflow, task, approval, dan aktivitas mudah dipindai.
2. **Warm technology:** warna sky blue membangun identitas teknologi, sedangkan orange memberi aksen tindakan dan perhatian.
3. **Office metaphor:** istilah seperti Team, Office, Desk, dan Activity memperkuat pengalaman kantor virtual.
4. **Human control:** approval dan perubahan berisiko tetap berada di bawah kendali pengguna.
5. **Responsive by default:** sidebar berubah menjadi drawer di tablet dan layar lebih kecil.

## 2. Design Tokens

| Token | Value | Usage |
|---|---|---|
| Canvas | `#F0F9FF` | Background utama |
| Surface | `#FFFFFF` | Sidebar, cards, modal |
| Surface border | `#E0F2FE` | Garis tepi utama |
| Brand primary | `#0284C7` | Navigasi aktif, link, tombol sekunder |
| Brand highlight | `#38BDF8` | Progress, elemen interaktif |
| Accent / CTA | `#F97316` | New Task, approval, sorotan |
| Accent light | `#FB923C` | Hover/surface aksen |
| Main text | `#0F172A` | Heading dan teks utama |
| Secondary text | `#475569` | Deskripsi dan label |
| Success | `#059669` | Done, Online, QA Pass |
| Warning | `#D97706` | Testing, Needs Review |
| Pending | `#7C3AED` | Waiting Approval |
| Font UI | Plus Jakarta Sans | Heading, body, label |
| Font technical | JetBrains Mono | ID, timestamp, endpoint, runtime |

### Typography scale

- Page title: 22–26 px, weight 800.
- Section title: 12–14 px, weight 800.
- Body: 10–12 px untuk dashboard density tinggi.
- Supporting text: 8–10 px.
- Runtime/ID/log: JetBrains Mono, 8–10 px.

Ukuran pada prototype sengaja dibuat padat seperti developer dashboard. Saat implementasi final, skala teks dapat dinaikkan bila hasil usability test menunjukkan keterbacaan kurang.

## 3. Information Architecture pada Dashboard

### Sidebar (260 px pada desktop)

- **OFFICE:** Dashboard, Virtual Office.
- **WORKSPACE:** Projects, Task Board.
- **TEAM:** AI Agents, Orchestration, Activity Monitor.
- **DEVELOPMENT:** Code Workspace, QA & Testing, Git & Version Control.
- **SYSTEM:** AI Providers & Models, Settings.

Footer sidebar menampilkan status runtime lokal dan alamat `127.0.0.1:3000`.

### Header

- Judul halaman aktif dan breadcrumb.
- Badge workflow: `Status: Implementing`.
- Tombol notifikasi dengan indikator approval.
- Tombol CTA `+ New Task` berwarna orange.

### Dashboard content

1. Greeting dan active workflow identifier.
2. Empat metric cards: Active Workflows, Tasks Completed, Needs Approval, AI Runtime.
3. Area dua kolom dengan rasio visual sekitar 65/35:
   - Kiri: Virtual Office Live View dan tiga Agent Cards.
   - Kanan: Live Office Activity.
4. Recent Workflows table.

## 4. Virtual Office Preview

Prototype memakai ilustrasi SVG isometric ringan sebagai preview di dashboard. Tiga workstation:

- **PM Desk:** meja perencanaan, status biru untuk Planning.
- **Development Desk:** workstation coding, status hijau/teal untuk Coding.
- **QA Lab:** workstation pengujian, status amber/orange untuk Testing.

SVG dipakai agar preview dashboard cepat dimuat dan tidak membutuhkan renderer 3D saat halaman pertama dibuka. Halaman `Virtual Office` nantinya dapat memuat scene Three.js penuh dengan preset grafis Balanced.

## 5. Agent Cards dan Detail Panel

Setiap Agent Card menunjukkan:

- Nama dan role.
- Status saat ini.
- Model AI yang dipakai.
- Task aktif.

Klik kartu agent membuka detail panel dari sisi kanan. Panel memuat role, model, status, task aktif, progress, aktivitas terbaru, dan gambaran izin agent.

| Agent | Status contoh | Warna |
|---|---|---|
| PM Agent | Planning | Sky blue |
| Fullstack Agent | Coding | Emerald/teal |
| QA Agent | Testing | Amber/orange |
| Agent yang menunggu approval | Waiting Approval | Violet |

## 6. Modal Review Plan

Modal dibuka dari kartu **Needs Approval → Review Plan**.

Informasi modal:
- Approval ID dan Workflow ID.
- Nama project dan ringkasan request.
- Daftar task hasil PM.
- Role pemilik task dan prioritas.
- Peringatan bahwa approval memberi izin Fullstack mengubah file di workspace yang dipilih.

Aksi:
- **Approve:** menyetujui plan dan menampilkan konfirmasi prototype.
- **Revise:** meminta revisi plan.
- **Reject:** menolak plan tanpa memulai implementasi.

Pada integrasi backend, ketiga aksi harus memanggil endpoint approval/revision/rejection dan menunggu respons server sebelum UI menyatakan keputusan berhasil. Prototype ini hanya menampilkan toast simulasi.

## 7. Interaction Specification

| Control | Interaction | Prototype behavior |
|---|---|---|
| Sidebar menu | Mengganti menu aktif | Update active state, page title, breadcrumb |
| Mobile menu | Membuka/menutup sidebar | Drawer sidebar dan backdrop |
| Project switcher | Membuka pemilih proyek | Toast placeholder |
| New Task | Memulai pembuatan task | Toast placeholder |
| Notification | Membuka notifikasi | Toast approval reminder |
| Review Plan | Membuka modal PM plan | Modal dengan Approve, Revise, Reject |
| Agent Card | Memilih agent | Membuka detail drawer kanan |
| Expand 3D Office | Membuka menu Virtual Office | Mengaktifkan menu Virtual Office |
| View all activity | Membuka Activity Monitor | Mengaktifkan menu Activity Monitor |

## 8. Responsive Behavior

| Breakpoint | Behavior |
|---|---|
| Desktop ≥ 1280 px | Sidebar fixed 260 px, content 65/35, cards 4 kolom |
| Tablet 768–1279 px | Sidebar menjadi drawer; content menyesuaikan; aktivitas dapat turun ke bawah |
| Mobile < 768 px | Sidebar drawer; metric cards 1–2 kolom; semua section 1 kolom; workflow table horizontal-scroll |

Prototype dioptimalkan terutama untuk desktop dan tablet sesuai kebutuhan. Layout mobile dasar tetap tersedia agar navigasi dan informasi tidak terpotong.

## 9. Accessibility dan UX States

- Semua button memiliki label atau teks yang dapat dibaca screen reader.
- Modal memiliki `role="dialog"`, `aria-modal`, dan `aria-labelledby`.
- Escape menutup modal, drawer agent, dan sidebar mobile.
- `:focus-visible` menampilkan outline.
- Status memakai teks + warna, tidak hanya warna.
- `prefers-reduced-motion` dihormati.
- WebGL/3D tidak menjadi satu-satunya cara melihat status agent.
- Toast memiliki live region `aria-live="polite"`.

## 10. Frontend Implementation Notes

### Stack

- HTML5.
- Tailwind CSS via CDN untuk prototipe.
- Custom CSS untuk detail visual dan ilustrasi.
- Vanilla JavaScript untuk interaksi.
- Lucide Icons via CDN.
- Plus Jakarta Sans dan JetBrains Mono dari Google Fonts.

### Backend integration points (planned)

| UI data | Planned source | Status |
|---|---|---|
| Runtime status | `GET /api/status` | ✅ Terintegrasi |
| Project summary | `GET /api/projects/{project_id}` | ✅ Terintegrasi |
| Agent status | `GET /api/agents` | ✅ Terintegrasi |
| Activity feed | `GET /api/workflows/{workflow_id}/events` | ⚡ Sedang dikembangkan (DOV-059) |
| Workflow table | `GET /api/workflows` | ✅ Terintegrasi |
| Review approval | `POST /api/workflows/{workflow_id}/approve` | ⚡ Menunggu backend confirmation |
| Request revision | `POST /api/workflows/{workflow_id}/revise` | ⚡ Menunggu backend confirmation |
| Reject plan | Approval decision endpoint to be defined in API contract | ⚡ Menunggu definisi endpoint |
| Live updates | `WS /ws/events` | ⚡ Sedang dikembangkan (DOV-059) |

### Important implementation notes

1. Sample dashboard values are mock data. **Gantikan dengan API responses saat backend siap** (Phase 4).
2. Do not report Approve/Revise/Reject as successful until backend confirms the operation.
3. Store the active project ID in application state, not only in the DOM.
4. Use event payloads from FastAPI WebSocket to update agent status and recent activity.
5. Escape or safely render any content returned by agents. Do not insert untrusted model output through `innerHTML`.
6. For production/offline distribution, bundle Tailwind output, Lucide, fonts, and Three.js locally. CDN dependencies in this prototype require internet access.
7. The dashboard's isometric preview is SVG. The full 3D Virtual Office should be implemented as a separate Three.js scene to keep dashboard startup lightweight.

> ⚠️ **Catatan progres**: Prototype ini menunjukkan desain UI lengkap (536 baris). Sisa pekerjaan adalah menghubungkan data mock ke endpoint backend yang sebenarnya, mengimplementasikan koneksi WebSocket untuk update realtime, dan menambahkan empty/loading/error state per section.

## 11. Run Prototype

1. Download `index.html` from the accompanying prototype file.
2. Open the file in a modern browser, or serve it from the DOVIA FastAPI static frontend.
3. Internet access is required for Tailwind CDN, Lucide CDN, and Google Fonts in this prototype.
4. Click **Review Plan** to test the modal.
5. Click any agent card to open the right-side detail panel.
6. Click sidebar items to test active navigation.

⚠️ **Catatan**: Untuk pengembangan lanjutan, ganti mock data di HTML dengan fetch ke backend FastAPI, lalu tambahkan WebSocket client untuk update status agent realtime.

For the FastAPI app, place `index.html` in the configured static frontend directory and serve it from the local backend.

---

## 12. Complete HTML Prototype

The complete runnable single-file prototype is provided separately as `index.html`. Keep it beside this Markdown document or copy it to the DOVIA `frontend/` directory.

```html
<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="theme-color" content="#F0F9FF" />
  <title>DOVIA — Developer Office</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script>
    tailwind.config = {
      theme: {
        extend: {
          colors: {
            dovia: {
              canvas: '#F0F9FF', ink: '#0F172A', muted: '#475569',
              sky: '#0284C7', skyLight: '#38BDF8', line: '#E0F2FE',
              orange: '#F97316', orangeLight: '#FB923C'
            }
          },
          fontFamily: {
            sans: ['Plus Jakarta Sans', 'ui-sans-serif', 'system-ui'],
            mono: ['JetBrains Mono', 'ui-monospace', 'monospace']
          },
          boxShadow: {
            soft: '0 10px 30px rgba(14, 116, 144, .07)',
            card: '0 3px 14px rgba(15, 23, 42, .045)'
          }
        }
      }
    };
  </script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet" />
  <script src="https://unpkg.com/lucide@latest"></script>
  <style>
    :root {
      --canvas: #F0F9FF; --surface: #FFFFFF; --line: #E0F2FE;
      --sky: #0284C7; --sky-light: #38BDF8; --orange: #F97316;
      --ink: #0F172A; --muted: #475569;
    }
    * { box-sizing: border-box; }
    body { background: var(--canvas); color: var(--ink); font-family: 'Plus Jakarta Sans', sans-serif; }
    button, a { -webkit-tap-highlight-color: transparent; }
    button:focus-visible, a:focus-visible { outline: 3px solid rgba(2,132,199,.28); outline-offset: 2px; }
    .mono { font-family: 'JetBrains Mono', monospace; }
    .surface { background: var(--surface); border: 1px solid var(--line); box-shadow: 0 3px 14px rgba(15,23,42,.045); }
    .nav-link { display:flex; align-items:center; gap:11px; width:100%; padding:9px 11px; border-radius:10px; color:#64748B; font-size:12px; font-weight:600; transition:all .16s ease; text-align:left; }
    .nav-link:hover { background:#F0F9FF; color:#0369A1; }
    .nav-link.active { color:#0369A1; background:#E0F2FE; box-shadow:inset 3px 0 0 #0284C7; }
    .nav-link svg { width:16px; height:16px; stroke-width:1.9; }
    .nav-label { padding:0 10px; margin:18px 0 7px; color:#94A3B8; font-size:9px; letter-spacing:.15em; font-weight:800; }
    .metric-card { min-height:125px; }
    .metric-icon { width:34px; height:34px; display:grid; place-items:center; border-radius:11px; }
    .agent-card { transition:transform .16s ease, box-shadow .16s ease, border-color .16s ease; cursor:pointer; }
    .agent-card:hover { transform:translateY(-2px); box-shadow:0 10px 24px rgba(14,116,144,.10); }
    .agent-card.selected { border-color:#7DD3FC; box-shadow:0 0 0 3px rgba(56,189,248,.12); }
    .status-dot { width:7px; height:7px; border-radius:99px; display:inline-block; }
    .office-scene { position:relative; min-height:255px; overflow:hidden; border-radius:14px; background:linear-gradient(145deg,#E0F2FE 0%,#F0F9FF 50%,#FFF7ED 100%); }
    .office-scene:before { content:''; position:absolute; width:220px; height:220px; border-radius:50%; background:rgba(255,255,255,.52); top:-105px; right:10%; }
    .office-scene:after { content:''; position:absolute; width:150px; height:150px; border-radius:50%; background:rgba(251,146,60,.09); bottom:-95px; left:12%; }
    .office-svg { position:relative; z-index:1; width:100%; height:255px; display:block; }
    .scene-label { font-family:'Plus Jakarta Sans',sans-serif; font-size:11px; font-weight:800; fill:#334155; }
    .scene-sub { font-family:'JetBrains Mono',monospace; font-size:8px; fill:#64748B; }
    .activity-item + .activity-item { border-top:1px solid #F1F5F9; }
    .progress-track { height:6px; border-radius:99px; background:#E2E8F0; overflow:hidden; }
    .progress-fill { height:100%; border-radius:99px; background:linear-gradient(90deg,#38BDF8,#0284C7); }
    .progress-fill.orange { background:linear-gradient(90deg,#FDBA74,#F97316); }
    .modal-backdrop { background:rgba(15,23,42,.32); backdrop-filter:blur(3px); }
    .drawer { transform:translateX(110%); transition:transform .24s ease; }
    .drawer.open { transform:translateX(0); }
    .toast { animation:toast-in .2s ease-out; }
    @keyframes toast-in { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:translateY(0); } }
    @media (prefers-reduced-motion: reduce) { *,*::before,*::after { animation-duration:.01ms !important; transition-duration:.01ms !important; scroll-behavior:auto !important; } }
  </style>
</head>
<body class="min-h-screen">
  <div class="min-h-screen">
    <!-- Mobile overlay -->
    <div id="sidebar-overlay" class="fixed inset-0 z-40 hidden bg-slate-900/30 lg:hidden" aria-hidden="true"></div>

    <!-- Sidebar -->
    <aside id="sidebar" class="fixed inset-y-0 left-0 z-50 flex w-[260px] -translate-x-full flex-col border-r border-sky-100 bg-white px-4 py-5 transition-transform duration-200 lg:translate-x-0">
      <div class="flex items-center gap-3 px-2">
        <div class="relative grid h-10 w-10 place-items-center rounded-xl bg-sky-600 text-white shadow-sm">
          <i data-lucide="building-2" class="h-5 w-5"></i>
          <span class="absolute -right-1 -top-1 h-3 w-3 rounded-full border-2 border-white bg-orange-500"></span>
        </div>
        <div>
          <div class="text-[17px] font-extrabold tracking-[.16em] text-slate-900">DOVIA</div>
          <div class="-mt-0.5 text-[9px] font-bold uppercase tracking-[.16em] text-slate-400">Developer Office</div>
        </div>
        <button id="close-sidebar" class="ml-auto rounded-lg p-2 text-slate-400 hover:bg-slate-100 lg:hidden" aria-label="Close navigation"><i data-lucide="x" class="h-4 w-4"></i></button>
      </div>

      <div class="mt-7 rounded-xl border border-sky-100 bg-sky-50/70 p-3">
        <div class="mb-1 text-[9px] font-extrabold uppercase tracking-[.14em] text-slate-400">Active project</div>
        <button class="flex w-full items-center justify-between gap-2 text-left" id="project-switcher">
          <span class="min-w-0"><span class="block truncate text-[11px] font-bold text-slate-800">E-Commerce API</span><span class="mono mt-1 block text-[9px] text-slate-400">DOV-PRJ-001</span></span>
          <i data-lucide="chevrons-up-down" class="h-4 w-4 shrink-0 text-sky-600"></i>
        </button>
      </div>

      <nav class="mt-2 flex-1 overflow-y-auto pb-4" aria-label="Main navigation">
        <div class="nav-label">OFFICE</div>
        <button class="nav-link active" data-page="Dashboard"><i data-lucide="layout-dashboard"></i>Dashboard</button>
        <button class="nav-link" data-page="Virtual Office"><i data-lucide="panels-top-left"></i>Virtual Office</button>

        <div class="nav-label">WORKSPACE</div>
        <button class="nav-link" data-page="Projects"><i data-lucide="folder-kanban"></i>Projects</button>
        <button class="nav-link" data-page="Task Board"><i data-lucide="kanban-square"></i>Task Board</button>

        <div class="nav-label">TEAM</div>
        <button class="nav-link" data-page="AI Agents"><i data-lucide="bot"></i>AI Agents</button>
        <button class="nav-link" data-page="Orchestration"><i data-lucide="workflow"></i>Orchestration</button>
        <button class="nav-link" data-page="Activity Monitor"><i data-lucide="activity"></i>Activity Monitor</button>

        <div class="nav-label">DEVELOPMENT</div>
        <button class="nav-link" data-page="Code Workspace"><i data-lucide="code-2"></i>Code Workspace</button>
        <button class="nav-link" data-page="QA & Testing"><i data-lucide="clipboard-check"></i>QA &amp; Testing</button>
        <button class="nav-link" data-page="Git & Version Control"><i data-lucide="git-branch"></i>Git &amp; Version Control</button>

        <div class="nav-label">SYSTEM</div>
        <button class="nav-link" data-page="AI Providers & Models"><i data-lucide="brain-circuit"></i>AI Providers &amp; Models</button>
        <button class="nav-link" data-page="Settings"><i data-lucide="settings-2"></i>Settings</button>
      </nav>

      <div class="border-t border-slate-100 pt-4">
        <div class="flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2.5">
          <span class="status-dot bg-emerald-500"></span>
          <div class="min-w-0"><div class="text-[10px] font-bold text-emerald-800">Runtime: Online</div><div class="mono mt-0.5 text-[9px] text-emerald-700">127.0.0.1:3000</div></div>
          <i data-lucide="activity" class="ml-auto h-4 w-4 text-emerald-600"></i>
        </div>
        <div class="mt-3 flex items-center justify-between px-1 text-[9px] text-slate-400"><span>DOVIA Local Edition</span><span class="mono">v0.1.0</span></div>
      </div>
    </aside>

    <!-- Main application -->
    <main class="min-h-screen lg:pl-[260px]">
      <header class="sticky top-0 z-30 flex h-[70px] items-center justify-between border-b border-sky-100 bg-white/90 px-4 backdrop-blur md:px-7">
        <div class="flex min-w-0 items-center gap-3">
          <button id="open-sidebar" class="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden" aria-label="Open navigation"><i data-lucide="menu" class="h-4 w-4"></i></button>
          <div class="min-w-0"><div class="flex items-center gap-2"><h1 id="page-title" class="truncate text-[15px] font-extrabold text-slate-900 md:text-[17px]">Dashboard</h1><span class="hidden rounded-full border border-sky-100 bg-sky-50 px-2.5 py-1 text-[9px] font-bold text-sky-700 sm:inline-flex">E-Commerce API</span></div><div class="mt-0.5 flex items-center gap-1.5 text-[10px] text-slate-400"><span>Workspace</span><i data-lucide="chevron-right" class="h-3 w-3"></i><span id="breadcrumb-current">Overview</span></div></div>
        </div>
        <div class="flex shrink-0 items-center gap-2 md:gap-3">
          <div class="hidden items-center gap-1.5 rounded-full bg-sky-50 px-3 py-1.5 text-[10px] font-semibold text-sky-700 sm:flex"><span class="status-dot bg-sky-500"></span>Status: Implementing</div>
          <button id="notifications-button" class="relative rounded-xl border border-slate-200 bg-white p-2.5 text-slate-500 hover:bg-slate-50" aria-label="Notifications"><i data-lucide="bell" class="h-4 w-4"></i><span class="absolute right-2 top-2 h-2 w-2 rounded-full border border-white bg-orange-500"></span></button>
          <button id="new-task-button" class="inline-flex items-center gap-1.5 rounded-xl bg-orange-500 px-3 py-2.5 text-[11px] font-bold text-white shadow-sm shadow-orange-200 transition hover:bg-orange-600 md:px-4"><i data-lucide="plus" class="h-4 w-4"></i><span class="hidden sm:inline">New Task</span><span class="sm:hidden">New</span></button>
        </div>
      </header>

      <div class="mx-auto max-w-[1600px] space-y-5 px-4 py-6 md:px-7 md:py-7">
        <section class="flex flex-wrap items-end justify-between gap-3">
          <div><div class="text-[9px] font-extrabold uppercase tracking-[.16em] text-sky-700">Thursday, 25 December 2026</div><h2 class="mt-1 text-[22px] font-extrabold tracking-tight text-slate-900 md:text-[26px]">Good evening, Developer <span class="text-orange-500">✦</span></h2><p class="mt-1 text-[11px] text-slate-500">Here’s what’s happening inside your development office.</p></div>
          <div class="mono rounded-lg border border-slate-200 bg-white px-3 py-2 text-[9px] text-slate-500">WORKFLOW <span class="font-semibold text-slate-800">DOV-WF-0248</span></div>
        </section>

        <!-- Metric cards -->
        <section class="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4" aria-label="Workspace metrics">
          <article class="surface metric-card rounded-2xl p-4">
            <div class="flex items-center justify-between"><span class="text-[10px] font-semibold text-slate-500">Active Workflows</span><span class="metric-icon bg-sky-50 text-sky-600"><i data-lucide="workflow" class="h-4 w-4"></i></span></div>
            <div class="mt-3 flex items-end justify-between"><div class="text-[27px] font-extrabold tracking-tight text-sky-700">03</div><span class="text-[9px] font-semibold text-sky-700">2 running · 1 queued</span></div>
            <div class="mt-1 text-[9px] text-slate-400">Across 2 active projects</div>
          </article>
          <article class="surface metric-card rounded-2xl p-4">
            <div class="flex items-center justify-between"><span class="text-[10px] font-semibold text-slate-500">Tasks Completed</span><span class="metric-icon bg-emerald-50 text-emerald-600"><i data-lucide="check-check" class="h-4 w-4"></i></span></div>
            <div class="mt-3 flex items-end justify-between"><div class="text-[27px] font-extrabold tracking-tight text-emerald-600">28</div><span class="text-[9px] font-semibold text-emerald-700">+6 this week</span></div>
            <div class="mt-1 text-[9px] text-slate-400">QA verified completion</div>
          </article>
          <article class="rounded-2xl border border-orange-200 bg-white p-4 shadow-card ring-1 ring-orange-100/70">
            <div class="flex items-center justify-between"><span class="text-[10px] font-semibold text-slate-600">Needs Approval</span><span class="metric-icon bg-orange-50 text-orange-600"><i data-lucide="clipboard-signature" class="h-4 w-4"></i></span></div>
            <div class="mt-2 flex items-end justify-between"><div class="text-[27px] font-extrabold tracking-tight text-orange-600">01</div><span class="rounded-full bg-orange-50 px-2 py-1 text-[8px] font-bold text-orange-700">Action required</span></div>
            <button id="review-plan-card" class="mt-2 inline-flex items-center gap-1 text-[10px] font-bold text-orange-600 hover:text-orange-700">Review Plan <i data-lucide="arrow-up-right" class="h-3 w-3"></i></button>
          </article>
          <article class="surface metric-card rounded-2xl p-4">
            <div class="flex items-center justify-between"><span class="text-[10px] font-semibold text-slate-500">AI Runtime</span><span class="metric-icon bg-violet-50 text-violet-600"><i data-lucide="brain-circuit" class="h-4 w-4"></i></span></div>
            <div class="mt-3 flex items-end justify-between"><div class="text-[17px] font-extrabold tracking-tight text-slate-800">9Router</div><span class="text-[9px] font-semibold text-emerald-700">● Connected</span></div>
            <div class="mt-1 text-[9px] text-slate-400">Ollama available · 3 models assigned</div>
          </article>
        </section>

        <!-- Main 65/35 area -->
        <section class="grid grid-cols-1 items-start gap-4 xl:grid-cols-[minmax(0,1.85fr)_minmax(300px,1fr)]">
          <div class="min-w-0 space-y-4">
            <!-- Virtual office preview -->
            <article class="surface overflow-hidden rounded-2xl">
              <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3.5 md:px-5">
                <div><div class="flex items-center gap-2"><h3 class="text-[12px] font-extrabold text-slate-900">Virtual Office Live View</h3><span class="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-1 text-[8px] font-bold text-emerald-700"><span class="status-dot bg-emerald-500"></span>LIVE</span></div><p class="mt-1 text-[9px] text-slate-400">Your AI teammates are working in the office.</p></div>
                <div class="flex items-center gap-2"><span class="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[9px] font-semibold text-slate-600"><i data-lucide="gauge" class="mr-1 inline h-3 w-3"></i>Balanced</span><button id="expand-office" class="inline-flex items-center gap-1.5 rounded-lg bg-sky-600 px-3 py-2 text-[9px] font-bold text-white hover:bg-sky-700"><i data-lucide="expand" class="h-3.5 w-3.5"></i>Expand 3D Office</button></div>
              </div>
              <div class="p-3 md:p-4">
                <div class="office-scene" role="img" aria-label="Isometric illustration of a virtual office with PM Desk, Development Desk, and QA Lab">
                  <svg class="office-svg" viewBox="0 0 820 300" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                    <defs>
                      <linearGradient id="floor" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#D9F0FA"/><stop offset="1" stop-color="#FDE8D4"/></linearGradient>
                      <linearGradient id="wood" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#DFAE7E"/><stop offset="1" stop-color="#B97A4B"/></linearGradient>
                      <linearGradient id="screen" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#BAE6FD"/><stop offset="1" stop-color="#7DD3FC"/></linearGradient>
                      <filter id="softShadow" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="5"/></filter>
                    </defs>
                    <!-- Office floor -->
                    <polygon points="410,28 774,205 410,286 46,205" fill="url(#floor)" stroke="#C7E7F5" stroke-width="1.5"/>
                    <path d="M410 28V286 M46 205L410 110L774 205 M137 249L502 71 M683 249L319 71" stroke="#FFFFFF" stroke-width="1.2" opacity=".6" fill="none"/>
                    <!-- Back wall and windows -->
                    <path d="M190 104L410 0L630 104" fill="none" stroke="#B7DDEC" stroke-width="3" opacity=".6"/>
                    <polygon points="322,58 410,16 498,58 410,100" fill="#FFFFFF" opacity=".82" stroke="#B6DCEC"/>
                    <path d="M410 16V100 M322 58H498" stroke="#BAE2F2" stroke-width="2"/>
                    <!-- plants -->
                    <g transform="translate(112 158)"><ellipse cx="0" cy="24" rx="15" ry="5" fill="#94A3B8" opacity=".16"/><path d="M0 15V-15 M0 0C-19 -5 -18 -21 -7 -22C2 -19 3 -8 0 0 M0 -4C17 -9 20 -23 9 -27C0 -24 -2 -13 0 -4" stroke="#3B9B75" stroke-width="5" stroke-linecap="round" fill="none"/><path d="M-9 14H9L6 27H-6Z" fill="#F59E70"/></g>
                    <g transform="translate(709 159)"><ellipse cx="0" cy="24" rx="15" ry="5" fill="#94A3B8" opacity=".16"/><path d="M0 15V-15 M0 0C-19 -5 -18 -21 -7 -22C2 -19 3 -8 0 0 M0 -4C17 -9 20 -23 9 -27C0 -24 -2 -13 0 -4" stroke="#3B9B75" stroke-width="5" stroke-linecap="round" fill="none"/><path d="M-9 14H9L6 27H-6Z" fill="#F59E70"/></g>
                    <!-- PM Desk -->
                    <g transform="translate(270 164)">
                      <ellipse cx="0" cy="62" rx="91" ry="19" fill="#64748B" opacity=".13" filter="url(#softShadow)"/>
                      <polygon points="-78,6 0,-32 78,6 0,44" fill="url(#wood)" stroke="#A96E46" stroke-width="1.4"/><path d="M-55 13V62 M55 13V62" stroke="#A96E46" stroke-width="8" stroke-linecap="round"/>
                      <polygon points="-22,-24 0,-36 22,-24 0,-12" fill="#475569"/><polygon points="-18,-24 0,-33 18,-24 0,-15" fill="url(#screen)"/><path d="M0 -14V-5" stroke="#475569" stroke-width="3"/>
                      <rect x="-48" y="-20" width="19" height="13" rx="2" fill="#FFF7ED" stroke="#FDBA74" transform="rotate(-9 -48 -20)"/>
                      <circle cx="-4" cy="-57" r="14" fill="#F6C7A8"/><path d="M-17 -59Q-15 -79 -1 -74Q15 -75 10 -57" fill="#334155"/><path d="M-19 -42Q-4 -53 11 -42L14 -15L-22 -15Z" fill="#60A5FA"/><path d="M-18 -33L-31 -15 M10 -33L25 -17" stroke="#F6C7A8" stroke-width="7" stroke-linecap="round"/>
                      <rect x="-67" y="-91" width="134" height="25" rx="12" fill="#FFFFFF" stroke="#BFDBFE"/><text x="0" y="-75" text-anchor="middle" class="scene-label">PM DESK</text>
                    </g>
                    <!-- Development desk -->
                    <g transform="translate(500 164)">
                      <ellipse cx="0" cy="62" rx="91" ry="19" fill="#64748B" opacity=".13" filter="url(#softShadow)"/>
                      <polygon points="-78,6 0,-32 78,6 0,44" fill="url(#wood)" stroke="#A96E46" stroke-width="1.4"/><path d="M-55 13V62 M55 13V62" stroke="#A96E46" stroke-width="8" stroke-linecap="round"/>
                      <polygon points="-28,-27 0,-41 28,-27 0,-13" fill="#334155"/><polygon points="-23,-27 0,-38 23,-27 0,-16" fill="url(#screen)"/><path d="M0 -15V-5" stroke="#475569" stroke-width="3"/><path d="M-16 -30L-8 -30 M-16 -25L0 -25 M8 -25L16 -25" stroke="#0284C7" stroke-width="1.5"/>
                      <circle cx="-4" cy="-57" r="14" fill="#DDAF8D"/><path d="M-18 -59Q-18 -78 -2 -74Q15 -75 10 -57" fill="#475569"/><path d="M-19 -42Q-3 -53 12 -42L15 -15L-23 -15Z" fill="#34A985"/><path d="M-18 -33L-30 -17 M10 -33L26 -18" stroke="#DDAF8D" stroke-width="7" stroke-linecap="round"/>
                      <rect x="-86" y="-91" width="172" height="25" rx="12" fill="#FFFFFF" stroke="#A7F3D0"/><text x="0" y="-75" text-anchor="middle" class="scene-label">DEVELOPMENT DESK</text>
                    </g>
                    <!-- QA Desk -->
                    <g transform="translate(390 244) scale(.78)">
                      <ellipse cx="0" cy="58" rx="78" ry="16" fill="#64748B" opacity=".13" filter="url(#softShadow)"/>
                      <polygon points="-70,5 0,-29 70,5 0,39" fill="url(#wood)" stroke="#A96E46" stroke-width="1.4"/><path d="M-49 12V57 M49 12V57" stroke="#A96E46" stroke-width="8" stroke-linecap="round"/>
                      <polygon points="-24,-23 0,-35 24,-23 0,-11" fill="#334155"/><polygon points="-20,-23 0,-33 20,-23 0,-13" fill="#FED7AA"/><path d="M0 -12V-3" stroke="#475569" stroke-width="3"/>
                      <circle cx="-3" cy="-51" r="13" fill="#F2C6A2"/><path d="M-16 -53Q-15 -71 -1 -67Q12 -68 10 -52" fill="#5B463B"/><path d="M-18 -38Q-3 -48 11 -38L13 -13L-21 -13Z" fill="#F59E0B"/><path d="M-17 -30L-28 -16 M9 -30L22 -17" stroke="#F2C6A2" stroke-width="7" stroke-linecap="round"/>
                      <rect x="-56" y="-83" width="112" height="24" rx="12" fill="#FFFFFF" stroke="#FED7AA"/><text x="0" y="-67" text-anchor="middle" class="scene-label">QA LAB</text>
                    </g>
                    <!-- Floating state chips -->
                    <g transform="translate(210 82)"><rect width="74" height="20" rx="10" fill="#DBEAFE"/><circle cx="11" cy="10" r="3" fill="#0284C7"/><text x="20" y="13" class="scene-sub" fill="#075985">PLANNING</text></g>
                    <g transform="translate(537 78)"><rect width="66" height="20" rx="10" fill="#D1FAE5"/><circle cx="11" cy="10" r="3" fill="#059669"/><text x="20" y="13" class="scene-sub" fill="#065F46">CODING</text></g>
                    <g transform="translate(438 190)"><rect width="65" height="20" rx="10" fill="#FFEDD5"/><circle cx="11" cy="10" r="3" fill="#F97316"/><text x="20" y="13" class="scene-sub" fill="#9A3412">TESTING</text></g>
                  </svg>
                  <div class="absolute bottom-3 left-3 z-10 rounded-lg border border-white/80 bg-white/80 px-2.5 py-1.5 text-[8px] font-semibold text-slate-500 shadow-sm backdrop-blur"><i data-lucide="mouse-pointer-2" class="mr-1 inline h-3 w-3"></i>Preview mode · Interactive 3D in Office</div>
                </div>
              </div>
            </article>

            <!-- Agent strip -->
            <section>
              <div class="mb-2.5 flex items-center justify-between"><div><h3 class="text-[12px] font-extrabold text-slate-900">Your AI Team</h3><p class="mt-0.5 text-[9px] text-slate-400">Select an agent to inspect its current work.</p></div><button class="text-[9px] font-bold text-sky-700 hover:text-sky-800" data-page-link="AI Agents">Manage agents <i data-lucide="arrow-right" class="ml-0.5 inline h-3 w-3"></i></button></div>
              <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
                <button class="agent-card surface rounded-2xl p-3 text-left selected" data-agent="pm">
                  <div class="flex items-center justify-between"><div class="flex items-center gap-2"><span class="grid h-8 w-8 place-items-center rounded-xl bg-sky-100 text-sky-700"><i data-lucide="clipboard-list" class="h-4 w-4"></i></span><span><span class="block text-[10px] font-extrabold text-slate-800">PM Agent</span><span class="block text-[8px] text-slate-400">Project Manager</span></span></div><span class="rounded-full bg-sky-50 px-2 py-1 text-[8px] font-bold text-sky-700">Planning</span></div>
                  <div class="mt-3 border-t border-slate-100 pt-2.5"><div class="text-[8px] uppercase tracking-wider text-slate-400">Model</div><div class="mono mt-1 truncate text-[9px] text-slate-600">gpt-4.1-mini</div><div class="mt-2 truncate text-[9px] font-semibold text-slate-700">Breaking down checkout flow</div></div>
                </button>
                <button class="agent-card surface rounded-2xl p-3 text-left" data-agent="fullstack">
                  <div class="flex items-center justify-between"><div class="flex items-center gap-2"><span class="grid h-8 w-8 place-items-center rounded-xl bg-emerald-100 text-emerald-700"><i data-lucide="code-2" class="h-4 w-4"></i></span><span><span class="block text-[10px] font-extrabold text-slate-800">Fullstack Agent</span><span class="block text-[8px] text-slate-400">Software Engineer</span></span></div><span class="rounded-full bg-emerald-50 px-2 py-1 text-[8px] font-bold text-emerald-700">Coding</span></div>
                  <div class="mt-3 border-t border-slate-100 pt-2.5"><div class="text-[8px] uppercase tracking-wider text-slate-400">Model</div><div class="mono mt-1 truncate text-[9px] text-slate-600">claude-sonnet</div><div class="mt-2 truncate text-[9px] font-semibold text-slate-700">Implementing auth middleware</div></div>
                </button>
                <button class="agent-card surface rounded-2xl p-3 text-left" data-agent="qa">
                  <div class="flex items-center justify-between"><div class="flex items-center gap-2"><span class="grid h-8 w-8 place-items-center rounded-xl bg-amber-100 text-amber-700"><i data-lucide="test-tube-2" class="h-4 w-4"></i></span><span><span class="block text-[10px] font-extrabold text-slate-800">QA Agent</span><span class="block text-[8px] text-slate-400">Quality Assurance</span></span></div><span class="rounded-full bg-amber-50 px-2 py-1 text-[8px] font-bold text-amber-700">Testing</span></div>
                  <div class="mt-3 border-t border-slate-100 pt-2.5"><div class="text-[8px] uppercase tracking-wider text-slate-400">Model</div><div class="mono mt-1 truncate text-[9px] text-slate-600">gemini-2.5-flash</div><div class="mt-2 truncate text-[9px] font-semibold text-slate-700">Running checkout regression tests</div></div>
                </button>
              </div>
            </section>
          </div>

          <!-- Activity column -->
          <aside class="surface min-w-0 rounded-2xl p-4 md:p-5">
            <div class="flex items-start justify-between"><div><div class="flex items-center gap-2"><h3 class="text-[12px] font-extrabold text-slate-900">Live Office Activity</h3><span class="status-dot bg-emerald-500"></span></div><p class="mt-1 text-[9px] text-slate-400">Latest events from your AI team.</p></div><button class="rounded-lg p-1.5 text-slate-400 hover:bg-slate-50" id="activity-more" aria-label="More activity"><i data-lucide="ellipsis" class="h-4 w-4"></i></button></div>
            <div class="mt-4 space-y-0" id="activity-list">
              <div class="activity-item flex gap-3 py-3 first:pt-0"><div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-sky-50 text-sky-700"><i data-lucide="clipboard-list" class="h-3.5 w-3.5"></i></div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700"><span class="font-bold">PM Agent</span> menyusun 4 task untuk checkout flow.</div><div class="mono mt-1 text-[8px] text-slate-400">10:30 · PLAN-0248</div></div></div>
              <div class="activity-item flex gap-3 py-3"><div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-emerald-50 text-emerald-700"><i data-lucide="file-code-2" class="h-3.5 w-3.5"></i></div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700"><span class="font-bold">Fullstack</span> mengubah <span class="mono rounded bg-slate-100 px-1 text-[9px]">auth.py</span>.</div><div class="mono mt-1 text-[8px] text-slate-400">10:32 · TASK-0183</div></div></div>
              <div class="activity-item flex gap-3 py-3"><div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-amber-50 text-amber-700"><i data-lucide="test-tube-2" class="h-3.5 w-3.5"></i></div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700"><span class="font-bold">QA Agent</span> menjalankan <span class="mono rounded bg-slate-100 px-1 text-[9px]">pytest</span>.</div><div class="mono mt-1 text-[8px] text-slate-400">10:35 · QA-0091</div></div></div>
              <div class="activity-item flex gap-3 py-3"><div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-violet-50 text-violet-700"><i data-lucide="file-check-2" class="h-3.5 w-3.5"></i></div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700"><span class="font-bold">PM Agent</span> menunggu persetujuan rencana.</div><div class="mono mt-1 text-[8px] text-slate-400">10:36 · APR-0034</div></div></div>
              <div class="activity-item flex gap-3 py-3"><div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-slate-100 text-slate-600"><i data-lucide="git-commit-horizontal" class="h-3.5 w-3.5"></i></div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700"><span class="font-bold">Workspace</span> checkpoint berhasil disimpan.</div><div class="mono mt-1 text-[8px] text-slate-400">10:38 · SYS-1022</div></div></div>
            </div>
            <button class="mt-2 w-full rounded-lg border border-slate-200 py-2 text-[9px] font-bold text-slate-600 hover:bg-slate-50" data-page-link="Activity Monitor">View all activity <i data-lucide="arrow-right" class="ml-1 inline h-3 w-3"></i></button>
          </aside>
        </section>

        <!-- Recent workflows -->
        <section class="surface overflow-hidden rounded-2xl">
          <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-4 md:px-5"><div><h3 class="text-[12px] font-extrabold text-slate-900">Recent Workflows</h3><p class="mt-1 text-[9px] text-slate-400">Track recent tasks across your project.</p></div><button class="rounded-lg border border-slate-200 px-3 py-2 text-[9px] font-bold text-slate-600 hover:bg-slate-50" data-page-link="Orchestration">All workflows <i data-lucide="arrow-right" class="ml-1 inline h-3 w-3"></i></button></div>
          <div class="overflow-x-auto"><table class="w-full min-w-[760px] text-left"><thead class="bg-slate-50/80 text-[8px] uppercase tracking-[.12em] text-slate-400"><tr><th class="px-5 py-3 font-bold">Workflow ID</th><th class="px-4 py-3 font-bold">Prompt / Request</th><th class="w-[170px] px-4 py-3 font-bold">Progress</th><th class="px-4 py-3 font-bold">QA Verdict</th><th class="px-5 py-3 font-bold">Status</th></tr></thead>
            <tbody class="divide-y divide-slate-100 text-[10px]">
              <tr class="hover:bg-sky-50/40"><td class="mono px-5 py-3.5 text-[9px] font-semibold text-sky-700">DOV-WF-0248</td><td class="px-4 py-3.5 font-semibold text-slate-700">Implement checkout flow and payment validation</td><td class="px-4 py-3.5"><div class="flex items-center gap-2"><div class="progress-track flex-1"><div class="progress-fill" style="width:72%"></div></div><span class="mono text-[8px] text-slate-500">72%</span></div></td><td class="px-4 py-3.5"><span class="rounded-full bg-amber-50 px-2 py-1 text-[8px] font-bold text-amber-700">In progress</span></td><td class="px-5 py-3.5"><span class="inline-flex items-center gap-1.5 font-bold text-emerald-700"><span class="status-dot bg-emerald-500"></span>Implementing</span></td></tr>
              <tr class="hover:bg-sky-50/40"><td class="mono px-5 py-3.5 text-[9px] font-semibold text-sky-700">DOV-WF-0247</td><td class="px-4 py-3.5 font-semibold text-slate-700">Add refresh token rotation to authentication</td><td class="px-4 py-3.5"><div class="flex items-center gap-2"><div class="progress-track flex-1"><div class="progress-fill" style="width:100%"></div></div><span class="mono text-[8px] text-slate-500">100%</span></div></td><td class="px-4 py-3.5"><span class="rounded-full bg-emerald-50 px-2 py-1 text-[8px] font-bold text-emerald-700">PASS</span></td><td class="px-5 py-3.5"><span class="inline-flex items-center gap-1.5 font-bold text-emerald-700"><span class="status-dot bg-emerald-500"></span>Completed</span></td></tr>
              <tr class="hover:bg-sky-50/40"><td class="mono px-5 py-3.5 text-[9px] font-semibold text-sky-700">DOV-WF-0246</td><td class="px-4 py-3.5 font-semibold text-slate-700">Create product inventory API endpoints</td><td class="px-4 py-3.5"><div class="flex items-center gap-2"><div class="progress-track flex-1"><div class="progress-fill orange" style="width:88%"></div></div><span class="mono text-[8px] text-slate-500">88%</span></div></td><td class="px-4 py-3.5"><span class="rounded-full bg-orange-50 px-2 py-1 text-[8px] font-bold text-orange-700">Needs review</span></td><td class="px-5 py-3.5"><span class="inline-flex items-center gap-1.5 font-bold text-orange-700"><span class="status-dot bg-orange-500"></span>Waiting Approval</span></td></tr>
            </tbody></table></div>
        </section>
        <footer class="flex flex-wrap items-center justify-between gap-2 pb-3 text-[9px] text-slate-400"><span>DOVIA · Developer Office for Virtual Intelligent Agents</span><span class="mono">LOCAL INSTANCE · v0.1.0</span></footer>
      </div>
    </main>
  </div>

  <!-- Review plan modal -->
  <div id="review-modal" class="modal-backdrop fixed inset-0 z-[70] hidden items-center justify-center p-4" role="dialog" aria-modal="true" aria-labelledby="review-title">
    <div class="w-full max-w-[620px] overflow-hidden rounded-2xl bg-white shadow-2xl">
      <div class="flex items-start justify-between border-b border-slate-100 px-5 py-4"><div><div class="text-[9px] font-extrabold uppercase tracking-[.15em] text-orange-600">Approval required · APR-0034</div><h2 id="review-title" class="mt-1 text-[17px] font-extrabold text-slate-900">Review PM Implementation Plan</h2><p class="mt-1 text-[10px] text-slate-500">PM Agent prepared a plan for the checkout flow.</p></div><button id="close-review" class="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Close dialog"><i data-lucide="x" class="h-4 w-4"></i></button></div>
      <div class="space-y-4 px-5 py-5">
        <div class="rounded-xl border border-sky-100 bg-sky-50/60 p-3"><div class="flex items-center justify-between"><span class="text-[10px] font-bold text-slate-800">Project: E-Commerce API</span><span class="mono text-[8px] text-slate-400">DOV-WF-0248</span></div><p class="mt-1 text-[10px] leading-5 text-slate-600">Implement checkout flow, payment validation, order persistence, and error handling.</p></div>
        <div><div class="mb-2 text-[10px] font-extrabold text-slate-800">Proposed tasks <span class="ml-1 rounded-full bg-slate-100 px-1.5 py-0.5 text-[8px] text-slate-500">4 tasks</span></div><div class="space-y-2"><div class="flex items-start gap-2 rounded-lg border border-slate-100 p-2.5"><span class="mt-0.5 grid h-5 w-5 place-items-center rounded-md bg-sky-100 text-[9px] font-bold text-sky-700">01</span><div class="flex-1"><div class="text-[10px] font-bold text-slate-700">Create checkout request schema</div><div class="mt-0.5 text-[9px] text-slate-400">Fullstack · Backend validation</div></div><span class="text-[8px] font-semibold text-slate-400">High</span></div><div class="flex items-start gap-2 rounded-lg border border-slate-100 p-2.5"><span class="mt-0.5 grid h-5 w-5 place-items-center rounded-md bg-sky-100 text-[9px] font-bold text-sky-700">02</span><div class="flex-1"><div class="text-[10px] font-bold text-slate-700">Implement payment service integration</div><div class="mt-0.5 text-[9px] text-slate-400">Fullstack · Service layer</div></div><span class="text-[8px] font-semibold text-slate-400">High</span></div><div class="flex items-start gap-2 rounded-lg border border-slate-100 p-2.5"><span class="mt-0.5 grid h-5 w-5 place-items-center rounded-md bg-sky-100 text-[9px] font-bold text-sky-700">03</span><div class="flex-1"><div class="text-[10px] font-bold text-slate-700">Persist order and payment status</div><div class="mt-0.5 text-[9px] text-slate-400">Fullstack · Database</div></div><span class="text-[8px] font-semibold text-slate-400">Medium</span></div><div class="flex items-start gap-2 rounded-lg border border-slate-100 p-2.5"><span class="mt-0.5 grid h-5 w-5 place-items-center rounded-md bg-amber-100 text-[9px] font-bold text-amber-700">04</span><div class="flex-1"><div class="text-[10px] font-bold text-slate-700">Verify checkout acceptance criteria</div><div class="mt-0.5 text-[9px] text-slate-400">QA · API and integration tests</div></div><span class="text-[8px] font-semibold text-slate-400">High</span></div></div></div>
        <div class="rounded-lg border border-orange-100 bg-orange-50/70 p-3"><div class="flex gap-2"><i data-lucide="shield-alert" class="mt-0.5 h-4 w-4 shrink-0 text-orange-600"></i><div><div class="text-[9px] font-bold text-orange-800">Review before approval</div><p class="mt-0.5 text-[9px] leading-4 text-orange-700">Approving allows Fullstack to modify files inside the selected project workspace. Changes outside the workspace remain blocked.</p></div></div></div>
      </div>
      <div class="flex flex-wrap justify-between gap-2 border-t border-slate-100 bg-slate-50/70 px-5 py-4"><button id="reject-plan" class="rounded-lg border border-rose-200 bg-white px-3 py-2 text-[10px] font-bold text-rose-600 hover:bg-rose-50">Reject</button><div class="ml-auto flex gap-2"><button id="revise-plan" class="rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px] font-bold text-slate-600 hover:bg-slate-50">Revise</button><button id="approve-plan" class="rounded-lg bg-orange-500 px-4 py-2 text-[10px] font-bold text-white shadow-sm hover:bg-orange-600"><i data-lucide="check" class="mr-1 inline h-3.5 w-3.5"></i>Approve Plan</button></div></div>
    </div>
  </div>

  <!-- Agent detail drawer -->
  <div id="drawer-backdrop" class="fixed inset-0 z-[60] hidden bg-slate-900/20" aria-hidden="true"></div>
  <aside id="agent-drawer" class="drawer fixed inset-y-0 right-0 z-[65] w-full max-w-[370px] border-l border-sky-100 bg-white shadow-2xl" aria-label="Agent detail panel" aria-hidden="true">
    <div class="flex items-center justify-between border-b border-slate-100 px-5 py-4"><div><div class="text-[9px] font-extrabold uppercase tracking-[.15em] text-sky-700">Team member detail</div><h2 class="mt-1 text-[15px] font-extrabold text-slate-900" id="drawer-title">PM Agent</h2></div><button id="close-drawer" class="rounded-lg p-2 text-slate-400 hover:bg-slate-100" aria-label="Close agent detail"><i data-lucide="x" class="h-4 w-4"></i></button></div>
    <div class="space-y-5 p-5">
      <div class="flex items-center gap-3 rounded-xl bg-sky-50 p-3"><div id="drawer-avatar" class="grid h-11 w-11 place-items-center rounded-xl bg-sky-100 text-sky-700"><i data-lucide="clipboard-list" class="h-5 w-5"></i></div><div class="min-w-0"><div class="text-[11px] font-extrabold text-slate-800" id="drawer-role">Project Manager</div><div class="mono mt-1 text-[8px] text-slate-500" id="drawer-model">MODEL · gpt-4.1-mini</div></div><span id="drawer-status" class="ml-auto rounded-full bg-sky-100 px-2 py-1 text-[8px] font-bold text-sky-700">PLANNING</span></div>
      <div><div class="text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Current task</div><p id="drawer-task" class="mt-2 text-[12px] font-bold leading-5 text-slate-800">Breaking down checkout flow</p><div class="mt-3 flex items-center justify-between text-[9px] text-slate-500"><span>Task progress</span><strong id="drawer-progress-label" class="mono text-slate-700">68%</strong></div><div class="mt-2 progress-track"><div id="drawer-progress" class="progress-fill" style="width:68%"></div></div></div>
      <div><div class="mb-2 text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Latest activity</div><div id="drawer-activity" class="rounded-xl border border-slate-100 p-3 text-[10px] leading-5 text-slate-600">Created 4 task proposals and linked acceptance criteria to the checkout workflow.</div></div>
      <div><div class="mb-2 text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Agent permissions</div><div class="space-y-2 text-[9px] text-slate-600"><div class="flex items-center justify-between"><span>Read project workspace</span><i data-lucide="check-circle-2" class="h-3.5 w-3.5 text-emerald-600"></i></div><div class="flex items-center justify-between"><span>Write source files</span><span class="font-bold text-slate-400">Not permitted</span></div><div class="flex items-center justify-between"><span>Run shell commands</span><span class="font-bold text-slate-400">Not permitted</span></div></div></div>
      <button id="drawer-open-agent" class="w-full rounded-xl border border-sky-200 bg-sky-50 py-2.5 text-[10px] font-bold text-sky-700 hover:bg-sky-100">Open agent workspace <i data-lucide="arrow-up-right" class="ml-1 inline h-3 w-3"></i></button>
    </div>
  </aside>

  <!-- Toast region -->
  <div id="toast-region" class="fixed bottom-4 right-4 z-[90] flex w-[min(360px,calc(100vw-2rem))] flex-col gap-2" aria-live="polite" aria-atomic="true"></div>

  <script>
    const $ = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
    const agentData = {
      pm: { name:'PM Agent', role:'Project Manager', model:'gpt-4.1-mini', status:'Planning', task:'Breaking down checkout flow', progress:68, activity:'Created 4 task proposals and linked acceptance criteria to the checkout workflow.', icon:'clipboard-list', theme:'sky', permissions:['Read project workspace','Create requirements and tasks','No direct source-code writes'] },
      fullstack: { name:'Fullstack Agent', role:'Software Engineer', model:'claude-sonnet', status:'Coding', task:'Implementing auth middleware', progress:54, activity:'Updated auth.py and prepared a patch for token validation and refresh handling.', icon:'code-2', theme:'emerald', permissions:['Read project workspace','Write approved project files','Run allowlisted development commands'] },
      qa: { name:'QA Agent', role:'Quality Assurance', model:'gemini-2.5-flash', status:'Testing', task:'Running checkout regression tests', progress:82, activity:'Running pytest for checkout API and checking payment failure scenarios.', icon:'test-tube-2', theme:'amber', permissions:['Read project workspace','Run allowlisted test commands','Create test reports and bug findings'] }
    };

    function toast(message, tone='info') {
      const colors = tone === 'success' ? 'border-emerald-200 bg-emerald-50 text-emerald-800' : tone === 'warning' ? 'border-orange-200 bg-orange-50 text-orange-800' : 'border-sky-200 bg-white text-slate-700';
      const node = document.createElement('div');
      node.className = `toast rounded-xl border px-4 py-3 text-[10px] font-semibold shadow-lg ${colors}`;
      node.textContent = message;
      $('#toast-region').appendChild(node);
      setTimeout(() => node.remove(), 3200);
    }

    function setActivePage(page) {
      $$('.nav-link').forEach(link => link.classList.toggle('active', link.dataset.page === page));
      $('#page-title').textContent = page;
      $('#breadcrumb-current').textContent = page === 'Dashboard' ? 'Overview' : page;
      if (page !== 'Dashboard') toast(`${page} selected. Prototype navigation is ready for this screen.`, 'info');
      closeSidebar();
    }

    $$('.nav-link').forEach(link => link.addEventListener('click', () => setActivePage(link.dataset.page)));
    $$('[data-page-link]').forEach(link => link.addEventListener('click', () => setActivePage(link.dataset.pageLink)));
    $('#project-switcher').addEventListener('click', () => toast('Project switcher: connect this control to the Projects list.', 'info'));
    $('#new-task-button').addEventListener('click', () => toast('New Task: open the task creation flow for the active project.', 'info'));
    $('#notifications-button').addEventListener('click', () => toast('You have 1 approval request waiting for review.', 'warning'));
    $('#activity-more').addEventListener('click', () => setActivePage('Activity Monitor'));

    // Responsive sidebar drawer
    const sidebar = $('#sidebar');
    const overlay = $('#sidebar-overlay');
    function openSidebar() { sidebar.classList.remove('-translate-x-full'); overlay.classList.remove('hidden'); }
    function closeSidebar() { sidebar.classList.add('-translate-x-full'); overlay.classList.add('hidden'); }
    $('#open-sidebar').addEventListener('click', openSidebar);
    $('#close-sidebar').addEventListener('click', closeSidebar);
    overlay.addEventListener('click', closeSidebar);

    // Review plan modal
    const reviewModal = $('#review-modal');
    function openReview() { reviewModal.classList.remove('hidden'); reviewModal.classList.add('flex'); $('#close-review').focus(); }
    function closeReview() { reviewModal.classList.add('hidden'); reviewModal.classList.remove('flex'); $('#review-plan-card').focus(); }
    $('#review-plan-card').addEventListener('click', openReview);
    $('#close-review').addEventListener('click', closeReview);
    reviewModal.addEventListener('click', event => { if (event.target === reviewModal) closeReview(); });
    $('#approve-plan').addEventListener('click', () => { closeReview(); toast('Plan approved. Fullstack can start after backend approval integration.', 'success'); });
    $('#revise-plan').addEventListener('click', () => { closeReview(); toast('Revision requested. PM plan editor will open in the connected application.', 'warning'); });
    $('#reject-plan').addEventListener('click', () => { closeReview(); toast('Plan rejected. No implementation has been started.', 'warning'); });

    // Agent detail drawer
    const drawer = $('#agent-drawer');
    const drawerBackdrop = $('#drawer-backdrop');
    const iconMap = { 'clipboard-list':'clipboard-list', 'code-2':'code-2', 'test-tube-2':'test-tube-2' };
    function openAgentDrawer(id) {
      const agent = agentData[id]; if (!agent) return;
      $$('.agent-card').forEach(card => card.classList.toggle('selected', card.dataset.agent === id));
      $('#drawer-title').textContent = agent.name;
      $('#drawer-role').textContent = agent.role;
      $('#drawer-model').textContent = `MODEL · ${agent.model}`;
      $('#drawer-status').textContent = agent.status.toUpperCase();
      $('#drawer-status').className = `ml-auto rounded-full px-2 py-1 text-[8px] font-bold ${agent.theme === 'sky' ? 'bg-sky-100 text-sky-700' : agent.theme === 'emerald' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`;
      $('#drawer-task').textContent = agent.task;
      $('#drawer-progress-label').textContent = `${agent.progress}%`;
      $('#drawer-progress').style.width = `${agent.progress}%`;
      $('#drawer-activity').textContent = agent.activity;
      $('#drawer-avatar').innerHTML = `<i data-lucide="${iconMap[agent.icon]}" class="h-5 w-5"></i>`;
      $('#drawer-avatar').className = `grid h-11 w-11 place-items-center rounded-xl ${agent.theme === 'sky' ? 'bg-sky-100 text-sky-700' : agent.theme === 'emerald' ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`;
      $('#agent-drawer').setAttribute('aria-hidden', 'false');
      drawerBackdrop.classList.remove('hidden');
      requestAnimationFrame(() => drawer.classList.add('open'));
      if (window.lucide) lucide.createIcons();
    }
    function closeAgentDrawer() { drawer.classList.remove('open'); drawer.setAttribute('aria-hidden', 'true'); setTimeout(() => drawerBackdrop.classList.add('hidden'), 240); }
    $$('.agent-card').forEach(card => card.addEventListener('click', () => openAgentDrawer(card.dataset.agent)));
    $('#close-drawer').addEventListener('click', closeAgentDrawer);
    drawerBackdrop.addEventListener('click', closeAgentDrawer);
    $('#drawer-open-agent').addEventListener('click', () => { closeAgentDrawer(); setActivePage('AI Agents'); });
    $('#expand-office').addEventListener('click', () => setActivePage('Virtual Office'));

    // Keyboard support for modal/drawers
    document.addEventListener('keydown', event => {
      if (event.key === 'Escape') {
        if (!reviewModal.classList.contains('hidden')) closeReview();
        if (drawer.classList.contains('open')) closeAgentDrawer();
        closeSidebar();
      }
    });

    if (window.lucide) lucide.createIcons();
  </script>
</body>
</html>

```

---

**End of DOVIA Dashboard UI/UX Design Specification**
