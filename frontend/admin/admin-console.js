/**
 * Zappora Platform Ops Console — multi-view, drill-down, production-grade interactions.
 */

const AWS_ACCOUNT = '386441242657';
const AWS_REGION = 'us-east-1';

const HERO_KPI_IDS = ['estimatedMrrInr', 'liveTenants', 'capturedRevenue30dInr', 'deploymentSuccessRate'];
const METRIC_KPI_IDS = [
  'totalTenants',
  'deployments24h',
  'deployments7d',
  'deploymentsTotal',
  'capturedRevenueInr',
  'capturedPayments',
  'onboardingRecords',
];

const CHART_PALETTE = ['#a855f7', '#22d3ee', '#34d399', '#818cf8', '#fbbf24', '#f472b6', '#94a3b8'];

const NAV_SECTIONS = [
  {
    label: 'Operations',
    items: [{ id: 'overview', label: 'Overview', icon: 'chart', kpi: null }],
  },
  {
    label: 'Registry',
    items: [
      { id: 'tenants', label: 'Tenants', icon: 'tenants', kpi: 'liveTenants' },
      { id: 'deployments', label: 'Deployments', icon: 'deploy', kpi: 'deploymentsTotal' },
      { id: 'payments', label: 'Payments', icon: 'revenue', kpi: 'capturedPayments' },
      { id: 'onboarding', label: 'Onboarding', icon: 'onboard', kpi: 'onboardingRecords' },
    ],
  },
  {
    label: 'Platform',
    items: [{ id: 'infrastructure', label: 'Infrastructure', icon: 'infra', kpi: null }],
  },
];

const KPI_NAV_MAP = {
  estimatedMrrInr: { view: 'payments', filter: {} },
  liveTenants: { view: 'tenants', filter: { status: 'live' } },
  capturedRevenue30dInr: { view: 'payments', filter: { status: 'captured' } },
  deploymentSuccessRate: { view: 'deployments', filter: {} },
  totalTenants: { view: 'tenants', filter: {} },
  deployments24h: { view: 'deployments', filter: { window: '24h' } },
  deployments7d: { view: 'deployments', filter: { window: '7d' } },
  deploymentsTotal: { view: 'deployments', filter: {} },
  capturedRevenueInr: { view: 'payments', filter: { status: 'captured' } },
  capturedPayments: { view: 'payments', filter: { status: 'captured' } },
  onboardingRecords: { view: 'onboarding', filter: {} },
};

const CHART_FILTER_MAP = {
  plans: { view: 'tenants', field: 'planId' },
  verticals: { view: 'tenants', field: 'vertical' },
  deploymentStatus: { view: 'deployments', field: 'status' },
};

const ICONS = {
  chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 5-6"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3-3"/></svg>',
  revenue: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20M17 5H9.5a3.5 3.5 0 100 7H14a3.5 3.5 0 110 7H6"/></svg>',
  tenants: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>',
  deploy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg>',
  success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><path d="M22 4L12 14.01l-3-3"/></svg>',
  external: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><path d="M15 3h6v6"/><path d="M10 14L21 3"/></svg>',
  copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>',
  close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 6L6 18M6 6l12 12"/></svg>',
  download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 01-2 2H5a2 2 0 01-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>',
  onboard: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="8.5" cy="7" r="4"/><path d="M20 8v6M23 11h-6"/></svg>',
  infra: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="2" y="3" width="20" height="6" rx="2"/><rect x="2" y="15" width="20" height="6" rx="2"/><path d="M6 9v6M18 9v6"/></svg>',
};

const KPI_META = {
  liveTenants: { label: 'Live tenants', hint: 'Active production tenants' },
  totalTenants: { label: 'Total tenants', hint: 'All registered workspaces' },
  estimatedMrrInr: { label: 'Estimated MRR', hint: 'Based on live plan mix', format: formatCurrency },
  deploymentSuccessRate: { label: 'Deploy success rate', hint: 'Completed vs failed', format: formatPercent },
  deployments24h: { label: 'Deployments (24h)', hint: 'Rolling daily volume' },
  deployments7d: { label: 'Deployments (7d)', hint: 'Weekly throughput' },
  deploymentsTotal: { label: 'Total deployments', hint: 'All-time SF2 records' },
  capturedRevenueInr: { label: 'Captured revenue', hint: 'All-time Razorpay INR', format: formatCurrency },
  capturedRevenue30dInr: { label: 'Revenue (30d)', hint: 'Captured in last 30 days', format: formatCurrency },
  capturedPayments: { label: 'Captured payments', hint: 'Successful checkout count' },
  onboardingRecords: { label: 'Onboarding records', hint: 'Workspace onboarding payloads' },
};

const VIEW_TITLES = {
  overview: 'Overview',
  tenants: 'Tenant Registry',
  deployments: 'Deployment Pipeline',
  payments: 'Payment Ledger',
  onboarding: 'Onboarding Queue',
  infrastructure: 'Infrastructure',
};

function escapeHtml(value) {
  return String(value ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function formatCurrency(amount) {
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(amount || 0);
  } catch {
    return `₹${amount || 0}`;
  }
}

function formatDate(value) {
  if (!value) return '—';
  try {
    return new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  } catch {
    return value;
  }
}

function formatPercent(value) {
  const num = Number(value || 0);
  return Number.isFinite(num) ? `${num}%` : '0%';
}

function initials(name) {
  const parts = String(name || 'Z').trim().split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return String(name || 'Z').slice(0, 2).toUpperCase();
}

function avatarColor(seed) {
  const colors = ['#6366f1', '#8b5cf6', '#a855f7', '#06b6d4', '#10b981', '#f59e0b'];
  let hash = 0;
  const value = String(seed || '');
  for (let i = 0; i < value.length; i += 1) hash = value.charCodeAt(i) + ((hash << 5) - hash);
  return colors[Math.abs(hash) % colors.length];
}

function statusClass(status) {
  const value = String(status || 'unknown').toLowerCase();
  if (['ready', 'live', 'completed', 'captured', 'succeeded'].includes(value)) return 'is-good';
  if (['failed', 'error', 'cancelled', 'canceled'].includes(value)) return 'is-bad';
  if (['deploying', 'queued', 'pending', 'processing'].includes(value)) return 'is-warn';
  return 'is-neutral';
}

function renderStatusPill(status) {
  return `<span class="status-pill ${statusClass(status)}">${escapeHtml(status || 'unknown')}</span>`;
}

function renderEmptyState(title, copy) {
  return `<div class="admin-empty"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(copy)}</span></div>`;
}

function awsExecutionUrl(arn) {
  if (!arn) return '';
  return `https://${AWS_REGION}.console.aws.amazon.com/states/home?region=${AWS_REGION}#/v2/executions/details/${encodeURIComponent(arn)}`;
}

function awsTableUrl(tableName) {
  return `https://${AWS_REGION}.console.aws.amazon.com/dynamodbv2/home?region=${AWS_REGION}#table?name=${encodeURIComponent(tableName)}`;
}

function awsApiGatewayUrl(apiId) {
  return `https://${AWS_REGION}.console.aws.amazon.com/apigateway/main/apis/${apiId}/routes?api=${apiId}&region=${AWS_REGION}`;
}

function awsStepFunctionUrl(name) {
  const arn = `arn:aws:states:${AWS_REGION}:${AWS_ACCOUNT}:stateMachine:${name}`;
  return `https://${AWS_REGION}.console.aws.amazon.com/states/home?region=${AWS_REGION}#/statemachines/view/${encodeURIComponent(arn)}`;
}

function withinWindow(isoDate, window) {
  if (!isoDate || !window) return true;
  const ts = new Date(isoDate).getTime();
  if (Number.isNaN(ts)) return true;
  const now = Date.now();
  const hours = window === '24h' ? 24 : window === '7d' ? 168 : 0;
  return now - ts <= hours * 3600 * 1000;
}

function normalizePlanLabel(planId) {
  return String(planId || '').replace(/_monthly$/i, '').replace(/_/g, ' ');
}

export function createAdminConsole({ root, admin, fetchCatalog, onLogout }) {
  let catalog = null;
  let view = 'overview';
  let filters = {};
  let drawer = null;
  let searchQuery = '';
  let refreshInFlight = false;

  function mount() {
    root.innerHTML = `
      <div class="admin-shell">
        <aside class="admin-sidebar">
          <div class="admin-sidebar__logo">
            <div class="admin-sidebar__logo-mark">Z</div>
            <div class="admin-brand">zappora <span>ops</span></div>
          </div>
          ${renderUserCard()}
          <div id="admin-sidebar-nav">${renderNav()}</div>
          <div class="admin-sidebar__footer">
            <a href="../dashboard/dashboard.html" class="btn btn--ghost btn--block">Customer dashboard</a>
            <button type="button" class="btn btn--ghost btn--block" id="admin-logout">Sign out</button>
          </div>
        </aside>
        <main class="admin-main">
          <div class="admin-alert is-hidden" id="admin-alert" role="status"></div>
          <header class="admin-command">
            <div>
              <div class="admin-command__breadcrumb">Zappora Ops / <strong id="admin-view-title">${escapeHtml(VIEW_TITLES.overview)}</strong></div>
              <h1 id="admin-view-heading">Platform Command Center</h1>
            </div>
            <div class="admin-command__meta">
              <span class="live-badge" id="admin-live-badge">Connecting</span>
              <span class="admin-sync" id="admin-updated-at">Sync pending</span>
              <div class="admin-actions">
                <button type="button" class="btn btn--ghost" id="admin-export" title="Export current view">${ICONS.download} Export</button>
                <button type="button" class="btn btn--primary" id="admin-refresh">${ICONS.refresh} Refresh</button>
              </div>
            </div>
          </header>
          <div id="admin-view-area"></div>
        </main>
        <div class="admin-drawer is-hidden" id="admin-drawer" aria-hidden="true">
          <button type="button" class="admin-drawer__backdrop" id="admin-drawer-backdrop" aria-label="Close detail panel"></button>
          <aside class="admin-drawer__panel" role="dialog" aria-modal="true" aria-labelledby="admin-drawer-title">
            <header class="admin-drawer__head">
              <div>
                <span class="admin-drawer__eyebrow" id="admin-drawer-type"></span>
                <h2 id="admin-drawer-title"></h2>
              </div>
              <button type="button" class="btn btn--ghost admin-drawer__close" id="admin-drawer-close">${ICONS.close}</button>
            </header>
            <div class="admin-drawer__body" id="admin-drawer-body"></div>
            <footer class="admin-drawer__foot" id="admin-drawer-foot"></footer>
          </aside>
        </div>
      </div>`;

    root.querySelector('#admin-logout').addEventListener('click', onLogout);
    root.querySelector('#admin-refresh').addEventListener('click', () => refresh(true));
    root.querySelector('#admin-export').addEventListener('click', exportCurrentView);
    root.querySelector('#admin-drawer-close').addEventListener('click', closeDrawer);
    root.querySelector('#admin-drawer-backdrop').addEventListener('click', closeDrawer);
    root.addEventListener('click', handleGlobalClick);
    root.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') closeDrawer();
    });

    renderView();
  }

  function renderUserCard() {
    return `
      <div class="admin-user" id="admin-user-card">
        <div class="admin-user__avatar">${escapeHtml(initials(admin.email))}</div>
        <span>Signed in</span>
        <strong>${escapeHtml(admin.email)}</strong>
        <em>Platform Admin</em>
      </div>`;
  }

  function renderNav() {
    const kpis = catalog?.summary?.kpis || {};
    return NAV_SECTIONS.map((section) => `
      <p class="admin-sidebar__section">${escapeHtml(section.label)}</p>
      <nav class="admin-nav" aria-label="${escapeHtml(section.label)}">
        ${section.items.map((item) => {
          const badge = item.kpi ? (kpis[item.kpi] ?? 0) : '';
          return `
            <button type="button" class="admin-nav__item${view === item.id ? ' is-active' : ''}" data-nav="${item.id}">
              ${ICONS[item.icon] || ICONS.chart}
              <span>${escapeHtml(item.label)}</span>
              ${badge !== '' ? `<em class="admin-nav__badge">${badge}</em>` : ''}
            </button>`;
        }).join('')}
      </nav>`).join('');
  }

  function updateNav() {
    const navHost = root.querySelector('#admin-sidebar-nav');
    if (!navHost) return;
    navHost.innerHTML = renderNav();
  }

  function navigate(nextView, nextFilters = {}) {
    view = nextView;
    filters = { ...nextFilters };
    searchQuery = '';
    closeDrawer();
    updateNav();
    renderView();
  }

  function renderView() {
    const area = root.querySelector('#admin-view-area');
    const title = root.querySelector('#admin-view-title');
    const heading = root.querySelector('#admin-view-heading');
    if (!area) return;

    title.textContent = VIEW_TITLES[view] || view;
    heading.textContent = view === 'overview' ? 'Platform Command Center' : VIEW_TITLES[view];

    if (view === 'overview') area.innerHTML = renderOverview();
    else if (view === 'tenants') area.innerHTML = renderTenantsView();
    else if (view === 'deployments') area.innerHTML = renderDeploymentsView();
    else if (view === 'payments') area.innerHTML = renderPaymentsView();
    else if (view === 'onboarding') area.innerHTML = renderOnboardingView();
    else if (view === 'infrastructure') area.innerHTML = renderInfrastructureView();

    bindSearchInputs();
    updateSyncMeta();
  }

  function renderOverview() {
    const summary = catalog?.summary || {};
    const kpis = summary.kpis || {};
    return `
      <section class="admin-hero">
        ${HERO_KPI_IDS.map((id, index) => `
          <button type="button" class="hero-card is-clickable" data-kpi-nav="${id}" style="animation-delay:${index * 60}ms">
            <div class="hero-card__head">
              <span class="hero-card__label">${escapeHtml(KPI_META[id].label)}</span>
              <span class="hero-card__icon">${ICONS[id === 'estimatedMrrInr' || id === 'capturedRevenue30dInr' ? 'revenue' : id === 'liveTenants' ? 'tenants' : id === 'deploymentSuccessRate' ? 'success' : 'deploy']}</span>
            </div>
            <strong class="hero-card__value">${formatKpiValue(id, kpis[id])}</strong>
            <small class="hero-card__hint">${escapeHtml(KPI_META[id].hint)} · Click to explore</small>
            ${id === 'capturedRevenue30dInr' ? `<div class="hero-card__spark">${renderSparkline((summary.recentPayments || []).map((p) => p.amountInr).reverse())}</div>` : ''}
          </button>`).join('')}
      </section>
      <section class="admin-metrics">
        ${METRIC_KPI_IDS.map((id, index) => `
          <button type="button" class="metric-chip is-clickable" data-kpi-nav="${id}" style="animation-delay:${(index + 4) * 40}ms">
            <span>${escapeHtml(KPI_META[id].label)}</span>
            <strong>${formatKpiValue(id, kpis[id])}</strong>
          </button>`).join('')}
      </section>
      <section class="panel-grid panel-grid--triple">
        <article class="panel">
          <div class="panel__head"><div><h3>Plan mix</h3><p>Click a segment to filter tenants</p></div></div>
          <div data-chart="plans">${renderDonutPanel(summary.plans, 'planId', 'count', 'No plan data yet', 'Plans appear once tenants go live.', 'plans')}</div>
        </article>
        <article class="panel">
          <div class="panel__head"><div><h3>Vertical footprint</h3><p>Click a segment to filter tenants</p></div></div>
          <div data-chart="verticals">${renderDonutPanel(summary.verticals, 'vertical', 'count', 'No vertical data yet', 'Vertical mix fills in after deployments.', 'verticals')}</div>
        </article>
        <article class="panel">
          <div class="panel__head"><div><h3>Pipeline status</h3><p>Click a segment to filter deployments</p></div></div>
          <div data-chart="deploymentStatus">${renderDonutPanel(summary.deploymentStatus, 'status', 'count', 'No deployment status yet', 'SF2 runs will populate this chart.', 'deploymentStatus')}</div>
        </article>
      </section>
      <section class="panel panel--table">
        <div class="panel__head">
          <div><h3>Recent activity</h3><p>Latest deployments — click a row for details</p></div>
          <button type="button" class="btn btn--ghost" data-nav="deployments">View all</button>
        </div>
        <div class="table-wrap">
          <table class="table">
            <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
            <tbody>${renderDeploymentRows((catalog?.deployments || []).slice(0, 8), true)}</tbody>
          </table>
        </div>
      </section>`;
  }

  function renderFilterBar(options, activeValue, filterKey) {
    if (!options.length) return '';
    const chips = [{ value: '', label: 'All' }, ...options.map((value) => ({ value, label: value }))];
    return `
      <div class="filter-bar">
        ${chips.map((chip) => `
          <button type="button" class="filter-chip${String(filters[filterKey] || '') === String(chip.value) ? ' is-active' : ''}"
            data-filter-key="${escapeHtml(filterKey)}" data-filter-value="${escapeHtml(chip.value)}">
            ${escapeHtml(chip.label)}
          </button>`).join('')}
      </div>`;
  }

  function renderTenantsView() {
    const rows = filterTenants(catalog?.tenants || []);
    const planOptions = uniqueValues(catalog?.tenants, 'planId');
    const verticalOptions = uniqueValues(catalog?.tenants, 'vertical');
    return `
      <section class="panel panel--table">
        <div class="panel__head">
          <div><h3>Tenant registry</h3><p>${rows.length} tenant${rows.length === 1 ? '' : 's'} · click a row for full record</p></div>
        </div>
        ${renderFilterBar(planOptions, filters.planId, 'planId')}
        ${renderFilterBar(verticalOptions, filters.vertical, 'vertical')}
        <div class="panel__toolbar">
          <label class="panel__search">${ICONS.search}<input type="search" data-search-input placeholder="Search app, tenant ID, plan..." autocomplete="off"></label>
        </div>
        <div class="table-wrap">
          <table class="table table--interactive">
            <thead><tr><th>Application</th><th>Plan</th><th>Vertical</th><th>Status</th><th>Actions</th></tr></thead>
            <tbody>${renderTenantRows(rows, true)}</tbody>
          </table>
        </div>
      </section>`;
  }

  function renderDeploymentsView() {
    const rows = filterDeployments(catalog?.deployments || []);
    const statusOptions = uniqueValues(catalog?.deployments, 'status');
    return `
      <section class="panel panel--table">
        <div class="panel__head">
          <div><h3>SF2 deployment pipeline</h3><p>${rows.length} record${rows.length === 1 ? '' : 's'} · click for execution details</p></div>
        </div>
        ${renderFilterBar(statusOptions, filters.status, 'status')}
        <div class="panel__toolbar">
          <label class="panel__search">${ICONS.search}<input type="search" data-search-input placeholder="Search deployment, tenant, status..." autocomplete="off"></label>
        </div>
        <div class="table-wrap">
          <table class="table table--interactive">
            <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
            <tbody>${renderDeploymentRows(rows, true)}</tbody>
          </table>
        </div>
      </section>`;
  }

  function renderPaymentsView() {
    const rows = filterPayments(catalog?.payments || []);
    const statusOptions = uniqueValues(catalog?.payments, 'status');
    return `
      <section class="panel panel--table">
        <div class="panel__head">
          <div><h3>Razorpay payment ledger</h3><p>${rows.length} payment${rows.length === 1 ? '' : 's'} · click for receipt details</p></div>
        </div>
        ${renderFilterBar(statusOptions, filters.status, 'status')}
        <div class="panel__toolbar">
          <label class="panel__search">${ICONS.search}<input type="search" data-search-input placeholder="Search payment, plan, order ID..." autocomplete="off"></label>
        </div>
        <div class="table-wrap">
          <table class="table table--interactive">
            <thead><tr><th>Payment</th><th>Plan</th><th>Amount</th><th>Status</th><th>Captured</th></tr></thead>
            <tbody>${renderPaymentRows(rows, true)}</tbody>
          </table>
        </div>
      </section>`;
  }

  function renderOnboardingView() {
    const rows = filterOnboarding(catalog?.onboarding || []);
    return `
      <section class="panel panel--table">
        <div class="panel__head">
          <div><h3>Onboarding queue</h3><p>${rows.length} workspace payload${rows.length === 1 ? '' : 's'}</p></div>
        </div>
        <div class="panel__toolbar">
          <label class="panel__search">${ICONS.search}<input type="search" data-search-input placeholder="Search workspace, app name..." autocomplete="off"></label>
        </div>
        <div class="table-wrap">
          <table class="table table--interactive">
            <thead><tr><th>Workspace</th><th>App name</th><th>Created</th><th>Updated</th></tr></thead>
            <tbody>${renderOnboardingRows(rows)}</tbody>
          </table>
        </div>
      </section>`;
  }

  function renderInfrastructureView() {
    const summary = catalog?.summary || {};
    const health = summary.platformHealth || {};
    const sources = summary.dataSources || {};
    const cards = [
      { label: 'AWS Region', value: health.region || AWS_REGION, link: `https://${AWS_REGION}.console.aws.amazon.com/console/home?region=${AWS_REGION}`, linkLabel: 'AWS Console' },
      { label: 'API Gateway', value: health.apiGatewayId || 'umb7hbo965', link: awsApiGatewayUrl(health.apiGatewayId || 'umb7hbo965'), linkLabel: 'Open routes' },
      { label: 'Amplify app', value: health.amplifyAppId || 'd20kfrefzf4l9a', link: `https://${AWS_REGION}.console.aws.amazon.com/amplify/home?region=${AWS_REGION}#/${health.amplifyAppId || 'd20kfrefzf4l9a'}`, linkLabel: 'Open Amplify' },
      { label: 'Production URL', value: health.productionUrl || 'https://zappora.co', link: health.productionUrl || 'https://zappora.co', linkLabel: 'Visit site' },
      { label: 'SF2 pipeline', value: health.stepFunction || 'sf2-production-deployment', link: awsStepFunctionUrl(health.stepFunction || 'sf2-production-deployment'), linkLabel: 'Step Functions' },
      { label: 'Tenants table', value: `${sources.tenants?.count ?? 0} rows · ${sources.tenants?.table || 'zappora-tenants'}`, link: awsTableUrl(sources.tenants?.table || 'zappora-tenants'), linkLabel: 'DynamoDB' },
      { label: 'Deployments table', value: `${sources.deployments?.count ?? 0} rows · ${sources.deployments?.table || 'zappora-deployments'}`, link: awsTableUrl(sources.deployments?.table || 'zappora-deployments'), linkLabel: 'DynamoDB' },
      { label: 'Payments table', value: `${sources.payments?.count ?? 0} rows · ${sources.payments?.table || 'zappora-payments'}`, link: awsTableUrl(sources.payments?.table || 'zappora-payments'), linkLabel: 'DynamoDB' },
    ];
    return `
      <section class="panel">
        <div class="panel__head"><div><h3>Infrastructure health</h3><p>Production footprint with deep links to AWS console</p></div></div>
        <div class="health-grid">
          ${cards.map((card) => `
            <article class="health-card is-clickable">
              <div class="health-card__top"><span></span><span class="health-card__status" aria-hidden="true"></span></div>
              <span>${escapeHtml(card.label)}</span>
              <strong>${escapeHtml(card.value)}</strong>
              ${card.link ? `<a class="health-card__link" href="${escapeHtml(card.link)}" target="_blank" rel="noopener">${ICONS.external} ${escapeHtml(card.linkLabel)}</a>` : ''}
            </article>`).join('')}
        </div>
      </section>
      <section class="panel panel--table">
        <div class="panel__head"><div><h3>Platform admin access</h3><p>Allowlisted operators for this console</p></div></div>
        <div class="detail-grid">
          <div class="detail-row"><span>Signed in as</span><strong>${escapeHtml(admin.email)}</strong></div>
          <div class="detail-row"><span>Role</span><strong>Platform Admin</strong></div>
          <div class="detail-row"><span>Account ID</span><strong>${AWS_ACCOUNT}</strong><button type="button" class="btn-copy" data-copy="${AWS_ACCOUNT}">${ICONS.copy}</button></div>
          <div class="detail-row"><span>API base</span><strong>umb7hbo965.execute-api.us-east-1.amazonaws.com</strong></div>
        </div>
      </section>`;
  }

  function formatKpiValue(id, value) {
    const meta = KPI_META[id];
    const formatter = meta?.format || ((v) => v ?? 0);
    return formatter(value);
  }

  function renderSparkline(values = []) {
    const nums = values.map((v) => Number(v) || 0);
    const max = Math.max(...nums, 1);
    if (!nums.length) return '';
    return nums.map((value) => {
      const height = Math.max(12, Math.round((value / max) * 100));
      return `<span style="height:${height}%"></span>`;
    }).join('');
  }

  function renderDonutPanel(items, labelKey, valueKey, emptyTitle, emptyCopy, chartKey) {
    if (!items?.length) return renderEmptyState(emptyTitle, emptyCopy);
    const total = items.reduce((sum, item) => sum + Number(item[valueKey] || 0), 0) || 1;
    const radius = 42;
    const circumference = 2 * Math.PI * radius;
    let offset = 0;
    const segments = items.map((item, index) => {
      const value = Number(item[valueKey] || 0);
      const length = (value / total) * circumference;
      const color = CHART_PALETTE[index % CHART_PALETTE.length];
      const segment = `<circle class="donut__segment" cx="60" cy="60" r="${radius}" stroke="${color}" stroke-dasharray="${length} ${circumference - length}" stroke-dashoffset="${-offset}" />`;
      offset += length;
      return segment;
    }).join('');

    const legend = items.map((item, index) => `
      <button type="button" class="legend-row is-clickable" data-chart-filter="${chartKey}" data-chart-value="${escapeHtml(item[labelKey])}">
        <span class="legend-row__dot" style="background:${CHART_PALETTE[index % CHART_PALETTE.length]}"></span>
        <span>${escapeHtml(item[labelKey])}</span>
        <strong>${Number(item[valueKey] || 0)}</strong>
      </button>`).join('');

    return `
      <div class="chart-panel">
        <svg class="donut" viewBox="0 0 120 120" aria-hidden="true">
          <circle class="donut__track" cx="60" cy="60" r="${radius}" />
          ${segments}
          <text class="donut__center" x="60" y="58" text-anchor="middle">${total}</text>
          <text class="donut__center-sub" x="60" y="72" text-anchor="middle">total</text>
        </svg>
        <div class="chart-legend">${legend}</div>
      </div>`;
  }

  function renderDeploymentRows(rows, interactive = false) {
    if (!rows?.length) {
      return `<tr><td colspan="5">${renderEmptyState('No deployments recorded yet', 'New SF2 runs will appear here automatically.')}</td></tr>`;
    }
    return rows.map((row) => `
      <tr${interactive ? ` class="is-clickable" data-detail="deployment" data-id="${escapeHtml(row.deploymentId)}"` : ''}>
        <td><code>${escapeHtml(row.deploymentId || '—')}</code></td>
        <td>${escapeHtml(row.tenantId || '—')}</td>
        <td>${renderStatusPill(row.status)}</td>
        <td>
          <div class="progress-inline">
            <div class="progress-inline__track"><div class="progress-inline__fill" style="width:${Number(row.percent || 0)}%"></div></div>
            <span>${Number(row.percent || 0)}%</span>
          </div>
        </td>
        <td>${formatDate(row.updatedAt)}</td>
      </tr>`).join('');
  }

  function renderTenantRows(rows, interactive = false) {
    if (!rows?.length) {
      return `<tr><td colspan="5">${renderEmptyState('No tenants yet', 'Live tenants appear after SF2 production deployment completes.')}</td></tr>`;
    }
    return rows.map((row) => `
      <tr${interactive ? ` class="is-clickable" data-detail="tenant" data-id="${escapeHtml(row.tenantId)}"` : ''}>
        <td>
          <div class="tenant-cell">
            <span class="tenant-avatar" style="background:${avatarColor(row.appName)}">${escapeHtml(initials(row.appName))}</span>
            <div class="tenant-meta">
              <strong>${escapeHtml(row.appName || '—')}</strong>
              <span class="table-sub">${escapeHtml(row.tenantId || '—')}</span>
            </div>
          </div>
        </td>
        <td><span class="status-pill is-neutral">${escapeHtml(normalizePlanLabel(row.planId))}</span></td>
        <td>${escapeHtml(row.vertical || '—')}</td>
        <td>${renderStatusPill(row.status)}</td>
        <td>
          ${row.webUrl ? `<a class="table-link" href="${escapeHtml(row.webUrl)}" target="_blank" rel="noopener" data-stop-propagation="true">${ICONS.external} Launch</a>` : '—'}
        </td>
      </tr>`).join('');
  }

  function renderPaymentRows(rows, interactive = false) {
    if (!rows?.length) {
      return `<tr><td colspan="5">${renderEmptyState('No payments yet', 'Razorpay captures will appear here after checkout.')}</td></tr>`;
    }
    return rows.map((row) => `
      <tr${interactive ? ` class="is-clickable" data-detail="payment" data-id="${escapeHtml(row.paymentId)}"` : ''}>
        <td><code>${escapeHtml(row.paymentId || '—')}</code></td>
        <td>${escapeHtml(row.planName || normalizePlanLabel(row.planId) || '—')}</td>
        <td>${formatCurrency(row.amountInr)}</td>
        <td>${renderStatusPill(row.status)}</td>
        <td>${formatDate(row.capturedAt)}</td>
      </tr>`).join('');
  }

  function renderOnboardingRows(rows) {
    if (!rows?.length) {
      return `<tr><td colspan="4">${renderEmptyState('No onboarding records', 'Workspace payloads appear during customer onboarding.')}</td></tr>`;
    }
    return rows.map((row) => `
      <tr class="is-clickable" data-detail="onboarding" data-id="${escapeHtml(row.workspaceId)}">
        <td><code>${escapeHtml(row.workspaceId || '—')}</code></td>
        <td>${escapeHtml(row.appName || '—')}</td>
        <td>${formatDate(row.createdAt)}</td>
        <td>${formatDate(row.updatedAt)}</td>
      </tr>`).join('');
  }

  function uniqueValues(list, field) {
    const values = new Set();
    (list || []).forEach((row) => {
      const value = String(row[field] || '').trim();
      if (value) values.add(value);
    });
    return [...values].sort();
  }

  function matchesSearch(row, fields) {
    if (!searchQuery) return true;
    const haystack = fields.map((field) => String(row[field] || '')).join(' ').toLowerCase();
    return haystack.includes(searchQuery);
  }

  function filterTenants(list) {
    return list.filter((row) => {
      if (filters.planId && String(row.planId) !== String(filters.planId)) return false;
      if (filters.vertical && String(row.vertical).toLowerCase() !== String(filters.vertical).toLowerCase()) return false;
      if (filters.status && String(row.status).toLowerCase() !== String(filters.status).toLowerCase()) return false;
      return matchesSearch(row, ['appName', 'tenantId', 'planId', 'vertical', 'status']);
    });
  }

  function filterDeployments(list) {
    return list.filter((row) => {
      if (filters.status && String(row.status).toLowerCase() !== String(filters.status).toLowerCase()) return false;
      if (filters.window && !withinWindow(row.updatedAt || row.createdAt, filters.window)) return false;
      return matchesSearch(row, ['deploymentId', 'tenantId', 'status']);
    });
  }

  function filterPayments(list) {
    return list.filter((row) => {
      if (filters.status && String(row.status).toLowerCase() !== String(filters.status).toLowerCase()) return false;
      return matchesSearch(row, ['paymentId', 'planId', 'planName', 'razorpayOrderId', 'status']);
    });
  }

  function filterOnboarding(list) {
    return list.filter((row) => matchesSearch(row, ['workspaceId', 'appName']));
  }

  function getFilteredRowsForView() {
    if (view === 'tenants') return filterTenants(catalog?.tenants || []);
    if (view === 'deployments') return filterDeployments(catalog?.deployments || []);
    if (view === 'payments') return filterPayments(catalog?.payments || []);
    if (view === 'onboarding') return filterOnboarding(catalog?.onboarding || []);
    return [];
  }

  function bindSearchInputs() {
    root.querySelectorAll('[data-search-input]').forEach((input) => {
      if (input.dataset.bound) return;
      input.dataset.bound = 'true';
      input.value = searchQuery;
      input.addEventListener('input', () => {
        searchQuery = input.value.trim().toLowerCase();
        renderView();
      });
    });
  }

  function handleGlobalClick(event) {
    const target = event.target.closest('[data-stop-propagation]');
    if (target) event.stopPropagation();

    const navBtn = event.target.closest('[data-nav]');
    if (navBtn && !navBtn.closest('.admin-drawer')) {
      navigate(navBtn.dataset.nav, {});
      return;
    }

    const kpiBtn = event.target.closest('[data-kpi-nav]');
    if (kpiBtn) {
      const mapping = KPI_NAV_MAP[kpiBtn.dataset.kpiNav];
      if (mapping) navigate(mapping.view, mapping.filter || {});
      return;
    }

    const filterBtn = event.target.closest('[data-filter-key]');
    if (filterBtn) {
      const key = filterBtn.dataset.filterKey;
      const value = filterBtn.dataset.filterValue || '';
      filters = { ...filters, [key]: value || undefined };
      if (!value) delete filters[key];
      renderView();
      return;
    }

    const chartBtn = event.target.closest('[data-chart-filter]');
    if (chartBtn) {
      const chartKey = chartBtn.dataset.chartFilter;
      const chartValue = chartBtn.dataset.chartValue;
      const mapping = CHART_FILTER_MAP[chartKey];
      if (mapping) navigate(mapping.view, { [mapping.field]: chartValue });
      return;
    }

    const detailRow = event.target.closest('[data-detail]');
    if (detailRow) {
      openDrawer(detailRow.dataset.detail, detailRow.dataset.id);
      return;
    }

    const copyBtn = event.target.closest('[data-copy]');
    if (copyBtn) {
      copyText(copyBtn.dataset.copy);
      return;
    }
  }

  function openDrawer(type, id) {
    drawer = { type, id };
    const panel = root.querySelector('#admin-drawer');
    const typeEl = root.querySelector('#admin-drawer-type');
    const titleEl = root.querySelector('#admin-drawer-title');
    const bodyEl = root.querySelector('#admin-drawer-body');
    const footEl = root.querySelector('#admin-drawer-foot');
    if (!panel || !bodyEl) return;

    let content = { title: id, body: '', actions: '' };
    if (type === 'tenant') content = buildTenantDrawer(findTenant(id));
    else if (type === 'deployment') content = buildDeploymentDrawer(findDeployment(id));
    else if (type === 'payment') content = buildPaymentDrawer(findPayment(id));
    else if (type === 'onboarding') content = buildOnboardingDrawer(findOnboarding(id));

    typeEl.textContent = type.toUpperCase();
    titleEl.textContent = content.title;
    bodyEl.innerHTML = content.body;
    footEl.innerHTML = content.actions;
    panel.classList.remove('is-hidden');
    panel.setAttribute('aria-hidden', 'false');
  }

  function closeDrawer() {
    drawer = null;
    const panel = root.querySelector('#admin-drawer');
    if (!panel) return;
    panel.classList.add('is-hidden');
    panel.setAttribute('aria-hidden', 'true');
  }

  function findTenant(id) {
    return (catalog?.tenants || []).find((row) => row.tenantId === id);
  }

  function findDeployment(id) {
    return (catalog?.deployments || []).find((row) => row.deploymentId === id);
  }

  function findPayment(id) {
    return (catalog?.payments || []).find((row) => row.paymentId === id);
  }

  function findOnboarding(id) {
    return (catalog?.onboarding || []).find((row) => row.workspaceId === id);
  }

  function detailRow(label, value, copyValue = '') {
    const copy = copyValue || (typeof value === 'string' ? value : '');
    return `
      <div class="detail-row">
        <span>${escapeHtml(label)}</span>
        <strong>${escapeHtml(value || '—')}</strong>
        ${copy ? `<button type="button" class="btn-copy" data-copy="${escapeHtml(copy)}" title="Copy">${ICONS.copy}</button>` : ''}
      </div>`;
  }

  function buildTenantDrawer(row) {
    if (!row) return { title: 'Tenant not found', body: renderEmptyState('Record missing', 'This tenant may have been removed.'), actions: '' };
    const relatedDeployments = (catalog?.deployments || []).filter((d) => d.tenantId === row.tenantId);
    const relatedPayments = (catalog?.payments || []).filter((p) => p.deploymentId && relatedDeployments.some((d) => d.deploymentId === p.deploymentId));
    return {
      title: row.appName || row.tenantId,
      body: `
        <div class="detail-grid">
          ${detailRow('Tenant ID', row.tenantId, row.tenantId)}
          ${detailRow('Plan', normalizePlanLabel(row.planId))}
          ${detailRow('Vertical', row.vertical)}
          ${detailRow('Status', row.status)}
          ${detailRow('Project ID', row.projectId, row.projectId)}
          ${detailRow('Web URL', row.webUrl, row.webUrl)}
          ${detailRow('API URL', row.apiUrl, row.apiUrl)}
          ${detailRow('Scale profile', row.scaleProfile)}
          ${detailRow('Compliance zone', row.complianceZone)}
          ${detailRow('Features', (row.features || []).join(', ') || '—')}
          ${detailRow('Created', formatDate(row.createdAt))}
          ${detailRow('Updated', formatDate(row.updatedAt))}
        </div>
        <div class="drawer-section">
          <h3>Related deployments (${relatedDeployments.length})</h3>
          ${relatedDeployments.slice(0, 5).map((d) => `
            <button type="button" class="drawer-link-row" data-detail="deployment" data-id="${escapeHtml(d.deploymentId)}">
              <code>${escapeHtml(d.deploymentId)}</code>
              ${renderStatusPill(d.status)}
            </button>`).join('') || '<p class="drawer-muted">No deployments linked.</p>'}
        </div>
        <div class="drawer-section">
          <h3>Related payments (${relatedPayments.length})</h3>
          ${relatedPayments.slice(0, 5).map((p) => `
            <button type="button" class="drawer-link-row" data-detail="payment" data-id="${escapeHtml(p.paymentId)}">
              <span>${formatCurrency(p.amountInr)}</span>
              ${renderStatusPill(p.status)}
            </button>`).join('') || '<p class="drawer-muted">No payments linked.</p>'}
        </div>`,
      actions: `
        ${row.webUrl ? `<a class="btn btn--primary" href="${escapeHtml(row.webUrl)}" target="_blank" rel="noopener">${ICONS.external} Open tenant app</a>` : ''}
        <button type="button" class="btn btn--ghost" data-nav="deployments">View deployments</button>`,
    };
  }

  function buildDeploymentDrawer(row) {
    if (!row) return { title: 'Deployment not found', body: renderEmptyState('Record missing', 'Refresh to reload catalog.'), actions: '' };
    const execUrl = awsExecutionUrl(row.executionArn);
    const tenant = findTenant(row.tenantId);
    return {
      title: row.deploymentId,
      body: `
        <div class="detail-grid">
          ${detailRow('Deployment ID', row.deploymentId, row.deploymentId)}
          ${detailRow('Tenant ID', row.tenantId, row.tenantId)}
          ${detailRow('Status', row.status)}
          ${detailRow('Progress', `${row.percent || 0}%`)}
          ${detailRow('Execution ARN', row.executionArn, row.executionArn)}
          ${detailRow('Error', row.errorMessage || '—')}
          ${detailRow('Created', formatDate(row.createdAt))}
          ${detailRow('Updated', formatDate(row.updatedAt))}
        </div>
        ${tenant ? `<div class="drawer-section"><h3>Tenant</h3><button type="button" class="drawer-link-row" data-detail="tenant" data-id="${escapeHtml(tenant.tenantId)}"><strong>${escapeHtml(tenant.appName)}</strong></button></div>` : ''}`,
      actions: `
        ${execUrl ? `<a class="btn btn--primary" href="${escapeHtml(execUrl)}" target="_blank" rel="noopener">${ICONS.external} Open in Step Functions</a>` : ''}
        ${tenant?.webUrl ? `<a class="btn btn--ghost" href="${escapeHtml(tenant.webUrl)}" target="_blank" rel="noopener">${ICONS.external} Tenant app</a>` : ''}`,
    };
  }

  function buildPaymentDrawer(row) {
    if (!row) return { title: 'Payment not found', body: renderEmptyState('Record missing', 'Refresh to reload catalog.'), actions: '' };
    const deployment = findDeployment(row.deploymentId);
    return {
      title: row.paymentId,
      body: `
        <div class="detail-grid">
          ${detailRow('Payment ID', row.paymentId, row.paymentId)}
          ${detailRow('Amount', formatCurrency(row.amountInr))}
          ${detailRow('Status', row.status)}
          ${detailRow('Plan', row.planName || normalizePlanLabel(row.planId))}
          ${detailRow('Provider', row.provider)}
          ${detailRow('Razorpay order', row.razorpayOrderId, row.razorpayOrderId)}
          ${detailRow('Razorpay payment', row.razorpayPaymentId, row.razorpayPaymentId)}
          ${detailRow('Receipt', row.receipt, row.receipt)}
          ${detailRow('Deployment ID', row.deploymentId, row.deploymentId)}
          ${detailRow('User ID', row.userId, row.userId)}
          ${detailRow('Captured', formatDate(row.capturedAt))}
        </div>
        ${deployment ? `<div class="drawer-section"><h3>Deployment</h3><button type="button" class="drawer-link-row" data-detail="deployment" data-id="${escapeHtml(deployment.deploymentId)}"><code>${escapeHtml(deployment.deploymentId)}</code></button></div>` : ''}`,
      actions: `
        <a class="btn btn--ghost" href="https://dashboard.razorpay.com/app/payments" target="_blank" rel="noopener">${ICONS.external} Razorpay dashboard</a>`,
    };
  }

  function buildOnboardingDrawer(row) {
    if (!row) return { title: 'Onboarding not found', body: renderEmptyState('Record missing', 'Refresh to reload catalog.'), actions: '' };
    return {
      title: row.appName || row.workspaceId,
      body: `
        <div class="detail-grid">
          ${detailRow('Workspace ID', row.workspaceId, row.workspaceId)}
          ${detailRow('App name', row.appName)}
          ${detailRow('Created', formatDate(row.createdAt))}
          ${detailRow('Updated', formatDate(row.updatedAt))}
        </div>`,
      actions: `<button type="button" class="btn btn--ghost" data-nav="onboarding">Back to list</button>`,
    };
  }

  async function copyText(value) {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(String(value));
      setAlert('Copied to clipboard', 'good');
      setTimeout(() => setAlert(''), 1800);
    } catch {
      setAlert('Could not copy — select text manually', 'warn');
    }
  }

  function exportCurrentView() {
    let rows = [];
    let headers = [];
    if (view === 'tenants') {
      rows = filterTenants(catalog?.tenants || []);
      headers = ['tenantId', 'appName', 'planId', 'vertical', 'status', 'webUrl', 'updatedAt'];
    } else if (view === 'deployments') {
      rows = filterDeployments(catalog?.deployments || []);
      headers = ['deploymentId', 'tenantId', 'status', 'percent', 'updatedAt'];
    } else if (view === 'payments') {
      rows = filterPayments(catalog?.payments || []);
      headers = ['paymentId', 'planName', 'amountInr', 'status', 'capturedAt'];
    } else if (view === 'onboarding') {
      rows = filterOnboarding(catalog?.onboarding || []);
      headers = ['workspaceId', 'appName', 'createdAt', 'updatedAt'];
    } else {
      setAlert('Switch to a registry view to export CSV', 'warn');
      return;
    }
    if (!rows.length) {
      setAlert('Nothing to export for current filters', 'warn');
      return;
    }
    const csv = [headers.join(',')].concat(rows.map((row) => headers.map((key) => `"${String(row[key] ?? '').replace(/"/g, '""')}"`).join(','))).join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `zappora-${view}-${new Date().toISOString().slice(0, 10)}.csv`;
    link.click();
    URL.revokeObjectURL(url);
    setAlert(`Exported ${rows.length} rows`, 'good');
    setTimeout(() => setAlert(''), 2000);
  }

  function setAlert(message, tone = 'warn') {
    const alert = root.querySelector('#admin-alert');
    if (!alert) return;
    if (!message) {
      alert.textContent = '';
      alert.classList.add('is-hidden');
      alert.classList.remove('is-good');
      return;
    }
    alert.textContent = message;
    alert.classList.remove('is-hidden');
    alert.classList.toggle('is-good', tone === 'good');
  }

  function setLiveBadge(text, tone = 'good') {
    const badge = root.querySelector('#admin-live-badge');
    if (!badge) return;
    badge.textContent = text;
    badge.classList.remove('is-warn', 'is-bad');
    if (tone === 'warn') badge.classList.add('is-warn');
    if (tone === 'bad') badge.classList.add('is-bad');
  }

  function updateSyncMeta() {
    const updated = root.querySelector('#admin-updated-at');
    if (updated) {
      updated.textContent = catalog?.updatedAt
        ? `Last sync ${formatDate(catalog.updatedAt)}`
        : 'Sync pending';
    }
  }

  async function refresh(manual = false) {
    if (refreshInFlight) return;
    refreshInFlight = true;
    const refreshBtn = root.querySelector('#admin-refresh');
    if (manual && refreshBtn) refreshBtn.disabled = true;
    try {
      catalog = await fetchCatalog({ forceRefresh: manual });
      updateNav();
      renderView();
      setLiveBadge('Live telemetry', 'good');
      setAlert('');
      if (manual) {
        setLiveBadge(`Updated ${new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`, 'good');
      }
    } catch (error) {
      setAlert(`${error.message || 'Could not refresh platform telemetry.'}${manual ? ' — try again shortly.' : ''}`);
      setLiveBadge(manual ? 'Refresh failed' : 'Refresh delayed', 'warn');
      throw error;
    } finally {
      refreshInFlight = false;
      if (refreshBtn) refreshBtn.disabled = false;
    }
  }

  return {
    mount,
    refresh,
    getView: () => view,
  };
}
