// Hash-based SPA router for DOVIA (no framework).
export const PAGES = [
  'Dashboard', 'Projects', 'Workflows', 'AI Agents', 'Code Workspace',
  'AI Providers & Models',
];

export const WORKFLOW_TABS = ['runs', 'board', 'qa', 'activity'];

export const PAGE_BREADCRUMB = {
  'Dashboard': 'Overview',
  'Projects': 'Workspace',
  'Workflows': 'Execution',
  'AI Agents': 'Team',
  'Code Workspace': 'Development',
  'AI Providers & Models': 'System',
};

// Old menu names remain readable so existing bookmarks / deep links keep working.
export const LEGACY_PAGES = {
  'Virtual Office': { page: 'Dashboard', tab: null },
  'Task Board': { page: 'Workflows', tab: 'board' },
  'Orchestration': { page: 'Workflows', tab: 'runs' },
  'Activity Monitor': { page: 'Workflows', tab: 'activity' },
  'QA & Testing': { page: 'Workflows', tab: 'qa' },
  'Git & Version Control': { page: 'Code Workspace', tab: null },
  'Settings': { page: 'AI Providers & Models', tab: null },
};

export function parseHash(hash = location.hash) {
  const hashValue = hash.replace(/^#\/?/, '');
  let raw = hashValue;
  try { raw = decodeURIComponent(hashValue); } catch { raw = hashValue; }
  const [rawPage, rawTab] = raw.split('/');
  const name = (rawPage || '').trim();
  const legacy = LEGACY_PAGES[name];
  if (legacy) return { page: legacy.page, tab: legacy.tab, legacy: true };
  if (name === 'Workflows') {
    const tab = (rawTab || '').trim().toLowerCase();
    return { page: 'Workflows', tab: WORKFLOW_TABS.includes(tab) ? tab : 'runs', legacy: false };
  }
  return { page: PAGES.includes(name) ? name : 'Dashboard', tab: null, legacy: false };
}

export function pageFromHash() {
  return parseHash().page;
}

export function createRouter({ onNavigate }) {
  function current() { return parseHash(); }
  function navigate(page, { replace = false, tab = null } = {}) {
    const legacy = LEGACY_PAGES[page];
    let target = legacy ? legacy.page : page;
    let targetTab = tab ?? (legacy ? legacy.tab : null);
    if (!PAGES.includes(target)) { target = 'Dashboard'; targetTab = null; }
    const hash = target === 'Workflows' && WORKFLOW_TABS.includes(targetTab)
      ? `#/${encodeURIComponent(target)}/${targetTab}`
      : `#/${encodeURIComponent(target)}`;
    if (location.hash !== hash) {
      if (replace) {
        history.replaceState(null, '', hash);
        onNavigate(parseHash());
      } else {
        location.hash = hash;
      }
    } else {
      onNavigate(parseHash());
    }
  }
  window.addEventListener('hashchange', () => onNavigate(parseHash()));
  window.addEventListener('popstate', () => onNavigate(parseHash()));
  return { current, navigate };
}
