// DOVIA frontend application (Vanilla JS, no framework).
import { api, ApiError } from './api.js';
import { EventSocket } from './ws.js';
import { createRouter, parseHash, PAGE_BREADCRUMB, WORKFLOW_TABS } from './router.js';

// ---------------------------------------------------------------- state
const state = {
  projects: [],
  activeProjectId: localStorage.getItem('dovia.activeProject') || null,
  workflows: [],
  agents: [],
  providers: [],
  pendingApprovals: [],
  recentEvents: [],
  runtime: null,
  agentStatus: { pm: 'idle', fullstack: 'idle', qa: 'idle' },
  agentTasks: { pm: 'Menunggu penugasan', fullstack: 'Menunggu penugasan', qa: 'Menunggu penugasan' },
  agentProgress: { pm: 0, fullstack: 0, qa: 0 },
  selectedAgent: null,
  reviewApproval: null,
  currentView: 'Dashboard',
  workflowTab: 'runs',
  loading: false,
};

let activityFilter = 'all';

const folderPicker = {
  path: '', parent: null, home: '', selectable: false, reason: '',
  directories: [], loading: false, error: '', requestSeq: 0,
};

const STACK_PRESETS = [
  { id: '', label: '— Pilih preset stack —', stack: '', commands: [] },
  { id: 'web-react-vite', label: 'Web · React + Vite', stack: 'React + Vite', commands: ['npm install', 'npm test', 'npm run build'] },
  { id: 'web-next', label: 'Web · Next.js', stack: 'Next.js', commands: ['npm install', 'npm test', 'npm run build'] },
  { id: 'web-fastapi', label: 'Web/API · Python FastAPI', stack: 'Python · FastAPI', commands: ['python -m pytest -q'] },
  { id: 'mobile-flutter', label: 'Mobile · Flutter', stack: 'Flutter / Dart', commands: ['flutter test', 'flutter analyze'] },
  { id: 'mobile-react-native', label: 'Mobile · React Native / Expo', stack: 'React Native / Expo', commands: ['npm install', 'npm test'] },
  { id: 'desktop-electron', label: 'Desktop · Electron', stack: 'Electron', commands: ['npm install', 'npm test', 'npm run build'] },
  { id: 'desktop-tauri', label: 'Desktop · Tauri', stack: 'Tauri / Rust Desktop', commands: ['cargo test --manifest-path src-tauri/Cargo.toml', 'npm install', 'npm test'] },
  { id: 'desktop-python', label: 'Desktop · Python GUI', stack: 'Python GUI (Tkinter/PySide)', commands: ['python -m pytest -q'] },
];

let projectDetection = null;

const AGENT_META = {
  pm: { name: 'PM Agent', role: 'Project Manager', icon: 'clipboard-list', cls: 'bg-sky-100 text-sky-700' },
  fullstack: { name: 'Fullstack Agent', role: 'Software Engineer', icon: 'code-2', cls: 'bg-emerald-100 text-emerald-700' },
  qa: { name: 'QA Agent', role: 'Quality Assurance', icon: 'test-tube-2', cls: 'bg-amber-100 text-amber-700' },
};

const STATUS_META = {
  idle: { label: 'Idle', cls: 'bg-slate-100 text-slate-600' },
  planning: { label: 'Planning', cls: 'bg-sky-50 text-sky-700' },
  thinking: { label: 'Thinking', cls: 'bg-violet-50 text-violet-700' },
  coding: { label: 'Coding', cls: 'bg-emerald-50 text-emerald-700' },
  testing: { label: 'Testing', cls: 'bg-amber-50 text-amber-700' },
  fixing: { label: 'Fixing', cls: 'bg-orange-50 text-orange-700' },
  waiting_approval: { label: 'Waiting Approval', cls: 'bg-violet-50 text-violet-700' },
  working: { label: 'Working', cls: 'bg-sky-50 text-sky-700' },
  success: { label: 'Success', cls: 'bg-emerald-50 text-emerald-700' },
  error: { label: 'Error', cls: 'bg-rose-50 text-rose-700' },
  disabled: { label: 'Disabled', cls: 'bg-slate-100 text-slate-500' },
};

const WORKFLOW_STATUS = {
  draft: ['Draft', 'bg-slate-100 text-slate-600'],
  validating: ['Validating', 'bg-sky-50 text-sky-700'],
  planning: ['Planning', 'bg-sky-50 text-sky-700'],
  awaiting_approval: ['Waiting Approval', 'bg-violet-50 text-violet-700'],
  scheduled: ['Scheduled', 'bg-sky-50 text-sky-700'],
  implementing: ['Implementing', 'bg-emerald-50 text-emerald-700'],
  implementation_review: ['Review', 'bg-emerald-50 text-emerald-700'],
  testing: ['Testing', 'bg-amber-50 text-amber-700'],
  fixing: ['Fixing', 'bg-orange-50 text-orange-700'],
  paused: ['Paused', 'bg-slate-100 text-slate-600'],
  blocked: ['Blocked', 'bg-rose-50 text-rose-700'],
  completed: ['Completed', 'bg-emerald-50 text-emerald-700'],
  completed_with_waiver: ['Completed (Waiver)', 'bg-emerald-50 text-emerald-700'],
  failed: ['Failed', 'bg-rose-50 text-rose-700'],
  cancelled: ['Cancelled', 'bg-slate-100 text-slate-500'],
};

const TASK_COLUMNS = [
  ['todo', 'Todo'], ['in_progress', 'In Progress'], ['done', 'Done'], ['failed', 'Failed'], ['blocked', 'Blocked'],
];

// ---------------------------------------------------------------- helpers
function esc(value) {
  return String(value ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function refreshIcons() { if (window.lucide) window.lucide.createIcons(); }
function fmtTime(ts) {
  if (!ts) return '—';
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return String(ts);
  return d.toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', hour12: false });
}
function statusBadge(status) {
  const m = STATUS_META[status] || { label: status, cls: 'bg-slate-100 text-slate-600' };
  return `<span class="rounded-full px-2 py-1 text-[8px] font-bold ${m.cls}">${esc(m.label)}</span>`;
}
function workflowBadge(status) {
  const m = WORKFLOW_STATUS[status] || [status, 'bg-slate-100 text-slate-600'];
  return `<span class="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[8px] font-bold ${m[1]}">${esc(m[0])}</span>`;
}
function activeProject() {
  return state.projects.find((p) => p.id === state.activeProjectId) || state.projects[0] || null;
}
function toast(message, { type = 'info', ms = 4200 } = {}) {
  const region = document.getElementById('toast-region');
  const colors = { info: 'border-sky-200 bg-white text-slate-700', success: 'border-emerald-200 bg-emerald-50 text-emerald-800', error: 'border-rose-200 bg-rose-50 text-rose-800', warning: 'border-orange-200 bg-orange-50 text-orange-800' };
  const el = document.createElement('div');
  el.className = `toast rounded-xl border px-3.5 py-2.5 text-[10px] font-semibold shadow-lg ${colors[type] || colors.info}`;
  el.setAttribute('role', 'status');
  el.textContent = message;
  region.appendChild(el);
  setTimeout(() => { el.remove(); }, ms);
}
async function withLoading(btn, fn) {
  if (!btn) return fn();
  const original = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = `<span class="spinner"></span>`;
  try { return await fn(); }
  finally { btn.disabled = false; btn.innerHTML = original; refreshIcons(); }
}
function errorMessage(err) {
  if (err instanceof ApiError) return err.message;
  return err && err.message ? err.message : 'Terjadi kesalahan';
}

// ---------------------------------------------------------------- data loading
async function loadAll() {
  try {
    const [status, projects, agents, workflows, providers, approvals, events] = await Promise.all([
      api.get('/api/status'),
      api.get('/api/projects'),
      api.get('/api/agents'),
      api.get('/api/workflows'),
      api.get('/api/providers'),
      api.get('/api/approvals?status=pending'),
      api.get('/api/events?limit=40'),
    ]);
    state.runtime = status;
    state.projects = projects;
    state.agents = agents;
    state.providers = providers;
    state.workflows = workflows;
    state.pendingApprovals = approvals;
    state.recentEvents = events;
    if (!state.activeProjectId || !projects.some((p) => p.id === state.activeProjectId)) {
      state.activeProjectId = (projects[0] && projects[0].id) || null;
      if (state.activeProjectId) localStorage.setItem('dovia.activeProject', state.activeProjectId);
    }
    deriveAgentState();
    renderShell();
  } catch (err) {
    toast(`Gagal memuat data: ${errorMessage(err)}`, { type: 'error' });
  }
}

async function refreshData({ light = false } = {}) {
  try {
    const [workflows, approvals, events, status, agents, providers] = await Promise.all([
      api.get('/api/workflows'),
      api.get('/api/approvals?status=pending'),
      api.get('/api/events?limit=40'),
      api.get('/api/status'),
      api.get('/api/agents'),
      api.get('/api/providers'),
    ]);
    state.workflows = workflows;
    state.pendingApprovals = approvals;
    state.recentEvents = events;
    state.runtime = status;
    state.agents = agents;
    state.providers = providers;
    deriveAgentState();
    renderShell();
    // Periodic/event refreshes must not blow away views with local UI state
    // (forms, folder picker, code diff, agent config). Only live status views re-render.
    if (light && !LIGHT_RERENDER_VIEWS.has(state.currentView)) return;
    renderCurrentView();
  } catch (err) {
    if (!light) toast(`Refresh gagal: ${errorMessage(err)}`, { type: 'warning' });
  }
}

const LIGHT_RERENDER_VIEWS = new Set(['Dashboard', 'Workflows']);

function deriveAgentState() {
  const status = { pm: 'idle', fullstack: 'idle', qa: 'idle' };
  const tasks = { pm: 'Menunggu penugasan', fullstack: 'Menunggu penugasan', qa: 'Menunggu penugasan' };
  const progress = { pm: 0, fullstack: 0, qa: 0 };
  // Most recent non-terminal workflow wins
  const active = [...state.workflows].find((w) => !['completed', 'cancelled', 'failed'].includes(w.status));
  if (active) {
    const statusMap = {
      draft: ['pm', 'thinking'], validating: ['pm', 'thinking'], planning: ['pm', 'planning'],
      awaiting_approval: ['pm', 'waiting_approval'], scheduled: ['fullstack', 'idle'],
      implementing: ['fullstack', 'coding'], implementation_review: ['fullstack', 'coding'],
      testing: ['qa', 'testing'], fixing: ['fullstack', 'fixing'], blocked: ['qa', 'error'],
      paused: ['pm', 'idle'],
    };
    const hit = statusMap[active.status];
    if (hit) status[hit[0]] = hit[1];
    progress.pm = active.status === 'awaiting_approval' || active.status === 'planning' ? Math.max(active.progress, 15) : 100;
    const inProgress = (active.tasks || []).find((t) => t.status === 'in_progress');
    const doneTask = (active.tasks || []).filter((t) => t.status === 'done').length;
    if (active.status === 'implementing' || active.status === 'fixing') {
      tasks.fullstack = inProgress ? inProgress.title : 'Mengerjakan task implementasi';
      progress.fullstack = active.progress;
    }
    if (active.status === 'testing' || active.status === 'fixing' || active.status === 'blocked') {
      tasks.qa = 'Menjalankan verifikasi QA';
      progress.qa = active.progress;
    }
    if (active.status === 'planning' || active.status === 'awaiting_approval') {
      tasks.pm = active.status === 'awaiting_approval' ? 'Rencana menunggu approval pengguna' : 'Menyusun rencana implementasi';
    }
    if (active.status === 'completing') status.qa = 'success';
    if ((active.tasks || []).length && active.status === 'implementing') {
      tasks.qa = `Menunggu ${(active.tasks || []).filter((t) => t.status !== 'done').length} task selesai`;
    }
    if (active.status === 'completed') { status.qa = 'success'; tasks.qa = 'Semua verifikasi lulus'; progress.qa = 100; }
  }
  for (const role of ['pm', 'fullstack', 'qa']) {
    const cfg = state.agents.find((a) => a.role === role);
    if (cfg && !cfg.enabled) status[role] = 'disabled';
  }
  state.agentStatus = status;
  state.agentTasks = tasks;
  state.agentProgress = progress;
}

// ---------------------------------------------------------------- shell render
function renderShell() {
  const project = activeProject();
  const projectName = project ? project.name : 'Belum ada project';
  const projectId = project ? project.id : '—';
  const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
  setText('sidebar-project-name', projectName);
  setText('sidebar-project-id', projectId);
  setText('header-project', projectName);
  setText('greeting-date', new Date().toLocaleDateString('id-ID', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' }));
  setText('runtime-address', state.runtime ? `127.0.0.1:${state.runtime.port}` : location.host);
  setText('runtime-label', state.runtime ? 'Runtime: Online' : 'Runtime: Offline');
  setText('version-label', state.runtime ? `v${state.runtime.version}` : 'v0.1.0');
  const dot = document.getElementById('runtime-dot');
  if (dot) dot.className = `status-dot ${state.runtime ? 'bg-emerald-500' : 'bg-rose-500'}`;
  const notifDot = document.getElementById('notif-dot');
  if (notifDot) notifDot.classList.toggle('hidden', state.pendingApprovals.length === 0);
  // Header workflow status
  const active = [...state.workflows].find((w) => !['completed', 'cancelled'].includes(w.status)) || state.workflows[0];
  const statusText = active ? (WORKFLOW_STATUS[active.status] || [active.status])[0] : 'Idle';
  setText('header-status-text', `Status: ${statusText}`);
  setText('active-workflow-id', active ? active.id : '—');
  // Metrics
  renderMetrics();
}

function renderMetrics() {
  const setText = (id, value) => { const el = document.getElementById(id); if (el) el.textContent = value; };
  const wfs = state.workflows;
  const activeCount = wfs.filter((w) => !['completed', 'cancelled', 'failed'].includes(w.status)).length;
  const running = wfs.filter((w) => ['planning', 'implementing', 'testing', 'fixing', 'scheduled', 'validating'].includes(w.status)).length;
  const queued = Math.max(0, activeCount - running);
  setText('metric-active', String(activeCount).padStart(2, '0'));
  setText('metric-active-sub', `${running} running · ${queued} queued`);
  setText('metric-projects', `Across ${state.projects.length} project${state.projects.length === 1 ? '' : 's'}`);
  const doneTasks = wfs.reduce((sum, w) => sum + (w.tasks || []).filter((t) => t.status === 'done').length, 0);
  setText('metric-done', String(doneTasks).padStart(2, '0'));
  const completedWf = wfs.filter((w) => w.status === 'completed').length;
  setText('metric-done-sub', `${completedWf} workflow selesai`);
  setText('metric-approval', String(state.pendingApprovals.length).padStart(2, '0'));
  setText('metric-approval-sub', state.pendingApprovals.length ? 'Action required' : 'All clear');
  const runtimeName = state.providers.find((p) => p.enabled)?.name || (state.runtime ? 'Local Runtime' : 'Offline');
  setText('metric-runtime', state.runtime ? 'Local' : 'Offline');
  setText('metric-runtime-sub', state.runtime ? '● Connected' : '● Offline');
  setText('metric-runtime-detail', `${runtimeName} · ${state.agents.length} agents · ${state.providers.length} provider`);
}

// ---------------------------------------------------------------- dashboard dynamic parts
function renderAgentStrip() {
  const container = document.getElementById('agent-strip');
  if (!container) return;
  container.innerHTML = Object.entries(AGENT_META).map(([role, meta]) => {
    const status = state.agentStatus[role] || 'idle';
    const cfg = state.agents.find((a) => a.role === role);
    const selected = state.selectedAgent === role ? ' selected' : '';
    return `
      <button class="agent-card surface rounded-2xl p-3 text-left${selected}" data-agent="${role}">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <span class="grid h-8 w-8 place-items-center rounded-xl ${meta.cls}"><i data-lucide="${meta.icon}" class="h-4 w-4"></i></span>
            <span><span class="block text-[10px] font-extrabold text-slate-800">${meta.name}</span><span class="block text-[8px] text-slate-400">${meta.role}</span></span>
          </div>
          ${statusBadge(status)}
        </div>
        <div class="mt-3 border-t border-slate-100 pt-2.5">
          <div class="text-[8px] uppercase tracking-wider text-slate-400">Model</div>
          <div class="mono mt-1 truncate text-[9px] text-slate-600">${esc(cfg ? cfg.model : 'belum dikonfigurasi')}</div>
          <div class="mt-2 truncate text-[9px] font-semibold text-slate-700">${esc(state.agentTasks[role] || '—')}</div>
        </div>
      </button>`;
  }).join('');
  refreshIcons();
}

function renderActivityFeed() {
  const list = document.getElementById('activity-list');
  if (!list) return;
  const events = state.recentEvents.filter((e) => ['agent.activity', 'agent.status_changed', 'approval.required', 'qa.completed', 'workflow.status_changed', 'workflow.completed', 'task.status_changed'].includes(e.type));
  const recent = events.slice(-6).reverse();
  if (!recent.length) {
    list.innerHTML = `<div class="rounded-xl border border-dashed border-slate-200 p-4 text-center text-[10px] text-slate-400">Belum ada aktivitas. Buat task baru untuk memulai.</div>`;
    return;
  }
  const icons = {
    'agent.activity': ['activity', 'bg-sky-50 text-sky-700'],
    'agent.status_changed': ['bot', 'bg-emerald-50 text-emerald-700'],
    'approval.required': ['file-check-2', 'bg-violet-50 text-violet-700'],
    'qa.completed': ['test-tube-2', 'bg-amber-50 text-amber-700'],
    'workflow.status_changed': ['workflow', 'bg-sky-50 text-sky-700'],
    'workflow.completed': ['check-check', 'bg-emerald-50 text-emerald-700'],
    'task.status_changed': ['git-commit-horizontal', 'bg-slate-100 text-slate-600'],
  };
  list.innerHTML = recent.map((e) => {
    const [ic, cls] = icons[e.type] || ['activity', 'bg-slate-100 text-slate-600'];
    const text = describeEvent(e);
    return `<div class="activity-item flex gap-3 py-3 first:pt-0">
      <div class="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg ${cls}"><i data-lucide="${ic}" class="h-3.5 w-3.5"></i></div>
      <div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700">${text}</div>
      <div class="mono mt-1 text-[8px] text-slate-400">${esc(fmtTime(e.timestamp))} · ${esc(e.workflow_id || e.event_id || '')}</div></div>
    </div>`;
  }).join('');
  refreshIcons();
}

function describeEvent(e) {
  const role = e.agent_role ? (AGENT_META[e.agent_role]?.name || e.agent_role) : 'Workspace';
  const p = e.payload || {};
  switch (e.type) {
    case 'agent.activity': return `<span class="font-bold">${esc(role)}</span> ${esc(p.activity || 'aktif')}`;
    case 'agent.status_changed': return `<span class="font-bold">${esc(role)}</span> berstatus <span class="font-semibold">${esc((STATUS_META[p.status] || { label: p.status }).label)}</span>`;
    case 'approval.required': return `<span class="font-bold">PM Agent</span> menunggu persetujuan rencana`;
    case 'qa.completed': return `<span class="font-bold">QA Agent</span> verdict <span class="font-semibold">${esc(String(p.verdict || '').toUpperCase())}</span> — ${esc(p.summary || '')}`;
    case 'workflow.status_changed': return `Workflow berubah ke <span class="font-semibold">${esc(p.status || '')}</span>`;
    case 'workflow.completed': return `Workflow selesai: ${esc(String(p.summary || '').slice(0, 80))}`;
    case 'task.status_changed': return `Task <span class="font-semibold">${esc(p.title || '')}</span> → ${esc(p.status || '')}`;
    case 'workflow.progress': return `Progress workflow: ${esc(p.progress ?? 0)}%`;
    case 'workflow.error': return `<span class="font-bold text-rose-600">Error</span> ${esc(p.safe_message || p.code || '')}`;
    default: return esc(e.type);
  }
}

function renderWorkflowTable() {
  const tbody = document.getElementById('workflow-table-body');
  if (!tbody) return;
  const rows = [...state.workflows].slice(0, 5);
  if (!rows.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="px-5 py-8 text-center text-[10px] text-slate-400">Belum ada workflow. Klik <span class="font-bold">+ New Task</span> untuk memulai.</td></tr>`;
    return;
  }
  tbody.innerHTML = rows.map((w) => {
    const qa = (w.qa_reports || []).slice(-1)[0];
    const verdict = qa ? `<span class="rounded-full px-2 py-1 text-[8px] font-bold ${qa.verdict === 'pass' ? 'bg-emerald-50 text-emerald-700' : qa.verdict === 'fail' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'}">${esc(String(qa.verdict).toUpperCase())}</span>` : `<span class="text-[9px] text-slate-400">—</span>`;
    return `<tr class="hover:bg-sky-50/40">
      <td class="mono px-5 py-3.5 text-[9px] font-semibold text-sky-700">${esc(w.id)}</td>
      <td class="px-4 py-3.5 font-semibold text-slate-700"><button class="text-left hover:text-sky-700" data-open-workflow="${esc(w.id)}">${esc(w.prompt.slice(0, 90))}${w.prompt.length > 90 ? '…' : ''}</button></td>
      <td class="px-4 py-3.5"><div class="flex items-center gap-2"><div class="progress-track flex-1"><div class="progress-fill${w.status === 'blocked' || w.status === 'failed' ? ' orange' : ''}" style="width:${Math.max(0, Math.min(100, w.progress || 0))}%"></div></div><span class="mono text-[8px] text-slate-500">${w.progress || 0}%</span></div></td>
      <td class="px-4 py-3.5">${verdict}</td>
      <td class="px-5 py-3.5">${workflowBadge(w.status)}</td>
    </tr>`;
  }).join('');
}

function renderDashboard() {
  renderMetrics();
  renderAgentStrip();
  renderActivityFeed();
  renderWorkflowTable();
}

// ---------------------------------------------------------------- agent drawer
function openAgentDrawer(role) {
  state.selectedAgent = role;
  const meta = AGENT_META[role];
  if (!meta) return;
  const cfg = state.agents.find((a) => a.role === role) || {};
  const status = state.agentStatus[role] || 'idle';
  document.getElementById('drawer-title').textContent = meta.name;
  document.getElementById('drawer-body').innerHTML = `
    <div class="flex items-center gap-3 rounded-xl bg-sky-50 p-3">
      <div class="grid h-11 w-11 place-items-center rounded-xl ${meta.cls}"><i data-lucide="${meta.icon}" class="h-5 w-5"></i></div>
      <div class="min-w-0"><div class="text-[11px] font-extrabold text-slate-800">${meta.role}</div><div class="mono mt-1 text-[8px] text-slate-500">MODEL · ${esc(cfg.model || '—')}</div></div>
      <span class="ml-auto">${statusBadge(status)}</span>
    </div>
    <div><div class="text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Current task</div>
      <p class="mt-2 text-[12px] font-bold leading-5 text-slate-800">${esc(state.agentTasks[role] || '—')}</p>
      <div class="mt-3 flex items-center justify-between text-[9px] text-slate-500"><span>Task progress</span><strong class="mono text-slate-700">${state.agentProgress[role] || 0}%</strong></div>
      <div class="mt-2 progress-track"><div class="progress-fill" style="width:${state.agentProgress[role] || 0}%"></div></div>
    </div>
    <div><div class="mb-2 text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Latest activity</div>
      <div class="rounded-xl border border-slate-100 p-3 text-[10px] leading-5 text-slate-600">${esc(agentLatestActivity(role))}</div>
    </div>
    <div><div class="mb-2 text-[9px] font-extrabold uppercase tracking-[.13em] text-slate-400">Workspace guardrails</div>
      <div class="space-y-2 rounded-xl border border-slate-100 p-3 text-[9px] text-slate-600">
        <div class="flex items-center justify-between gap-2"><span>File hanya di folder project</span><i data-lucide="check-circle-2" class="h-3.5 w-3.5 shrink-0 text-emerald-600"></i></div>
        <div class="flex items-center justify-between gap-2"><span>Command mengikuti allowlist project</span><i data-lucide="check-circle-2" class="h-3.5 w-3.5 shrink-0 text-emerald-600"></i></div>
        <div class="flex items-center justify-between gap-2"><span>Edit file setelah approval rencana</span><i data-lucide="check-circle-2" class="h-3.5 w-3.5 shrink-0 text-emerald-600"></i></div>
      </div>
    </div>
    <button id="drawer-open-agent" class="w-full rounded-xl border border-sky-200 bg-sky-50 py-2.5 text-[10px] font-bold text-sky-700 hover:bg-sky-100">Open agent workspace <i data-lucide="arrow-up-right" class="ml-1 inline h-3 w-3"></i></button>`;
  const drawer = document.getElementById('agent-drawer');
  drawer.classList.add('open');
  drawer.setAttribute('aria-hidden', 'false');
  document.getElementById('drawer-backdrop').classList.remove('hidden');
  refreshIcons();
  document.getElementById('drawer-open-agent')?.addEventListener('click', () => {
    closeAgentDrawer();
    router.navigate('AI Agents');
  });
  renderAgentStrip();
}

function agentLatestActivity(role) {
  const ev = [...state.recentEvents].reverse().find((e) => e.agent_role === role && e.type === 'agent.activity');
  return ev ? describeEvent(ev).replace(/<[^>]+>/g, '') : 'Belum ada aktivitas terbaru.';
}

function closeAgentDrawer() {
  const drawer = document.getElementById('agent-drawer');
  drawer.classList.remove('open');
  drawer.setAttribute('aria-hidden', 'true');
  document.getElementById('drawer-backdrop').classList.add('hidden');
  state.selectedAgent = null;
  renderAgentStrip();
}

// ---------------------------------------------------------------- modals
function openModal(id) {
  const m = document.getElementById(id);
  if (!m) return;
  m.classList.remove('hidden'); m.classList.add('flex');
  const focusable = m.querySelector('input:not([type="hidden"]):not([disabled]), select:not([disabled]), textarea:not([disabled]), button:not([disabled])');
  focusable && focusable.focus();
}
function closeModal(id) {
  const m = document.getElementById(id);
  if (!m) return;
  m.classList.add('hidden'); m.classList.remove('flex');
}

// ---------------------------------------------------------------- folder picker
function folderPickerBreadcrumb(path) {
  if (!path) return [];
  if (path.startsWith('/')) {
    const crumbs = [{ label: '/', path: '/' }];
    let acc = '';
    for (const seg of path.split('/').filter(Boolean)) {
      acc += '/' + seg;
      crumbs.push({ label: seg, path: acc });
    }
    return crumbs;
  }
  const win = path.replace(/\\/g, '/').match(/^([A-Za-z]:)(\/.*)?$/);
  if (win) {
    const crumbs = [{ label: `${win[1]}\\`, path: `${win[1]}\\` }];
    let acc = win[1];
    for (const seg of (win[2] || '').split('/').filter(Boolean)) {
      acc += '\\' + seg;
      crumbs.push({ label: seg, path: acc });
    }
    return crumbs;
  }
  return [{ label: path, path }];
}

function renderFolderPicker() {
  const pathEl = document.getElementById('folder-picker-current');
  const crumbEl = document.getElementById('folder-picker-breadcrumb');
  const listEl = document.getElementById('folder-picker-list');
  const statusEl = document.getElementById('folder-picker-status');
  const selectBtn = document.getElementById('folder-picker-select');
  const upBtn = document.getElementById('folder-picker-up');
  const homeBtn = document.getElementById('folder-picker-home');
  if (!listEl) return;

  if (pathEl) pathEl.textContent = folderPicker.path || 'Memuat…';
  if (crumbEl) {
    const crumbs = folderPickerBreadcrumb(folderPicker.path);
    crumbEl.innerHTML = crumbs.map((c, i) => `${i ? '<i data-lucide="chevron-right" class="h-3 w-3 shrink-0 text-slate-300"></i>' : ''}<button type="button" class="max-w-[160px] shrink-0 truncate rounded px-1.5 py-1 hover:bg-sky-100" data-folder-path="${esc(c.path)}" title="${esc(c.path)}">${esc(c.label)}</button>`).join('');
  }
  if (upBtn) upBtn.disabled = !folderPicker.parent || folderPicker.loading;
  if (homeBtn) homeBtn.disabled = !folderPicker.home || folderPicker.path === folderPicker.home || folderPicker.loading;
  if (statusEl) {
    if (folderPicker.error) statusEl.innerHTML = `<span class="text-rose-600">${esc(folderPicker.error)}</span>`;
    else if (folderPicker.loading) statusEl.textContent = 'Memuat daftar folder…';
    else if (!folderPicker.selectable) statusEl.innerHTML = `<span class="text-amber-700">Tidak dapat dipilih: ${esc(folderPicker.reason || 'folder ini dibatasi')}</span>`;
    else statusEl.textContent = 'Pilih folder ini atau masuk ke subfolder.';
  }
  if (selectBtn) {
    const enabled = !folderPicker.loading && folderPicker.selectable && Boolean(folderPicker.path);
    selectBtn.disabled = !enabled;
    selectBtn.className = `rounded-lg px-4 py-2 text-[10px] font-bold text-white ${enabled ? 'bg-orange-500 hover:bg-orange-600' : 'cursor-not-allowed bg-slate-300'}`;
  }
  if (listEl) {
    if (folderPicker.loading) {
      listEl.innerHTML = '<div class="flex items-center justify-center gap-2 px-3 py-8 text-[10px] text-slate-400"><span class="spinner"></span>Memuat folder…</div>';
    } else if (folderPicker.error) {
      listEl.innerHTML = '<div class="px-3 py-8 text-center text-[10px] text-rose-500">Daftar folder tidak dapat dimuat.</div>';
    } else if (!folderPicker.directories.length) {
      listEl.innerHTML = '<div class="px-3 py-8 text-center text-[10px] text-slate-400">Tidak ada subfolder di sini.</div>';
    } else {
      listEl.innerHTML = folderPicker.directories.map((d) => `<button type="button" class="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-[10px] font-semibold text-slate-700 hover:bg-sky-50" data-folder-path="${esc(d.path)}"><i data-lucide="folder" class="h-3.5 w-3.5 shrink-0 text-sky-500"></i><span class="truncate">${esc(d.name)}</span><i data-lucide="chevron-right" class="ml-auto h-3 w-3 shrink-0 text-slate-300"></i></button>`).join('');
    }
  }
  refreshIcons();
}

async function loadFolderPicker(path = '', { fallback = false } = {}) {
  const seq = ++folderPicker.requestSeq;
  folderPicker.loading = true;
  folderPicker.error = '';
  renderFolderPicker();
  try {
    const query = path ? `?path=${encodeURIComponent(path)}` : '';
    const data = await api.get(`/api/fs/directories${query}`);
    if (seq !== folderPicker.requestSeq) return false;
    folderPicker.path = data.path || '';
    folderPicker.parent = data.parent || null;
    folderPicker.home = data.home || '';
    folderPicker.selectable = Boolean(data.selectable);
    folderPicker.reason = data.reason || '';
    folderPicker.directories = Array.isArray(data.directories) ? data.directories : [];
    folderPicker.loading = false;
    folderPicker.error = '';
    renderFolderPicker();
    return true;
  } catch (err) {
    if (seq !== folderPicker.requestSeq) return false;
    if (path && !fallback) return loadFolderPicker('', { fallback: true });
    folderPicker.loading = false;
    folderPicker.directories = [];
    folderPicker.error = errorMessage(err);
    renderFolderPicker();
    return false;
  }
}

function openFolderPicker() {
  const input = document.getElementById('project-workspace-path');
  const initial = input ? input.value.trim() : '';
  folderPicker.path = initial;
  folderPicker.parent = null;
  folderPicker.home = '';
  folderPicker.selectable = false;
  folderPicker.reason = '';
  folderPicker.directories = [];
  folderPicker.error = '';
  openModal('folder-picker-modal');
  loadFolderPicker(initial);
}

function selectFolderPickerCurrent() {
  if (folderPicker.loading || !folderPicker.selectable || !folderPicker.path) return;
  const input = document.getElementById('project-workspace-path');
  if (input) input.value = folderPicker.path;
  const nameInput = document.querySelector('#project-form input[name="name"]');
  if (nameInput && !nameInput.value.trim()) {
    const base = folderPicker.path.replace(/[\\/]+$/, '').split(/[\\/]/).pop();
    if (base) nameInput.value = base;
  }
  closeModal('folder-picker-modal');
  toast('Folder project dipilih.', { type: 'success', ms: 2200 });
  if (document.getElementById('project-form')) detectProjectStack({ apply: true });
}

// ---------------------------------------------------------- stack detection
function renderProjectDetection() {
  const box = document.getElementById('project-detection');
  if (!box) return;
  const data = projectDetection;
  if (!data) { box.classList.add('hidden'); box.innerHTML = ''; return; }
  const platformLabels = { web: 'Web', mobile: 'Mobile', desktop: 'Desktop', unknown: 'Platform belum pasti' };
  const platformCls = { web: 'bg-sky-100 text-sky-700', mobile: 'bg-violet-100 text-violet-700', desktop: 'bg-emerald-100 text-emerald-700', unknown: 'bg-slate-100 text-slate-600' }[data.platform] || 'bg-slate-100 text-slate-600';
  const cmds = data.suggested_commands || [];
  box.classList.remove('hidden');
  box.innerHTML = `
    <div class="flex flex-wrap items-center justify-between gap-2">
      <div class="flex flex-wrap items-center gap-2">
        <span class="rounded-full px-2 py-0.5 text-[8px] font-bold ${platformCls}">${esc(platformLabels[data.platform] || data.platform || 'unknown')}</span>
        <span class="text-[10px] font-extrabold text-slate-800">${esc(data.stack || 'Stack belum terdeteksi')}</span>
      </div>
      <button type="button" id="project-apply-detection" class="rounded-lg border border-sky-200 bg-white px-2 py-1 text-[8px] font-bold text-sky-700 hover:bg-sky-50">Terapkan saran</button>
    </div>
    <div class="mono mt-1.5 space-y-0.5 text-[9px] text-slate-600">${cmds.length ? cmds.map((c) => `<div>▸ ${esc(c)}</div>`).join('') : '<span class="text-slate-400">Belum ada command yang disarankan.</span>'}</div>
    ${(data.evidence || []).length ? `<div class="mt-1 text-[8px] text-slate-400">Bukti: ${esc((data.evidence || []).join(', '))}</div>` : ''}
    ${(data.hints || []).map((h) => `<div class="mt-1 text-[8px] text-amber-700">${esc(h)}</div>`).join('')}`;
  refreshIcons();
}

function applyProjectDetection(overwrite = true) {
  const data = projectDetection;
  const form = document.getElementById('project-form');
  if (!data || !form) return;
  const stackInput = form.elements.stack;
  const cmdInput = form.elements.allowed_commands;
  if (stackInput && data.stack && (overwrite || !stackInput.value.trim())) stackInput.value = data.stack;
  if (cmdInput && (data.suggested_commands || []).length && (overwrite || !cmdInput.value.trim())) {
    cmdInput.value = data.suggested_commands.join('\n');
  }
  if (overwrite) {
    const presetSel = document.getElementById('project-preset');
    if (presetSel) presetSel.value = '';
  }
}

async function detectProjectStack({ apply = false } = {}) {
  const input = document.getElementById('project-workspace-path');
  const path = input ? input.value.trim() : '';
  if (!path) { toast('Isi workspace path terlebih dahulu.', { type: 'info' }); return null; }
  const btn = document.getElementById('project-detect');
  if (btn) { btn.disabled = true; btn.textContent = 'Mendeteksi…'; }
  try {
    const data = await api.get(`/api/fs/project-detect?path=${encodeURIComponent(path)}`);
    projectDetection = data;
    if (apply) applyProjectDetection(false);
    renderProjectDetection();
    return data;
  } catch (err) {
    projectDetection = null;
    const box = document.getElementById('project-detection');
    if (box) {
      box.classList.remove('hidden');
      box.innerHTML = `<span class="text-rose-600">Deteksi gagal: ${esc(errorMessage(err))}</span>`;
    }
    return null;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Deteksi dari folder'; }
  }
}

async function openReviewModal(approvalId) {
  let approval = null;
  try {
    const approvals = await api.get('/api/approvals?status=pending');
    approval = approvalId ? approvals.find((a) => a.id === approvalId) : approvals[0];
  } catch (err) { toast(errorMessage(err), { type: 'error' }); return; }
  if (!approval) {
    const decided = await api.get('/api/approvals?status=').catch(() => []);
    const last = decided[0];
    if (last) {
      toast(`Tidak ada approval pending. Approval terakhir: ${last.id} (${last.status}).`, { type: 'info' });
    } else {
      toast('Belum ada rencana yang menunggu approval. Buat New Task terlebih dahulu.', { type: 'info' });
    }
    return;
  }
  state.reviewApproval = approval;
  const wf = state.workflows.find((w) => w.id === approval.workflow_id);
  document.getElementById('review-approval-label').textContent = `Approval required · ${approval.id}`;
  document.getElementById('review-subtitle').textContent = `PM Agent prepared a plan for "${approval.workflow_prompt ? approval.workflow_prompt.slice(0, 80) : ''}".`;
  const tasks = approval.tasks || [];
  const risks = (wf && wf.plan && wf.plan.risks) || [];
  const requirements = (wf && wf.plan && wf.plan.requirements) || [];
  document.getElementById('review-body').innerHTML = `
    <div class="rounded-xl border border-sky-100 bg-sky-50/60 p-3">
      <div class="flex items-center justify-between"><span class="text-[10px] font-bold text-slate-800">Project: ${esc(approval.project_name || '—')}</span><span class="mono text-[8px] text-slate-400">${esc(approval.workflow_id)}</span></div>
      <p class="mt-1 text-[10px] leading-5 text-slate-600">${esc(approval.workflow_prompt || '')}</p>
    </div>
    ${requirements.length ? `<div><div class="mb-2 text-[10px] font-extrabold text-slate-800">Requirements</div><ul class="list-disc space-y-1 pl-4 text-[10px] text-slate-600">${requirements.map((r) => `<li>${esc(r)}</li>`).join('')}</ul></div>` : ''}
    <div><div class="mb-2 text-[10px] font-extrabold text-slate-800">Proposed tasks <span class="ml-1 rounded-full bg-slate-100 px-1.5 py-0.5 text-[8px] text-slate-500">${tasks.length} tasks</span></div>
      <div class="space-y-2">${tasks.map((t, i) => `
        <div class="flex items-start gap-2 rounded-lg border border-slate-100 p-2.5">
          <span class="mt-0.5 grid h-5 w-5 place-items-center rounded-md ${t.owner_agent === 'qa' ? 'bg-amber-100 text-amber-700' : 'bg-sky-100 text-sky-700'} text-[9px] font-bold">${String(i + 1).padStart(2, '0')}</span>
          <div class="flex-1"><div class="text-[10px] font-bold text-slate-700">${esc(t.title)}</div><div class="mt-0.5 text-[9px] text-slate-400">${esc(AGENT_META[t.owner_agent]?.name || t.owner_agent)}</div></div>
          <span class="text-[8px] font-semibold text-slate-400">${esc(t.priority)}</span>
        </div>`).join('')}</div>
    </div>
    ${risks.length ? `<div><div class="mb-2 text-[10px] font-extrabold text-slate-800">Risks</div><ul class="list-disc space-y-1 pl-4 text-[9px] text-slate-500">${risks.map((r) => `<li>${esc(r)}</li>`).join('')}</ul></div>` : ''}
    <div class="rounded-lg border border-orange-100 bg-orange-50/70 p-3"><div class="flex gap-2"><i data-lucide="shield-alert" class="mt-0.5 h-4 w-4 shrink-0 text-orange-600"></i><div><div class="text-[9px] font-bold text-orange-800">Review before approval</div><p class="mt-0.5 text-[9px] leading-4 text-orange-700">Approving allows Fullstack to modify files inside the selected project workspace. Changes outside the workspace remain blocked.</p></div></div></div>`;
  document.getElementById('review-note').value = '';
  openModal('review-modal');
  refreshIcons();
}

async function submitDecision(kind, btn) {
  const approval = state.reviewApproval;
  if (!approval) return;
  const note = document.getElementById('review-note').value.trim();
  await withLoading(btn, async () => {
    try {
      const res = await api.post(`/api/workflows/${approval.workflow_id}/${kind}`, { note });
      closeModal('review-modal');
      const labels = { approve: 'Rencana disetujui — implementasi dijadwalkan.', revise: 'Permintaan revisi dikirim ke PM Agent.', reject: 'Rencana ditolak — workflow dibatalkan.' };
      toast(labels[kind], { type: kind === 'reject' ? 'warning' : 'success' });
      await refreshData();
      // reload until state settles
      setTimeout(() => refreshData({ light: true }), 1200);
      setTimeout(() => refreshData({ light: true }), 3000);
    } catch (err) {
      toast(`Aksi gagal: ${errorMessage(err)}`, { type: 'error' });
    }
  });
}

// ---------------------------------------------------------------- new task
function openNewTaskModal() {
  const select = document.getElementById('new-task-project');
  if (!state.projects.length) {
    toast('Buat project terlebih dahulu di menu Projects.', { type: 'warning' });
    router.navigate('Projects');
    return;
  }
  select.innerHTML = state.projects.map((p) => `<option value="${esc(p.id)}" ${p.id === state.activeProjectId ? 'selected' : ''}>${esc(p.name)}</option>`).join('');
  document.getElementById('new-task-prompt').value = '';
  openModal('new-task-modal');
}

async function submitNewTask(ev) {
  ev.preventDefault();
  const btn = document.getElementById('new-task-submit');
  const projectId = document.getElementById('new-task-project').value;
  const prompt = document.getElementById('new-task-prompt').value.trim();
  if (!projectId || prompt.length < 3) { toast('Pilih project dan tulis kebutuhan minimal 3 karakter.', { type: 'warning' }); return; }
  await withLoading(btn, async () => {
    try {
      const wf = await api.post('/api/workflows', { project_id: projectId, prompt });
      closeModal('new-task-modal');
      toast(`Workflow ${wf.id} dibuat. PM Agent sedang menyusun rencana…`, { type: 'success' });
      await refreshData({ light: true });
      // Poll until awaiting_approval (or terminal)
      let tries = 0;
      const timer = setInterval(async () => {
        tries += 1;
        try {
          const latest = await api.get(`/api/workflows/${wf.id}`);
          const idx = state.workflows.findIndex((w) => w.id === wf.id);
          if (idx >= 0) state.workflows[idx] = latest;
          if (latest.status === 'awaiting_approval') {
            clearInterval(timer);
            await refreshData({ light: true });
            toast('Rencana PM siap ditinjau.', { type: 'info' });
            openReviewModal();
          } else if (['failed', 'cancelled'].includes(latest.status)) {
            clearInterval(timer);
            toast(`Workflow ${latest.id}: ${latest.status}${latest.error_message ? ' — ' + latest.error_message : ''}`, { type: 'error', ms: 6000 });
            refreshData({ light: true });
          } else if (tries > 60) {
            clearInterval(timer);
            toast('PM masih menyusun rencana. Periksa Orchestration untuk status terbaru.', { type: 'info' });
          }
        } catch { /* keep polling */ }
      }, 1000);
    } catch (err) {
      toast(`Gagal membuat workflow: ${errorMessage(err)}`, { type: 'error' });
    }
  });
}

// ---------------------------------------------------------------- notifications
async function showNotifications() {
  try {
    const [approvals, events] = await Promise.all([api.get('/api/approvals?status=pending'), api.get('/api/events?limit=8')]);
    state.pendingApprovals = approvals;
    const items = [];
    approvals.forEach((a) => items.push(`<button class="w-full rounded-lg border border-orange-200 bg-orange-50 p-3 text-left" data-review-approval="${esc(a.id)}"><div class="text-[10px] font-bold text-orange-800">Approval diperlukan · ${esc(a.id)}</div><div class="mt-0.5 text-[9px] text-orange-700">${esc((a.workflow_prompt || '').slice(0, 80))}</div></button>`));
    const lastEvents = events.slice(-5).reverse();
    const html = `
      <div class="fixed inset-0 z-[68]" data-close-notif></div>
      <div class="fixed right-4 top-16 z-[69] w-[min(360px,calc(100vw-2rem))] rounded-2xl border border-sky-100 bg-white p-4 shadow-2xl" role="region" aria-label="Notifikasi">
        <div class="mb-2 flex items-center justify-between"><h3 class="text-[12px] font-extrabold text-slate-900">Notifications</h3><span class="text-[9px] text-slate-400">${approvals.length} pending</span></div>
        <div class="max-h-[50vh] space-y-2 overflow-y-auto">
          ${items.join('') || '<div class="rounded-lg border border-dashed border-slate-200 p-3 text-center text-[10px] text-slate-400">Tidak ada approval pending.</div>'}
          ${lastEvents.map((e) => `<div class="rounded-lg border border-slate-100 p-2.5 text-[9px] text-slate-600">${describeEvent(e)}<div class="mono mt-1 text-[8px] text-slate-400">${esc(fmtTime(e.timestamp))}</div></div>`).join('')}
        </div>
      </div>`;
    let panel = document.getElementById('notif-panel');
    if (panel) { panel.remove(); return; }
    panel = document.createElement('div');
    panel.id = 'notif-panel';
    panel.innerHTML = html;
    document.body.appendChild(panel);
    refreshIcons();
    panel.querySelector('[data-close-notif]')?.addEventListener('click', () => panel.remove());
    panel.querySelectorAll('[data-review-approval]').forEach((b) => b.addEventListener('click', () => { panel.remove(); openReviewModal(b.dataset.reviewApproval); }));
  } catch (err) { toast(errorMessage(err), { type: 'error' }); }
}

// ---------------------------------------------------------------- other views
function viewHeader(title, subtitle, action = '') {
  return `<div class="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 class="text-[20px] font-extrabold tracking-tight text-slate-900">${esc(title)}</h2><p class="mt-1 text-[11px] text-slate-500">${esc(subtitle)}</p></div>${action}</div>`;
}

function dataPolicyLabel(value) {
  return value === 'local_only' ? 'Hanya lokal (cloud diblokir)' : 'Lokal utama (cloud diizinkan)';
}

function renderProjectsView() {
  const el = document.getElementById('view-projects');
  if (!el) return;
  projectDetection = null;
  el.innerHTML = `
    ${viewHeader('Projects', 'Buat atau buka project lokal. Agent hanya dapat mengakses workspace yang disetujui.')}
    <div class="grid grid-cols-1 gap-4 xl:grid-cols-[1.1fr_0.9fr]">
      <div class="space-y-3">
        ${state.projects.length ? state.projects.map((p) => `
          <article class="surface rounded-2xl p-4 ${p.id === state.activeProjectId ? 'ring-2 ring-sky-200' : ''}">
            <div class="flex flex-wrap items-start justify-between gap-2">
              <div><div class="flex items-center gap-2"><h3 class="text-[13px] font-extrabold text-slate-900">${esc(p.name)}</h3>${p.id === state.activeProjectId ? '<span class="rounded-full bg-sky-50 px-2 py-0.5 text-[8px] font-bold text-sky-700">ACTIVE</span>' : ''}</div>
              <div class="mono mt-1 text-[8px] text-slate-400">${esc(p.id)}</div></div>
              <div class="flex gap-2"><button class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600 hover:bg-slate-50" data-select-project="${esc(p.id)}">Set active</button><button class="rounded-lg bg-sky-600 px-2.5 py-1.5 text-[9px] font-bold text-white hover:bg-sky-700" data-new-task-project="${esc(p.id)}">New Task</button></div>
            </div>
            <p class="mt-2 text-[10px] leading-5 text-slate-600">${esc(p.description || 'Tanpa deskripsi')}</p>
            <dl class="mt-3 grid grid-cols-1 gap-1.5 text-[9px] sm:grid-cols-2">
              <div><dt class="text-slate-400">Workspace</dt><dd class="mono truncate text-slate-600" title="${esc(p.workspace_path)}">${esc(p.workspace_path)}</dd></div>
              <div><dt class="text-slate-400">Stack</dt><dd class="text-slate-600">${esc(p.stack || '—')}</dd></div>
              <div><dt class="text-slate-400">Data policy</dt><dd class="text-slate-600">${esc(dataPolicyLabel(p.data_policy))}</dd></div>
              <div><dt class="text-slate-400">Allowed commands</dt><dd class="mono truncate text-slate-600">${esc((p.allowed_commands || []).join(' ; ') || '—')}</dd></div>
            </dl>
          </article>`).join('') : `<div class="surface rounded-2xl p-6 text-center text-[11px] text-slate-400">Belum ada project.</div>`}
      </div>
      <form id="project-form" class="surface h-fit space-y-3 rounded-2xl p-4">
        <h3 class="text-[12px] font-extrabold text-slate-900">Create / Open Project</h3>
        <label class="block text-[9px] font-bold text-slate-500">Nama project<input name="name" required class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="Nama proyek"></label>
        <div>
          <label for="project-workspace-path" class="block text-[9px] font-bold text-slate-500">Workspace path (absolut)</label>
          <div class="mt-1 flex gap-2">
            <input id="project-workspace-path" name="workspace_path" required autocomplete="off" class="mono min-w-0 flex-1 rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="/home/user/projects/app">
            <button type="button" id="project-browse" class="inline-flex shrink-0 items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-2 text-[9px] font-bold text-sky-700 hover:bg-sky-100" aria-label="Pilih folder project dari direktori"><i data-lucide="folder-open" class="h-3.5 w-3.5"></i>Pilih Folder</button>
          </div>
        </div>
        <label class="block text-[9px] font-bold text-slate-500">Preset stack &amp; command<select id="project-preset" class="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px]">${STACK_PRESETS.map((p) => `<option value="${esc(p.id)}">${esc(p.label)}</option>`).join('')}</select><span class="mt-1 block text-[8px] font-normal text-slate-400">Mengisi Stack dan Allowed commands; sesuaikan dengan toolchain yang terpasang.</span></label>
        <label class="block text-[9px] font-bold text-slate-500">Deskripsi<textarea name="description" rows="2" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]"></textarea></label>
        <div class="grid grid-cols-2 gap-2">
          <div>
            <div class="flex items-center justify-between"><label for="project-stack" class="block text-[9px] font-bold text-slate-500">Stack</label><button type="button" id="project-detect" class="text-[8px] font-bold text-sky-600 hover:underline">Deteksi dari folder</button></div>
            <input id="project-stack" name="stack" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="Python / Node">
          </div>
          <label class="block text-[9px] font-bold text-slate-500">Data policy<select name="data_policy" class="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px]"><option value="local_first">Lokal utama (cloud diizinkan)</option><option value="local_only">Hanya lokal (cloud diblokir)</option></select><span class="mt-1 block text-[8px] font-normal text-slate-400">Hanya lokal membatasi agent ke Ollama/demo/allowlist 9Router lokal.</span></label>
        </div>
        <div id="project-detection" class="hidden rounded-xl border border-sky-100 bg-sky-50/50 p-3 text-[9px]"></div>
        <label class="block text-[9px] font-bold text-slate-500">Allowed commands (satu per baris)<textarea name="allowed_commands" rows="3" class="mono mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="npm test&#10;npm run build"></textarea></label>
        <label class="block text-[9px] font-bold text-slate-500">Project instructions<textarea name="instructions" rows="2" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]"></textarea></label>
        <button id="project-submit" class="w-full rounded-xl bg-orange-500 py-2.5 text-[10px] font-bold text-white hover:bg-orange-600">Save Project</button>
      </form>
    </div>`;
  const form = document.getElementById('project-form');
  document.getElementById('project-detect')?.addEventListener('click', () => detectProjectStack());
  document.getElementById('project-preset')?.addEventListener('change', (ev) => {
    const preset = STACK_PRESETS.find((p) => p.id === ev.target.value);
    if (!preset || !preset.id || !form) return;
    form.elements.stack.value = preset.stack || '';
    form.elements.allowed_commands.value = (preset.commands || []).join('\n');
    projectDetection = null;
    renderProjectDetection();
    toast(`Preset "${preset.label}" diterapkan; sesuaikan command dengan toolchain lokal.`, { type: 'info', ms: 2600 });
  });
  form?.elements.workspace_path?.addEventListener('input', () => {
    if (projectDetection) { projectDetection = null; renderProjectDetection(); }
  });
  form?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(form);
    const payload = {
      name: fd.get('name'), workspace_path: fd.get('workspace_path'), description: fd.get('description') || '',
      stack: fd.get('stack') || '', data_policy: fd.get('data_policy') || 'local_first',
      instructions: fd.get('instructions') || '',
      allowed_commands: String(fd.get('allowed_commands') || '').split('\n').map((s) => s.trim()).filter(Boolean),
    };
    await withLoading(document.getElementById('project-submit'), async () => {
      try {
        const created = await api.post('/api/projects', payload);
        state.activeProjectId = created.id;
        localStorage.setItem('dovia.activeProject', created.id);
        toast(`Project "${created.name}" dibuat.`, { type: 'success' });
        await loadAll();
        renderCurrentView();
      } catch (err) { toast(`Gagal membuat project: ${errorMessage(err)}`, { type: 'error' }); }
    });
  });
  el.querySelectorAll('[data-select-project]').forEach((b) => b.addEventListener('click', () => {
    state.activeProjectId = b.dataset.selectProject;
    localStorage.setItem('dovia.activeProject', state.activeProjectId);
    renderShell(); renderCurrentView(); toast('Project aktif diperbarui.', { type: 'success' });
  }));
  el.querySelectorAll('[data-new-task-project]').forEach((b) => b.addEventListener('click', () => {
    state.activeProjectId = b.dataset.newTaskProject;
    localStorage.setItem('dovia.activeProject', state.activeProjectId);
    openNewTaskModal();
  }));
}

function renderTaskBoardTab(el) {
  const project = activeProject();
  const wfs = state.workflows.filter((w) => !project || w.project_id === project.id);
  const tasks = wfs.flatMap((w) => (w.tasks || []).map((t) => ({ ...t, workflow_status: w.status, prompt: w.prompt })));
  el.innerHTML = tasks.length
    ? `<div class="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-5">${TASK_COLUMNS.map(([key, label]) => {
      const items = tasks.filter((t) => t.status === key);
      return `<div class="surface kanban-col rounded-2xl p-3"><div class="mb-2 flex items-center justify-between"><h3 class="text-[10px] font-extrabold text-slate-700">${label}</h3><span class="rounded-full bg-slate-100 px-1.5 py-0.5 text-[8px] font-bold text-slate-500">${items.length}</span></div>
        <div class="space-y-2">${items.map((t) => `<article class="rounded-xl border border-slate-100 p-2.5"><div class="text-[9px] font-bold text-slate-700">${esc(t.title)}</div><div class="mt-1.5 flex flex-wrap items-center gap-1.5 text-[8px] text-slate-400"><span class="rounded-full bg-sky-50 px-1.5 py-0.5 font-bold text-sky-700">${esc(AGENT_META[t.owner_agent]?.name || t.owner_agent)}</span><span>${esc(t.priority)}</span></div><div class="mono mt-1.5 truncate text-[7px] text-slate-400">${esc(t.workflow_id)}</div></article>`).join('') || '<div class="rounded-lg border border-dashed border-slate-200 p-3 text-center text-[9px] text-slate-400">Kosong</div>'}</div></div>`;
    }).join('')}</div>`
    : `<div class="surface rounded-2xl p-8 text-center text-[11px] text-slate-400">Belum ada task. Buat New Task untuk memulai workflow PM → Fullstack → QA.</div>`;
}

function renderAgentsView() {
  const el = document.getElementById('view-agents');
  if (!el) return;
  const providers = state.providers;
  el.innerHTML = `
    ${viewHeader('AI Agents', 'Konfigurasi tiga role tetap: PM, Fullstack, dan QA. Orchestrator bukan agent keempat.')}
    <div class="grid grid-cols-1 gap-4 lg:grid-cols-3">
      ${state.agents.map((a) => {
        const meta = AGENT_META[a.role] || { name: a.role, role: '', icon: 'bot', cls: 'bg-slate-100 text-slate-700' };
        const provider = providers.find((p) => p.id === a.provider_id) || {};
        const inheritLabel = provider.default_model ? `default provider: ${provider.default_model}` : 'default provider belum diatur';
        return `<form class="agent-config-form surface space-y-3 rounded-2xl p-4" data-role="${esc(a.role)}">
          <div class="flex items-center gap-3"><span class="grid h-10 w-10 place-items-center rounded-xl ${meta.cls}"><i data-lucide="${meta.icon}" class="h-5 w-5"></i></span><div><h3 class="text-[12px] font-extrabold text-slate-900">${meta.name}</h3><div class="text-[9px] text-slate-400">${meta.role}</div></div><label class="ml-auto flex items-center gap-1.5 text-[9px] font-bold text-slate-500"><input type="checkbox" name="enabled" ${a.enabled ? 'checked' : ''}> Enabled</label></div>
          <label class="block text-[9px] font-bold text-slate-500">Provider<select name="provider_id" class="mt-1 w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-[10px]">${providers.map((p) => `<option value="${esc(p.id)}" ${p.id === a.provider_id ? 'selected' : ''}>${esc(p.name)} (${esc(p.type)})</option>`).join('')}</select></label>
          <label class="block text-[9px] font-bold text-slate-500">Model (override, opsional)<input name="model" value="${esc(a.model)}" placeholder="Kosong = ${esc(inheritLabel)}" list="models-${esc(a.role)}" class="mono mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-2 text-[10px]"><datalist id="models-${esc(a.role)}"></datalist></label>
          <label class="block text-[9px] font-bold text-slate-500">Temperature<input name="temperature" type="number" step="0.1" min="0" max="2" value="${esc((a.parameters || {}).temperature ?? 0.2)}" class="mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-2 text-[10px]"></label>
          <div class="rounded-lg border border-sky-100 bg-sky-50/60 px-2.5 py-2 text-[8px] leading-4 text-slate-500">Akses file, command, dan perubahan kode diatur oleh workspace project serta approval gate — bukan di form ini.</div>
          <div class="block text-[9px] font-bold text-slate-500">
            <div class="flex items-center justify-between"><span>System prompt (opsional; kosong = default)</span><button type="button" class="reset-agent-prompt rounded-md border border-slate-200 px-1.5 py-0.5 text-[8px] font-bold text-slate-500 hover:bg-slate-50">Reset ke default</button></div>
            <textarea name="prompt" rows="3" placeholder="Kosong = pakai prompt default ${esc(meta.name)}" class="mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-2 text-[10px]">${esc(a.prompt || '')}</textarea>
            <div class="mt-1 text-[8px] font-normal leading-4 text-slate-400">Isi untuk mengubah peran/gaya agent ini saja. Jangan taruh permintaan task di sini — gunakan <b>+ New Task</b>. Skema output JSON selalu ditambahkan otomatis.</div>
            <details class="mt-1 font-normal text-slate-500"><summary class="cursor-pointer text-[8px] font-bold">Lihat prompt default</summary><pre class="mono mt-1 max-h-40 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-2 text-[8px] leading-4">${esc(a.default_prompt || '')}</pre></details>
          </div>
          <button type="submit" class="w-full rounded-xl bg-sky-600 py-2.5 text-[10px] font-bold text-white hover:bg-sky-700">Save ${meta.name}</button>
        </form>`;
      }).join('')}
    </div>`;
  const fillModels = async (role, providerId) => {
    const dl = document.getElementById(`models-${role}`);
    if (!dl) return;
    dl.innerHTML = '';
    try {
      const res = await api.get(`/api/providers/${providerId}/models`);
      if (res && Array.isArray(res.models) && res.models.length) {
        res.models.forEach((m) => { const o = document.createElement('option'); o.value = m; dl.appendChild(o); });
      }
    } catch { /* provider demo/offline: manual input tetap tersedia */ }
  };
  el.querySelectorAll('.agent-config-form').forEach((form) => {
    const select = form.querySelector('select[name="provider_id"]');
    const modelInput = form.querySelector('input[name="model"]');
    if (select && modelInput) {
      select.addEventListener('change', () => {
        const prov = providers.find((p) => p.id === select.value) || {};
        // Override model milik provider lama tidak valid untuk provider baru.
        modelInput.value = '';
        modelInput.placeholder = prov.default_model
          ? `Kosong = default provider: ${prov.default_model}`
          : 'Kosong = default provider belum diatur';
        fillModels(form.dataset.role, select.value);
      });
    }
    form.querySelector('.reset-agent-prompt')?.addEventListener('click', () => {
      const promptInput = form.querySelector('textarea[name="prompt"]');
      if (promptInput) promptInput.value = '';
      toast('System prompt dikosongkan; klik Save untuk memakai default.', { type: 'info' });
    });
    form.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(form);
      const payload = {
        provider_id: fd.get('provider_id'), model: String(fd.get('model') || '').trim(),
        enabled: fd.get('enabled') === 'on', prompt: fd.get('prompt') || '',
        parameters: { ...(state.agents.find((x) => x.role === form.dataset.role)?.parameters || {}), temperature: Number(fd.get('temperature') || 0.2) },
      };
      await withLoading(form.querySelector('button[type="submit"]'), async () => {
        try {
          await api.patch(`/api/agents/${form.dataset.role}/config`, payload);
          toast(`Konfigurasi ${form.dataset.role} disimpan.`, { type: 'success' });
          await refreshData({ light: true });
        } catch (err) { toast(`Gagal menyimpan: ${errorMessage(err)}`, { type: 'error' }); }
      });
    });
  });
  state.agents.forEach((a) => fillModels(a.role, a.provider_id));
}

const WORKFLOW_TAB_META = [
  ['runs', 'Runs', 'workflow'],
  ['board', 'Task Board', 'kanban-square'],
  ['qa', 'QA', 'clipboard-check'],
  ['activity', 'Activity', 'activity'],
];

function workflowTabCount(tab) {
  if (tab === 'runs') return state.workflows.length;
  if (tab === 'board') return state.workflows.reduce((sum, w) => sum + (w.tasks || []).length, 0);
  if (tab === 'qa') return state.workflows.reduce((sum, w) => sum + (w.qa_reports || []).length, 0);
  if (tab === 'activity') return state.recentEvents.length;
  return 0;
}

function renderWorkflowsView() {
  const el = document.getElementById('view-workflows');
  if (!el) return;
  if (!WORKFLOW_TABS.includes(state.workflowTab)) state.workflowTab = 'runs';
  el.innerHTML = `
    ${viewHeader('Workflows', 'Satu tempat untuk rencana, approval, task, QA, dan aktivitas workflow.', '<button class="rounded-xl bg-orange-500 px-3 py-2 text-[10px] font-bold text-white hover:bg-orange-600" id="workflows-new-task">+ New Task</button>')}
    <div class="mb-4 flex flex-wrap items-center gap-1.5 rounded-xl border border-sky-100 bg-white p-1.5 shadow-card" role="tablist" aria-label="Bagian workflow">
      ${WORKFLOW_TAB_META.map(([id, label, icon]) => `
        <button type="button" role="tab" id="workflow-tab-${id}" aria-selected="${id === state.workflowTab ? 'true' : 'false'}" aria-controls="workflows-panel" class="inline-flex items-center gap-1.5 rounded-lg px-3 py-2 text-[10px] font-bold transition ${id === state.workflowTab ? 'bg-sky-600 text-white shadow-sm' : 'text-slate-600 hover:bg-sky-50 hover:text-sky-700'}" data-workflow-tab="${id}">
          <i data-lucide="${icon}" class="h-3.5 w-3.5"></i>${esc(label)}
          <span class="rounded-full px-1.5 py-0.5 text-[8px] ${id === state.workflowTab ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-500'}">${workflowTabCount(id)}</span>
        </button>`).join('')}
    </div>
    <div id="workflows-panel" role="tabpanel" aria-labelledby="workflow-tab-${state.workflowTab}"></div>`;
  document.getElementById('workflows-new-task')?.addEventListener('click', openNewTaskModal);
  el.querySelectorAll('[data-workflow-tab]').forEach((b) => b.addEventListener('click', () => {
    router.navigate('Workflows', { tab: b.dataset.workflowTab, replace: true });
  }));
  renderWorkflowsTab();
  refreshIcons();
}

function renderWorkflowsTab() {
  const panel = document.getElementById('workflows-panel');
  if (!panel) return;
  if (state.workflowTab === 'board') renderTaskBoardTab(panel);
  else if (state.workflowTab === 'qa') renderQAReportsTab(panel);
  else if (state.workflowTab === 'activity') renderActivityTab(panel);
  else renderWorkflowRunsTab(panel);
}

function renderWorkflowRunsTab(el) {
  el.innerHTML = state.workflows.length ? `<div class="space-y-3">${state.workflows.map((w) => {
    const canApprove = w.status === 'awaiting_approval';
    const pendingControl = w.control_action || null;
    const canPause = ['scheduled', 'implementing', 'implementation_review', 'testing', 'fixing'].includes(w.status) && !pendingControl;
    const canResume = ['paused', 'blocked', 'failed'].includes(w.status);
    const canCancel = !['completed', 'cancelled'].includes(w.status) && pendingControl !== 'cancel';
    const pendingApproval = (w.approvals || []).find((a) => a.status === 'pending');
    const pendingControlLabel = pendingControl === 'cancel' ? 'Cancel menunggu worker…' : pendingControl === 'pause' ? 'Pause menunggu worker…' : '';
    return `<article class="surface rounded-2xl p-4">
      <div class="flex flex-wrap items-start justify-between gap-2">
        <div class="min-w-0"><div class="flex flex-wrap items-center gap-2"><span class="mono text-[9px] font-bold text-sky-700">${esc(w.id)}</span>${workflowBadge(w.status)}${pendingControl ? `<span class="rounded-full bg-amber-50 px-2 py-0.5 text-[8px] font-bold text-amber-700" data-control-pending="${esc(pendingControl)}">${pendingControlLabel}</span>` : ''}<span class="text-[8px] text-slate-400">iterasi QA: ${w.iteration || 0}</span></div>
        <p class="mt-1.5 text-[11px] font-semibold text-slate-800">${esc(w.prompt.slice(0, 180))}</p>
        <div class="mt-1.5 flex items-center gap-2"><div class="progress-track w-40"><div class="progress-fill" style="width:${w.progress || 0}%"></div></div><span class="mono text-[8px] text-slate-500">${w.progress || 0}%</span></div></div>
        <div class="flex flex-wrap gap-1.5">
          ${canApprove && pendingApproval ? `<button class="rounded-lg bg-orange-500 px-2.5 py-1.5 text-[9px] font-bold text-white" data-orch-approve="${esc(pendingApproval.id)}">Review Plan</button>` : ''}
          ${canPause ? `<button class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600" data-orch-action="pause" data-wf="${esc(w.id)}">Pause</button>` : ''}
          ${canResume ? `<button class="rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-[9px] font-bold text-sky-700" data-orch-action="resume" data-wf="${esc(w.id)}">Resume</button>` : ''}
          ${canCancel ? `<button class="rounded-lg border border-rose-200 px-2.5 py-1.5 text-[9px] font-bold text-rose-600" data-orch-action="cancel" data-wf="${esc(w.id)}">Cancel</button>` : ''}
        </div>
      </div>
      ${(w.tasks || []).length ? `<div class="mt-3 grid grid-cols-1 gap-1.5 sm:grid-cols-2">${w.tasks.map((t) => `<div class="flex items-center justify-between gap-2 rounded-lg border border-slate-100 px-2.5 py-2 text-[9px]"><span class="min-w-0 truncate text-slate-700">${esc(t.title)}</span><span class="rounded-full px-1.5 py-0.5 text-[8px] font-bold ${t.status === 'done' ? 'bg-emerald-50 text-emerald-700' : t.status === 'in_progress' ? 'bg-sky-50 text-sky-700' : t.status === 'failed' ? 'bg-rose-50 text-rose-700' : 'bg-slate-100 text-slate-500'}">${esc(t.status)}</span></div>`).join('')}</div>` : ''}
      ${w.final_summary ? `<div class="mt-3 rounded-lg bg-emerald-50 p-2.5 text-[9px] text-emerald-800">${esc(w.final_summary)}</div>` : ''}
      ${w.error_message ? `<div class="mt-3 rounded-lg bg-rose-50 p-2.5 text-[9px] text-rose-800">${esc(w.error_message)}</div>` : ''}
    </article>`;
  }).join('')}</div>` : `<div class="surface rounded-2xl p-8 text-center text-[11px] text-slate-400">Belum ada workflow. Klik <span class="font-bold">+ New Task</span> untuk memulai.</div>`;
  el.querySelectorAll('[data-orch-approve]').forEach((b) => b.addEventListener('click', () => openReviewModal(b.dataset.orchApprove)));
  el.querySelectorAll('[data-orch-action]').forEach((b) => b.addEventListener('click', async () => {
    const id = b.dataset.wf, action = b.dataset.orchAction;
    await withLoading(b, async () => {
      try {
        const res = await api.post(`/api/workflows/${id}/${action}`, {});
        if (res?.control_action) {
          const label = res.control_action === 'cancel' ? 'pembatalan' : 'pause';
          toast(`Workflow ${id}: ${label} diminta; akan diterapkan di batas eksekusi berikutnya.`, { type: 'info' });
        } else {
          toast(`Workflow ${id}: ${action} berhasil.`, { type: 'success' });
        }
        await refreshData();
        setTimeout(() => refreshData({ light: true }), 1200);
      } catch (err) { toast(`Aksi gagal: ${errorMessage(err)}`, { type: 'error' }); }
    });
  }));
}

function renderActivityTab(el) {
  const events = [...state.recentEvents].reverse();
  el.innerHTML = `
    <div class="surface overflow-hidden rounded-2xl">
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-4 py-3">
        <div class="flex flex-wrap gap-1.5" id="activity-filters">
          ${['all', 'workflow.status_changed', 'agent.activity', 'approval.required', 'qa.completed', 'task.status_changed'].map((f) => `<button class="rounded-full border px-2.5 py-1 text-[9px] font-bold ${f === 'all' ? 'border-sky-200 bg-sky-50 text-sky-700' : 'border-slate-200 text-slate-500'}" data-filter="${f}">${f === 'all' ? 'All' : f.replaceAll('_', ' ')}</button>`).join('')}
        </div>
        <button id="activity-refresh" class="rounded-lg border border-slate-200 px-3 py-1.5 text-[9px] font-bold text-slate-600 hover:bg-slate-50">Refresh</button>
      </div>
      <div class="max-h-[60vh] overflow-y-auto p-4" id="activity-monitor-list"></div>
    </div>`;
  const filter = activityFilter;
  const filterButtonClass = (f) => `rounded-full border px-2.5 py-1 text-[9px] font-bold ${f === filter ? 'border-sky-200 bg-sky-50 text-sky-700' : 'border-slate-200 text-slate-500'}`;
  el.querySelectorAll('[data-filter]').forEach((x) => { x.className = filterButtonClass(x.dataset.filter); });
  const renderList = () => {
    const list = document.getElementById('activity-monitor-list');
    const filtered = filter === 'all' ? events : events.filter((e) => e.type === filter);
    list.innerHTML = filtered.length ? filtered.map((e) => `<div class="activity-item flex gap-3 py-2.5"><div class="mono w-12 shrink-0 pt-0.5 text-[8px] text-slate-400">${esc(fmtTime(e.timestamp))}</div><div class="min-w-0 flex-1"><div class="text-[10px] leading-5 text-slate-700">${describeEvent(e)}</div><div class="mono mt-0.5 text-[8px] text-slate-400">${esc(e.type)} · ${esc(e.event_id || '')} · ${esc(e.workflow_id || '—')}</div></div></div>`).join('') : `<div class="p-6 text-center text-[10px] text-slate-400">Tidak ada event untuk filter ini.</div>`;
  };
  renderList();
  el.querySelectorAll('[data-filter]').forEach((b) => b.addEventListener('click', () => { activityFilter = b.dataset.filter; el.querySelectorAll('[data-filter]').forEach((x) => { x.className = filterButtonClass(x.dataset.filter); }); renderList(); }));
  el.querySelector('#activity-refresh')?.addEventListener('click', async () => { await refreshData({ light: true }); renderWorkflowsTab(); });
}

function renderCodeView() {
  const el = document.getElementById('view-code');
  if (!el) return;
  const project = activeProject();
  el.innerHTML = `${viewHeader('Code Workspace', 'File, diff, dan checkpoint Git project aktif. Commit bersifat opt-in; tidak push/merge.')}
    <div class="grid grid-cols-1 gap-4 xl:grid-cols-2">
      <div class="surface rounded-2xl p-4"><div class="mb-2 flex items-center justify-between"><h3 class="text-[12px] font-extrabold text-slate-900">Workspace files</h3><button id="code-refresh" class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600">Refresh</button></div><div id="code-files" class="mono max-h-[340px] space-y-1 overflow-y-auto text-[9px] text-slate-600"><span class="spinner"></span></div></div>
      <div class="surface rounded-2xl p-4"><h3 class="mb-2 text-[12px] font-extrabold text-slate-900">Changes / diff</h3><div id="code-diff" class="max-h-[340px] space-y-2 overflow-y-auto text-[9px] text-slate-600"><span class="spinner"></span></div></div>
    </div>
    <div class="surface mt-4 rounded-2xl p-4">
      <div class="mb-3 flex flex-wrap items-start justify-between gap-2">
        <div><h3 class="text-[12px] font-extrabold text-slate-900">Git Checkpoint</h3><p class="mt-0.5 text-[9px] text-slate-400">Checkpoint commit lokal untuk project aktif; hanya file non-sensitif yang di-commit.</p></div>
        <button id="git-refresh" class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600 hover:bg-slate-50">Refresh Git</button>
      </div>
      <div id="git-status" class="text-[10px] text-slate-600"><span class="spinner"></span></div>
    </div>`;
  const loadFiles = async () => {
    const filesEl = document.getElementById('code-files');
    const diffEl = document.getElementById('code-diff');
    if (!filesEl || !diffEl) return;
    if (!project) { filesEl.textContent = 'Belum ada project aktif.'; diffEl.textContent = '—'; return; }
    try {
      const [files, diff] = await Promise.all([api.get(`/api/projects/${project.id}/files`), api.get(`/api/projects/${project.id}/diff`)]);
      filesEl.innerHTML = files.files.length ? files.files.map((f) => `<div class="flex items-center justify-between gap-2 rounded-md px-2 py-1 hover:bg-sky-50"><span class="truncate">${esc(f.path)}</span><span class="text-slate-400">${f.size} B</span></div>`).join('') : 'Tidak ada file.';
      diffEl.innerHTML = diff.diffs.length ? diff.diffs.map((d) => `<details class="rounded-lg border border-slate-100 p-2"><summary class="cursor-pointer font-bold text-slate-700">${esc(d.path)}</summary><pre class="code-block mt-2">${esc(d.before).split('\n').map((l) => `<span class="diff-del">- ${esc(l)}</span>`).join('\n')}\n${esc(d.after).split('\n').map((l) => `<span class="diff-add">+ ${esc(l)}</span>`).join('\n')}</pre></details>`).join('') : 'Belum ada diff (backup file berubah akan muncul setelah implementasi).';
    } catch (err) { filesEl.textContent = errorMessage(err); diffEl.textContent = ''; }
  };
  const loadGit = async () => {
    const box = document.getElementById('git-status');
    if (!box) return;
    if (!project) { box.textContent = 'Belum ada project aktif.'; return; }
    box.innerHTML = '<span class="spinner"></span>';
    try {
      const g = await api.get(`/api/projects/${project.id}/git`);
      if (!g.is_repo) { box.innerHTML = `<div class="rounded-xl border border-dashed border-slate-200 p-4 text-[10px] text-slate-500">Workspace ini bukan Git repository. Buat repo Git di folder project untuk memakai checkpoint commit.</div>`; return; }
      box.innerHTML = `<div class="flex flex-wrap items-center justify-between gap-2"><div class="text-[11px] font-bold text-slate-800">Branch: <span class="mono text-sky-700">${esc(g.branch || 'detached')}</span></div><span class="text-[9px] text-slate-500">${g.changes.length} perubahan</span></div>
        <div class="mono mt-2 space-y-1 text-[9px] text-slate-600">${g.changes.map((c) => `<div class="rounded-md bg-slate-50 px-2 py-1">${esc(c)}</div>`).join('') || 'Working tree bersih.'}</div>
        ${g.changes.length ? `<form id="git-commit-form" class="mt-3 space-y-2 border-t border-slate-100 pt-3">
          <label class="block text-[9px] font-bold text-slate-500">Pesan checkpoint commit<input id="git-commit-message" name="message" required maxlength="200" value="chore: DOVIA checkpoint" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]"></label>
          <div class="flex flex-wrap items-center justify-between gap-2"><p class="text-[8px] text-slate-400">Hanya file non-sensitif (tanpa .env/key/.dovia) yang di-commit ke branch saat ini.</p><button id="git-commit-submit" type="submit" class="rounded-lg bg-sky-600 px-3 py-1.5 text-[9px] font-bold text-white hover:bg-sky-700">Buat Checkpoint Commit</button></div>
        </form>` : ''}`;
      document.getElementById('git-commit-form')?.addEventListener('submit', async (ev) => {
        ev.preventDefault();
        const message = String(new FormData(ev.currentTarget).get('message') || '').trim();
        if (!message) return;
        const btn = document.getElementById('git-commit-submit');
        await withLoading(btn, async () => {
          try {
            const res = await api.post(`/api/projects/${project.id}/git/commit`, { message });
            if (res.committed) {
              toast(`Checkpoint commit ${res.commit} dibuat di ${res.branch || 'HEAD'} (${res.files.length} file).`, { type: 'success' });
            } else {
              toast('Tidak ada perubahan aman untuk di-commit.', { type: 'info' });
            }
            await loadGit();
          } catch (err) { toast(`Commit gagal: ${errorMessage(err)}`, { type: 'error' }); }
        });
      });
    } catch (err) { box.textContent = errorMessage(err); }
  };
  loadFiles();
  loadGit();
  document.getElementById('code-refresh')?.addEventListener('click', loadFiles);
  document.getElementById('git-refresh')?.addEventListener('click', loadGit);
}

function renderQAReportsTab(el) {
  const reports = state.workflows.flatMap((w) => (w.qa_reports || []).map((r) => ({ ...r, workflow_id: w.id })));
  el.innerHTML = reports.length ? `<div class="space-y-3">${reports.slice().reverse().map((r) => `
      <article class="surface rounded-2xl p-4">
        <div class="flex flex-wrap items-center justify-between gap-2"><div class="flex items-center gap-2"><span class="rounded-full px-2.5 py-1 text-[9px] font-bold ${r.verdict === 'pass' ? 'bg-emerald-50 text-emerald-700' : r.verdict === 'fail' ? 'bg-rose-50 text-rose-700' : 'bg-amber-50 text-amber-700'}">${esc(String(r.verdict).toUpperCase())}</span><span class="mono text-[9px] text-slate-500">${esc(r.id)}</span><span class="mono text-[8px] text-slate-400">${esc(r.workflow_id)}</span></div><span class="text-[9px] text-slate-400">${esc(fmtTime(r.created_at))}</span></div>
        <p class="mt-2 text-[10px] text-slate-600">${esc(r.summary)}</p>
        ${(r.test_results || []).length ? `<div class="mt-3 space-y-1.5">${r.test_results.map((t) => `<div class="flex items-center justify-between rounded-lg border border-slate-100 px-2.5 py-2 text-[9px]"><span class="mono truncate text-slate-700">${esc(t.name)}</span><span class="font-bold ${t.outcome === 'pass' ? 'text-emerald-600' : 'text-rose-600'}">${esc(t.outcome)}</span></div>`).join('')}</div>` : ''}
        ${(r.bugs || []).length ? `<div class="mt-3 space-y-2">${r.bugs.map((b) => `<div class="rounded-lg border border-rose-100 bg-rose-50/60 p-2.5"><div class="text-[10px] font-bold text-rose-800">${esc(b.title)} <span class="ml-1 rounded-full bg-white px-1.5 py-0.5 text-[8px] text-rose-600">${esc(b.severity)}</span></div><div class="mt-1 text-[9px] text-rose-700">Expected: ${esc(b.expected)} · Actual: ${esc(b.actual)}</div></div>`).join('')}</div>` : ''}
      </article>`).join('')}</div>` : `<div class="surface rounded-2xl p-8 text-center text-[11px] text-slate-400">Belum ada QA report. Jalankan workflow dan setujui rencana PM.</div>`;
}

function renderProvidersView() {
  const el = document.getElementById('view-providers');
  if (!el) return;
  const presets = {
    openai: { type: 'direct', name: 'OpenAI', endpoint: 'https://api.openai.com/v1' },
    anthropic: { type: 'anthropic', name: 'Anthropic Claude', endpoint: 'https://api.anthropic.com/v1' },
    gemini: { type: 'gemini', name: 'Google Gemini', endpoint: 'https://generativelanguage.googleapis.com/v1beta' },
    router9: { type: '9router', name: '9Router', endpoint: 'http://127.0.0.1:20128/v1' },
    ollama: { type: 'ollama', name: 'Ollama Local', endpoint: 'http://127.0.0.1:11434' },
    custom: { type: 'direct', name: 'Custom Provider', endpoint: '' },
  };
  el.innerHTML = `${viewHeader('AI Providers & Models', 'OpenAI-compatible, Anthropic Claude, Google Gemini, Ollama lokal, atau 9Router eksternal. Credential disimpan di secret store, tidak pernah di DB.')}
    <div class="grid grid-cols-1 gap-4 xl:grid-cols-[1.1fr_0.9fr]">
      <div class="space-y-3">
        ${state.providers.map((p) => `<form class="provider-edit-form surface space-y-3 rounded-2xl p-4" data-provider="${esc(p.id)}" data-type="${esc(p.type)}">
          <div class="flex flex-wrap items-start justify-between gap-2">
            <div><div class="flex items-center gap-2"><h3 class="text-[11px] font-extrabold text-slate-900">${esc(p.name)}</h3><span class="rounded-full bg-sky-50 px-2 py-0.5 text-[8px] font-bold text-sky-700">${esc(p.type)}</span>${p.enabled ? '<span class="rounded-full bg-emerald-50 px-2 py-0.5 text-[8px] font-bold text-emerald-700">ENABLED</span>' : '<span class="rounded-full bg-slate-100 px-2 py-0.5 text-[8px] font-bold text-slate-500">DISABLED</span>'}</div><div class="mono mt-1 truncate text-[8px] text-slate-400">${esc(p.endpoint || p.id)} · credential: ${p.has_credential ? 'tersimpan (masked)' : '—'} · model: ${p.models_count || 0}</div></div>
            <div class="flex gap-2"><button type="button" class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600" data-discover-provider="${esc(p.id)}">Ambil Model</button><button type="button" class="rounded-lg border border-slate-200 px-2.5 py-1.5 text-[9px] font-bold text-slate-600" data-test-provider="${esc(p.id)}">Test Connection</button></div>
          </div>
          <div class="grid grid-cols-1 gap-2 md:grid-cols-2">
            <label class="block text-[9px] font-bold text-slate-500">Default model<input name="default_model" value="${esc(p.default_model || '')}" list="provider-models-${esc(p.id)}" placeholder="Pilih model / combo auto" class="mono mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-2 text-[10px]"><datalist id="provider-models-${esc(p.id)}"></datalist></label>
            ${p.type === '9router' ? `<label class="block text-[9px] font-bold text-slate-500">Allowlist model lokal (local_only, pisah koma)<input name="local_models" value="${esc((p.local_models || []).join(', '))}" placeholder="ollama/qwen3.5" class="mono mt-1 w-full rounded-lg border border-slate-200 px-2.5 py-2 text-[10px]"></label>` : '<div></div>'}
          </div>
          <button type="submit" class="rounded-lg bg-sky-600 px-3 py-1.5 text-[9px] font-bold text-white hover:bg-sky-700">Simpan Default</button>
        </form>`).join('')}
      </div>
      <form id="provider-form" class="surface h-fit space-y-3 rounded-2xl p-4">
        <h3 class="text-[12px] font-extrabold text-slate-900">Tambah Provider</h3>
        <label class="block text-[9px] font-bold text-slate-500">Preset<select id="provider-preset" class="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-[10px]">
          <option value="openai">OpenAI</option><option value="anthropic">Anthropic Claude (native)</option><option value="gemini">Google Gemini (native)</option><option value="router9">9Router (eksternal)</option><option value="ollama">Ollama (lokal)</option><option value="custom">Custom OpenAI-compatible</option>
        </select></label>
        <input type="hidden" name="type" value="direct">
        <label class="block text-[9px] font-bold text-slate-500">Nama<input name="name" value="OpenAI" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="OpenAI / provider custom"></label>
        <label class="block text-[9px] font-bold text-slate-500">Base URL / endpoint<input name="endpoint" value="https://api.openai.com/v1" class="mono mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="https://api.openai.com/v1 atau http://127.0.0.1:20128/v1"></label>
        <label class="block text-[9px] font-bold text-slate-500">Default model (opsional, bisa dipilih setelah ambil model)<input name="default_model" class="mono mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="mis. auto / combo 9Router"></label>
        <label class="block text-[9px] font-bold text-slate-500">API key<input name="api_key" type="password" class="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" autocomplete="off" placeholder="Tempel API key provider / 9Router"></label>
        <label class="block text-[9px] font-bold text-slate-500">Allowlist model lokal 9Router (opsional, pisah koma)<input name="local_models" class="mono mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-[10px]" placeholder="ollama/qwen3.5"></label>
        <button id="provider-submit" class="w-full rounded-xl bg-sky-600 py-2.5 text-[10px] font-bold text-white hover:bg-sky-700">Save & Ambil Model</button>
        <p class="text-[8px] text-slate-400">9Router: jalankan 9Router sendiri, salin API key dari dashboard-nya, lalu tempel di sini. DOVIA tidak menginstal/menghentikan instance external. Credential disimpan di secret store (0600).</p>
      </form>
    </div>`;
  const form = document.getElementById('provider-form');
  const presetSel = document.getElementById('provider-preset');
  presetSel?.addEventListener('change', () => {
    const preset = presets[presetSel.value] || presets.custom;
    form.elements.type.value = preset.type;
    form.elements.name.value = preset.name;
    form.elements.endpoint.value = preset.endpoint;
    form.elements.endpoint.placeholder = preset.type === '9router' ? 'http://127.0.0.1:20128/v1' : 'https://.../v1';
  });
  form?.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const fd = new FormData(ev.target);
    const localModels = String(fd.get('local_models') || '').split(',').map((s) => s.trim()).filter(Boolean);
    const payload = {
      type: fd.get('type'), name: fd.get('name') || '', endpoint: fd.get('endpoint') || '',
      default_model: String(fd.get('default_model') || '').trim(),
      local_models: localModels,
      api_key: fd.get('api_key') || null, enabled: true,
    };
    await withLoading(document.getElementById('provider-submit'), async () => {
      try {
        const created = await api.post('/api/providers', payload);
        toast('Provider disimpan. Mengambil daftar model...', { type: 'success' });
        try {
          const found = await api.post(`/api/providers/${created.id}/discover`, {}, { timeout: 65000 });
          toast(`${found.models_count} model ditemukan${found.default_model ? ` · default: ${found.default_model}` : ' · pilih default model'}.`, { type: 'success' });
        } catch (err) { toast(`Provider tersimpan, tetapi daftar model gagal diambil: ${errorMessage(err)}`, { type: 'warning' }); }
        await refreshData(); renderProvidersView();
      } catch (err) { toast(`Gagal: ${errorMessage(err)}`, { type: 'error' }); }
    });
  });
  el.querySelectorAll('.provider-edit-form').forEach((card) => {
    const pid = card.dataset.provider;
    api.get(`/api/providers/${pid}/models`).then((res) => {
      const dl = card.querySelector('datalist');
      if (!dl || !res || !Array.isArray(res.models)) return;
      dl.innerHTML = res.models.map((m) => `<option value="${esc(m)}"></option>`).join('');
    }).catch(() => {});
    card.addEventListener('submit', async (ev) => {
      ev.preventDefault();
      const fd = new FormData(card);
      const payload = { default_model: String(fd.get('default_model') || '').trim() };
      if (card.dataset.type === '9router') {
        payload.local_models = String(fd.get('local_models') || '').split(',').map((s) => s.trim()).filter(Boolean);
      }
      try {
        await api.patch(`/api/providers/${pid}`, payload);
        toast('Default provider disimpan. Agent dengan model kosong akan mewarisi model ini.', { type: 'success' });
        await refreshData(); renderProvidersView();
      } catch (err) { toast(`Gagal: ${errorMessage(err)}`, { type: 'error' }); }
    });
  });
  el.querySelectorAll('[data-discover-provider]').forEach((b) => b.addEventListener('click', async () => {
    await withLoading(b, async () => {
      try {
        const res = await api.post(`/api/providers/${b.dataset.discoverProvider}/discover`, {}, { timeout: 65000 });
        toast(`${res.models_count} model ditemukan${res.default_model ? ` · default: ${res.default_model}` : ''}.`, { type: 'success' });
        await refreshData(); renderProvidersView();
      } catch (err) { toast(`Gagal mengambil model: ${errorMessage(err)}`, { type: 'error' }); }
    });
  }));
  el.querySelectorAll('[data-test-provider]').forEach((b) => b.addEventListener('click', async () => {
    await withLoading(b, async () => {
      try {
        const card = b.closest('.provider-edit-form');
        const model = card ? String(new FormData(card).get('default_model') || '').trim() : '';
        const res = await api.post(`/api/providers/${b.dataset.testProvider}/test`, model ? { model } : {}, { timeout: 65000 });
        toast(res.ok ? `Connection OK (${res.provider}/${res.model || 'daftar model'})${res.models_count ? ` · ${res.models_count} model` : ''}` : `Test gagal: ${res.message || res.code}`, { type: res.ok ? 'success' : 'error' });
      } catch (err) { toast(errorMessage(err), { type: 'error' }); }
    });
  }));
}

// ---------------------------------------------------------------- view switching
const VIEW_RENDERERS = {
  'Dashboard': renderDashboard,
  'Projects': renderProjectsView,
  'Workflows': renderWorkflowsView,
  'AI Agents': renderAgentsView,
  'Code Workspace': renderCodeView,
  'AI Providers & Models': renderProvidersView,
};

function renderCurrentView() {
  const page = state.currentView;
  document.querySelectorAll('.view').forEach((v) => v.classList.toggle('active', v.dataset.view === page));
  document.querySelectorAll('.nav-link').forEach((n) => n.classList.toggle('active', n.dataset.page === page));
  document.getElementById('page-title').textContent = page;
  document.getElementById('breadcrumb-current').textContent = PAGE_BREADCRUMB[page] || page;
  const fn = VIEW_RENDERERS[page];
  if (fn) { try { fn(); } catch (err) { console.error(err); toast(`Gagal merender halaman: ${err.message}`, { type: 'error' }); } }
}

// ---------------------------------------------------------------- realtime events
function handleRealtimeEvent(ev) {
  if (!ev || !ev.type) return;
  const p = ev.payload || {};
  if (ev.type === 'agent.status_changed' && p.agent_role) {
    state.agentStatus[p.agent_role] = p.status;
  }
  if (ev.type === 'agent.activity' && p.agent_role) {
    state.agentTasks[p.agent_role] = p.activity || state.agentTasks[p.agent_role];
  }
  if (ev.type === 'client.connected') return;
  // Light refresh of dashboard; debounce with timer
  if (!handleRealtimeEvent._t) {
    handleRealtimeEvent._t = setTimeout(async () => {
      handleRealtimeEvent._t = null;
      await refreshData({ light: true });
    }, 400);
  }
}

// ---------------------------------------------------------------- init
let router;
function applyRoute(route) {
  state.currentView = route.page;
  if (route.page === 'Workflows' && WORKFLOW_TABS.includes(route.tab)) state.workflowTab = route.tab;
  closeMobileSidebar();
  renderCurrentView();
}

async function init() {
  if (window.lucide) window.lucide.createIcons();
  router = createRouter({ onNavigate: applyRoute });
  const initialRoute = parseHash();
  state.currentView = initialRoute.page;
  if (initialRoute.page === 'Workflows' && WORKFLOW_TABS.includes(initialRoute.tab)) state.workflowTab = initialRoute.tab;

  // sidebar & navigation
  document.querySelectorAll('.nav-link').forEach((btn) => {
    btn.addEventListener('click', () => router.navigate(btn.dataset.page, { tab: btn.dataset.page === 'Workflows' ? 'runs' : null }));
  });
  document.getElementById('open-sidebar')?.addEventListener('click', () => { document.getElementById('sidebar').classList.remove('-translate-x-full'); document.getElementById('sidebar-overlay').classList.remove('hidden'); });
  document.getElementById('close-sidebar')?.addEventListener('click', closeMobileSidebar);
  document.getElementById('sidebar-overlay')?.addEventListener('click', closeMobileSidebar);
  document.getElementById('project-switcher')?.addEventListener('click', () => router.navigate('Projects'));

  // header buttons
  document.getElementById('new-task-button')?.addEventListener('click', openNewTaskModal);
  document.getElementById('notifications-button')?.addEventListener('click', showNotifications);
  document.getElementById('review-plan-card')?.addEventListener('click', () => openReviewModal());
  document.getElementById('activity-more')?.addEventListener('click', () => router.navigate('Workflows', { tab: 'activity' }));

  // modals close
  document.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => closeModal(b.dataset.close)));
  document.querySelectorAll('.modal-backdrop').forEach((m) => m.addEventListener('click', (ev) => { if (ev.target === m) m.classList.add('hidden'), m.classList.remove('flex'); }));

  // folder picker navigation
  document.getElementById('folder-picker-home')?.addEventListener('click', () => loadFolderPicker(folderPicker.home));
  document.getElementById('folder-picker-up')?.addEventListener('click', () => { if (folderPicker.parent) loadFolderPicker(folderPicker.parent); });
  const handleFolderPick = (ev) => {
    const target = ev.target.closest('[data-folder-path]');
    if (target) loadFolderPicker(target.dataset.folderPath);
  };
  document.getElementById('folder-picker-list')?.addEventListener('click', handleFolderPick);
  document.getElementById('folder-picker-breadcrumb')?.addEventListener('click', handleFolderPick);
  document.getElementById('folder-picker-select')?.addEventListener('click', selectFolderPickerCurrent);

  // review actions
  document.getElementById('approve-plan')?.addEventListener('click', (ev) => submitDecision('approve', ev.currentTarget));
  document.getElementById('revise-plan')?.addEventListener('click', (ev) => submitDecision('revise', ev.currentTarget));
  document.getElementById('reject-plan')?.addEventListener('click', (ev) => submitDecision('reject', ev.currentTarget));

  // new task form
  document.getElementById('new-task-form')?.addEventListener('submit', submitNewTask);

  // drawer
  document.getElementById('close-drawer')?.addEventListener('click', closeAgentDrawer);
  document.getElementById('drawer-backdrop')?.addEventListener('click', closeAgentDrawer);

  // delegated clicks: agent cards, data-route, workflow row, folder browse
  document.addEventListener('click', (ev) => {
    const browseBtn = ev.target.closest('#project-browse');
    if (browseBtn) { openFolderPicker(); return; }
    const applyDetectBtn = ev.target.closest('#project-apply-detection');
    if (applyDetectBtn) {
      applyProjectDetection(true);
      toast('Saran stack dan command diterapkan.', { type: 'success', ms: 2200 });
      return;
    }
    const agentCard = ev.target.closest('[data-agent]');
    if (agentCard && !ev.target.closest('[data-close]')) { openAgentDrawer(agentCard.dataset.agent); return; }
    const routeBtn = ev.target.closest('[data-route]');
    if (routeBtn) { router.navigate(routeBtn.dataset.route, { tab: routeBtn.dataset.tab || null }); return; }
    const wfBtn = ev.target.closest('[data-open-workflow]');
    if (wfBtn) { router.navigate('Workflows', { tab: 'runs' }); return; }
  });

  // keyboard: escape closes top-most overlay
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape') return;
    for (const id of ['folder-picker-modal', 'review-modal', 'new-task-modal']) {
      const m = document.getElementById(id);
      if (m && !m.classList.contains('hidden')) { closeModal(id); return; }
    }
    const notif = document.getElementById('notif-panel');
    if (notif) { notif.remove(); return; }
    if (document.getElementById('agent-drawer').classList.contains('open')) { closeAgentDrawer(); return; }
    closeMobileSidebar();
  });

  // load data, connect websocket
  await loadAll();
  const readyRoute = parseHash();
  state.currentView = readyRoute.page;
  if (readyRoute.page === 'Workflows' && WORKFLOW_TABS.includes(readyRoute.tab)) state.workflowTab = readyRoute.tab;
  renderCurrentView();

  const socket = new EventSocket('/ws/events');
  socket.onEvent(handleRealtimeEvent);
  socket.onResync(() => refreshData({ light: true }));
  socket.connect();
  state.socket = socket;

  // periodic lightweight refresh fallback (5s) when no realtime event arrived
  setInterval(() => {
    if (document.hidden) return;
    refreshData({ light: true });
  }, 5000);
}

function closeMobileSidebar() {
  const sidebar = document.getElementById('sidebar');
  const overlay = document.getElementById('sidebar-overlay');
  if (!sidebar) return;
  if (window.innerWidth < 1024) sidebar.classList.add('-translate-x-full');
  overlay?.classList.add('hidden');
}

window.addEventListener('DOMContentLoaded', init);
