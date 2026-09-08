import { AuthService } from '../components/auth/auth-service.js';
import { getAuthState } from '../components/auth.js';
import { getHomeHref } from '../components/dashboard-paths.js';
import {
  clearAdminAuthRedirectGuard,
  clearInvalidAuthSession,
  ensurePlatformSession,
  fetchPlatformBiSummary,
  isAllowlistedAdminEmail,
  redirectToPlatformLogin,
  verifyPlatformAdminAccess,
} from '../components/platform-admin.js';

const root = document.getElementById('admin-root');
const POLL_MS = 30000;

let pollTimer = null;
let lastSummary = null;
let activeAdmin = null;
let dashboardMounted = false;
let refreshInFlight = false;
let lastError = '';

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

const ICONS = {
  chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 3v18h18"/><path d="M7 14l4-4 3 3 5-6"/></svg>',
  refresh: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>',
  search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3-3"/></svg>',
  revenue: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2v20M17 5H9.5a3.5 3.5 0 100 7H14a3.5 3.5 0 110 7H6"/></svg>',
  tenants: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75"/></svg>',
  deploy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/></svg>',
  success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 11-5.93-9.14"/><path d="M22 4L12 14.01l-3-3"/></svg>',
  external: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 01-2 2H5a2 2 0 01-2-2V8a2 2 0 012-2h6"/><path d="M15 3h6v6"/><path d="M10 14L21 3"/></svg>',
};

const KPI_IDS = [...HERO_KPI_IDS, ...METRIC_KPI_IDS];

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

function renderGate({ title, message, email = '', primaryLabel, primaryHref, secondaryLabel, secondaryAction }) {
  dashboardMounted = false;
  root.innerHTML = `
    <div class="admin-gate">
      <div class="admin-gate__panel">
        <div class="admin-brand admin-brand--center">zappora <span>ops</span></div>
        <h1>${escapeHtml(title)}</h1>
        <p>${escapeHtml(message)}</p>
        ${email ? `<p class="admin-session-email">Signed in as <strong>${escapeHtml(email)}</strong></p>` : ''}
        <div class="admin-gate-actions">
          ${primaryHref ? `<a href="${escapeHtml(primaryHref)}" class="btn btn--primary">${escapeHtml(primaryLabel)}</a>` : ''}
          ${secondaryLabel ? `<button type="button" class="btn btn--ghost" id="admin-gate-secondary">${escapeHtml(secondaryLabel)}</button>` : ''}
        </div>
      </div>
    </div>`;

  document.getElementById('admin-gate-secondary')?.addEventListener('click', secondaryAction);
}

function renderAccessDenied(message, email = '') {
  renderGate({
    title: 'Access restricted',
    message,
    email,
    primaryLabel: 'Back to Zappora',
    primaryHref: getHomeHref(),
    secondaryLabel: 'Switch account',
    secondaryAction: () => AuthService.logout(),
  });
}

function renderSessionIssue(message) {
  const user = getAuthState().user || AuthService.getCurrentUser();
  dashboardMounted = false;
  root.innerHTML = `
    <div class="admin-gate">
      <div class="admin-gate__panel">
        <div class="admin-brand admin-brand--center">zappora <span>ops</span></div>
        <h1>Session needs attention</h1>
        <p>${escapeHtml(message)}</p>
        ${user?.email ? `<p class="admin-session-email">Signed in as <strong>${escapeHtml(user.email)}</strong></p>` : ''}
        <div class="admin-gate-actions">
          <button type="button" class="btn btn--primary" id="admin-retry">Retry</button>
          <button type="button" class="btn btn--ghost" id="admin-signin-again">Sign in again</button>
        </div>
      </div>
    </div>`;
  document.getElementById('admin-retry')?.addEventListener('click', () => init(true));
  document.getElementById('admin-signin-again')?.addEventListener('click', () => redirectToPlatformLogin());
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

function renderSparkline(values = []) {
  const nums = values.map((v) => Number(v) || 0);
  const max = Math.max(...nums, 1);
  if (!nums.length) return '';
  return nums.map((value) => {
    const height = Math.max(12, Math.round((value / max) * 100));
    return `<span style="height:${height}%"></span>`;
  }).join('');
}

function renderDonutPanel(items, labelKey, valueKey, emptyTitle, emptyCopy) {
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
    <div class="legend-row">
      <span class="legend-row__dot" style="background:${CHART_PALETTE[index % CHART_PALETTE.length]}"></span>
      <span>${escapeHtml(item[labelKey])}</span>
      <strong>${Number(item[valueKey] || 0)}</strong>
    </div>`).join('');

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

function renderBarList(items, labelKey, valueKey) {
  if (!items?.length) return '';
  const max = Math.max(...items.map((item) => Number(item[valueKey] || 0)), 1);
  return items.map((item) => {
    const value = Number(item[valueKey] || 0);
    const width = Math.round((value / max) * 100);
    return `
      <div class="bar-row">
        <span>${escapeHtml(item[labelKey])}</span>
        <div class="bar-track"><div class="bar-fill" style="width:${width}%"></div></div>
        <strong>${value}</strong>
      </div>`;
  }).join('');
}

function renderEmptyState(title, copy) {
  return `
    <div class="admin-empty">
      <strong>${escapeHtml(title)}</strong>
      <span>${escapeHtml(copy)}</span>
    </div>`;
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

function renderDeploymentRows(rows) {
  if (!rows?.length) {
    return `<tr><td colspan="5">${renderEmptyState('No deployments recorded yet', 'New SF2 runs will appear here automatically.')}</td></tr>`;
  }
  return rows.map((row) => `
    <tr>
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

function renderTenantRows(rows) {
  if (!rows?.length) {
    return `<tr><td colspan="5">${renderEmptyState('No tenants yet', 'Live tenants appear after SF2 production deployment completes.')}</td></tr>`;
  }
  return rows.map((row) => `
    <tr>
      <td>
        <div class="tenant-cell">
          <span class="tenant-avatar" style="background:${avatarColor(row.appName)}">${escapeHtml(initials(row.appName))}</span>
          <div class="tenant-meta">
            <strong>${escapeHtml(row.appName || '—')}</strong>
            <span class="table-sub">${escapeHtml(row.tenantId || '—')}</span>
          </div>
        </div>
      </td>
      <td><span class="status-pill is-neutral">${escapeHtml(String(row.planId || '—').replace('_monthly', ''))}</span></td>
      <td>${escapeHtml(row.vertical || '—')}</td>
      <td>${renderStatusPill(row.status)}</td>
      <td>${row.webUrl ? `<a class="table-link" href="${escapeHtml(row.webUrl)}" target="_blank" rel="noopener">${ICONS.external} Launch</a>` : '—'}</td>
    </tr>`).join('');
}

function renderPaymentRows(rows) {
  if (!rows?.length) {
    return `<tr><td colspan="5">${renderEmptyState('No payments yet', 'Razorpay captures will appear here after checkout.')}</td></tr>`;
  }
  return rows.map((row) => `
    <tr>
      <td><code>${escapeHtml(row.paymentId || '—')}</code></td>
      <td>${escapeHtml(row.planName || row.planId || '—')}</td>
      <td>${formatCurrency(row.amountInr)}</td>
      <td>${renderStatusPill(row.status)}</td>
      <td>${formatDate(row.capturedAt)}</td>
    </tr>`).join('');
}

function renderHealthCards(health = {}, sources = {}) {
  const cards = [
    { label: 'Region', value: health.region || 'us-east-1' },
    { label: 'API Gateway', value: health.apiGatewayId || 'umb7hbo965' },
    { label: 'Amplify app', value: health.amplifyAppId || 'd20kfrefzf4l9a' },
    { label: 'Production URL', value: health.productionUrl || 'https://zappora.co' },
    { label: 'SF2 pipeline', value: health.stepFunction || 'sf2-production-deployment' },
    { label: 'Tenants table', value: `${sources.tenants?.count ?? 0} rows` },
    { label: 'Deployments table', value: `${sources.deployments?.count ?? 0} rows` },
    { label: 'Payments table', value: `${sources.payments?.count ?? 0} rows` },
  ];
  return cards.map((card) => `
    <article class="health-card">
      <div class="health-card__top"><span></span><span class="health-card__status" aria-hidden="true"></span></div>
      <span>${escapeHtml(card.label)}</span>
      <strong>${escapeHtml(card.value)}</strong>
    </article>`).join('');
}

function bindDeploymentSearch() {
  const input = document.getElementById('admin-deploy-search');
  const body = document.getElementById('admin-deployments-body');
  if (!input || !body || input.dataset.bound) return;
  input.dataset.bound = 'true';
  input.addEventListener('input', () => {
    const query = input.value.trim().toLowerCase();
    body.querySelectorAll('tr').forEach((row) => {
      const text = row.textContent?.toLowerCase() || '';
      row.style.display = !query || text.includes(query) ? '' : 'none';
    });
  });
}

function mountDashboard(admin) {
  activeAdmin = admin;
  dashboardMounted = true;
  root.innerHTML = `
    <div class="admin-shell">
      <aside class="admin-sidebar">
        <div class="admin-sidebar__logo">
          <div class="admin-sidebar__logo-mark">Z</div>
          <div class="admin-brand">zappora <span>ops</span></div>
        </div>
        <p class="admin-sidebar__section">Operations</p>
        <div class="admin-user">
          <div class="admin-user__avatar">${escapeHtml(initials(admin.email))}</div>
          <span>Signed in</span>
          <strong>${escapeHtml(admin.email)}</strong>
          <em>Platform Admin</em>
        </div>
        <nav class="admin-nav" aria-label="Platform admin">
          <button type="button" class="is-active">${ICONS.chart} Executive BI</button>
        </nav>
        <div class="admin-sidebar__footer">
          <a href="../dashboard/dashboard.html" class="btn btn--ghost btn--block">Customer dashboard</a>
          <button type="button" class="btn btn--ghost btn--block" id="admin-logout">Sign out</button>
        </div>
      </aside>
      <main class="admin-main">
        <div class="admin-alert is-hidden" id="admin-alert" role="status"></div>

        <header class="admin-command">
          <div>
            <div class="admin-command__breadcrumb">Zappora Ops / <strong>Executive BI</strong></div>
            <h1>Platform Command Center</h1>
          </div>
          <div class="admin-command__meta">
            <span class="live-badge" id="admin-live-badge">Connecting</span>
            <span class="admin-sync" id="admin-updated-at">Sync pending</span>
            <div class="admin-actions">
              <button type="button" class="btn btn--primary" id="admin-refresh">${ICONS.refresh} Refresh</button>
            </div>
          </div>
        </header>

        <section class="admin-hero" id="admin-hero-grid">
          ${HERO_KPI_IDS.map((id, index) => `
            <article class="hero-card" data-hero-kpi="${id}" style="animation-delay:${index * 60}ms">
              <div class="hero-card__head">
                <span class="hero-card__label"></span>
                <span class="hero-card__icon">${ICONS[id === 'estimatedMrrInr' || id === 'capturedRevenue30dInr' ? 'revenue' : id === 'liveTenants' ? 'tenants' : id === 'deploymentSuccessRate' ? 'success' : 'deploy']}</span>
              </div>
              <strong class="hero-card__value">—</strong>
              <small class="hero-card__hint"></small>
              ${id === 'capturedRevenue30dInr' ? '<div class="hero-card__spark" id="admin-revenue-spark"></div>' : ''}
            </article>`).join('')}
        </section>

        <section class="admin-metrics" id="admin-metrics-strip">
          ${METRIC_KPI_IDS.map((id, index) => `
            <article class="metric-chip" data-kpi="${id}" style="animation-delay:${(index + 4) * 40}ms">
              <span></span><strong>—</strong>
            </article>`).join('')}
        </section>

        <section class="panel-grid panel-grid--triple">
          <article class="panel">
            <div class="panel__head"><div><h3>Plan mix</h3><p>Live tenant subscriptions</p></div></div>
            <div id="admin-plans"></div>
          </article>
          <article class="panel">
            <div class="panel__head"><div><h3>Vertical footprint</h3><p>Industry distribution</p></div></div>
            <div id="admin-verticals"></div>
          </article>
          <article class="panel">
            <div class="panel__head"><div><h3>Pipeline status</h3><p>SF2 deployment states</p></div></div>
            <div id="admin-deploy-status"></div>
          </article>
        </section>

        <section class="panel panel--table">
          <div class="panel__head">
            <div><h3>Deployment queue</h3><p id="admin-deploy-count">Latest SF2 runs</p></div>
          </div>
          <div class="panel__toolbar">
            <label class="panel__search">
              ${ICONS.search}
              <input type="search" id="admin-deploy-search" placeholder="Filter by tenant, ID, or status..." autocomplete="off">
            </label>
          </div>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
              <tbody id="admin-deployments-body"></tbody>
            </table>
          </div>
        </section>

        <section class="panel-grid">
          <article class="panel panel--table">
            <div class="panel__head"><div><h3>Live tenants</h3><p>Production workspaces</p></div></div>
            <div class="table-wrap">
              <table class="table">
                <thead><tr><th>Application</th><th>Plan</th><th>Vertical</th><th>Status</th><th>Frontend</th></tr></thead>
                <tbody id="admin-tenants-body"></tbody>
              </table>
            </div>
          </article>
          <article class="panel panel--table">
            <div class="panel__head"><div><h3>Payment ledger</h3><p>Razorpay captures</p></div></div>
            <div class="table-wrap">
              <table class="table">
                <thead><tr><th>Payment</th><th>Plan</th><th>Amount</th><th>Status</th><th>Captured</th></tr></thead>
                <tbody id="admin-payments-body"></tbody>
              </table>
            </div>
          </article>
        </section>

        <section class="panel">
          <div class="panel__head"><div><h3>Infrastructure health</h3><p>Production footprint & data sources</p></div></div>
          <div class="health-grid" id="admin-health"></div>
        </section>
      </main>
    </div>`;

  document.getElementById('admin-logout').addEventListener('click', () => {
    stopPolling();
    AuthService.logout();
  });
  document.getElementById('admin-refresh').addEventListener('click', () => refreshBi(true));
  bindDeploymentSearch();
}

const KPI_META = {
  liveTenants: { label: 'Live tenants', hint: 'Active production tenants' },
  totalTenants: { label: 'Total tenants', hint: 'All registered workspaces' },
  estimatedMrrInr: { label: 'Estimated MRR', hint: 'Based on live plan mix', format: formatCurrency },
  deploymentSuccessRate: { label: 'Deploy success rate', hint: 'Completed vs failed', format: formatPercent },
  deployments24h: { label: 'Deployments (24h)', hint: 'Rolling daily volume' },
  deployments7d: { label: 'Deployments (7d)', hint: 'Weekly throughput' },
  deploymentsTotal: { label: 'Total deployments', hint: 'All-time SF2 records' },
  capturedRevenueInr: { label: 'Captured revenue', hint: 'All-time Razorpay INR' },
  capturedRevenue30dInr: { label: 'Revenue (30d)', hint: 'Captured in last 30 days' },
  capturedPayments: { label: 'Captured payments', hint: 'Successful checkout count' },
  onboardingRecords: { label: 'Onboarding records', hint: 'Workspace onboarding payloads' },
};

function updateKpis(kpis = {}) {
  HERO_KPI_IDS.forEach((id) => {
    const card = root.querySelector(`[data-hero-kpi="${id}"]`);
    if (!card) return;
    const meta = KPI_META[id];
    const formatter = meta.format || ((value) => value ?? 0);
    card.querySelector('.hero-card__label').textContent = meta.label;
    card.querySelector('.hero-card__value').textContent = formatter(kpis[id]);
    card.querySelector('.hero-card__hint').textContent = meta.hint;
  });

  METRIC_KPI_IDS.forEach((id) => {
    const chip = root.querySelector(`[data-kpi="${id}"]`);
    if (!chip) return;
    const meta = KPI_META[id];
    const formatter = meta.format || ((value) => value ?? 0);
    chip.querySelector('span').textContent = meta.label;
    chip.querySelector('strong').textContent = formatter(kpis[id]);
  });

  const updated = document.getElementById('admin-updated-at');
  if (updated) {
    updated.textContent = lastSummary?.updatedAt
      ? `Last sync ${formatDate(lastSummary.updatedAt)}`
      : 'Sync pending';
  }
}

function updateChartSection(elementId, items, labelKey, valueKey, emptyTitle, emptyCopy) {
  const node = document.getElementById(elementId);
  if (!node) return;
  node.innerHTML = renderDonutPanel(items, labelKey, valueKey, emptyTitle, emptyCopy);
}

function updateDashboard(summary) {
  if (!dashboardMounted) mountDashboard(activeAdmin || { email: 'Admin', role: 'platform_admin' });
  lastSummary = summary || {};
  const kpis = lastSummary.kpis || {};

  updateKpis(kpis);
  updateChartSection('admin-plans', lastSummary.plans, 'planId', 'count', 'No plan data yet', 'Plans appear once tenants go live.');
  updateChartSection('admin-verticals', lastSummary.verticals, 'vertical', 'count', 'No vertical data yet', 'Vertical mix fills in after deployments.');
  updateChartSection('admin-deploy-status', lastSummary.deploymentStatus, 'status', 'count', 'No deployment status yet', 'SF2 runs will populate this chart.');

  const spark = document.getElementById('admin-revenue-spark');
  if (spark) {
    spark.innerHTML = renderSparkline((lastSummary.recentPayments || []).map((p) => p.amountInr).reverse());
  }

  const deployBody = document.getElementById('admin-deployments-body');
  if (deployBody) deployBody.innerHTML = renderDeploymentRows(lastSummary.recentDeployments);

  const tenantBody = document.getElementById('admin-tenants-body');
  if (tenantBody) tenantBody.innerHTML = renderTenantRows(lastSummary.recentTenants);

  const paymentBody = document.getElementById('admin-payments-body');
  if (paymentBody) paymentBody.innerHTML = renderPaymentRows(lastSummary.recentPayments);

  const health = document.getElementById('admin-health');
  if (health) health.innerHTML = renderHealthCards(lastSummary.platformHealth, lastSummary.dataSources);

  const deployCount = document.getElementById('admin-deploy-count');
  if (deployCount) deployCount.textContent = `${lastSummary.recentDeployments?.length || 0} active records in queue`;

  bindDeploymentSearch();
  setLiveBadge('Live telemetry', 'good');
  setAlert('');
}

function setLiveBadge(text, tone = 'good') {
  const badge = document.getElementById('admin-live-badge');
  if (!badge) return;
  badge.textContent = text;
  badge.classList.remove('is-warn', 'is-bad');
  if (tone === 'warn') badge.classList.add('is-warn');
  if (tone === 'bad') badge.classList.add('is-bad');
}

function setAlert(message) {
  lastError = message || '';
  const alert = document.getElementById('admin-alert');
  if (!alert) return;
  if (!message) {
    alert.textContent = '';
    alert.classList.add('is-hidden');
    return;
  }
  alert.textContent = message;
  alert.classList.remove('is-hidden');
}

async function refreshBi(manual = false) {
  if (refreshInFlight) return;
  refreshInFlight = true;
  const refreshBtn = document.getElementById('admin-refresh');
  if (manual && refreshBtn) refreshBtn.disabled = true;

  try {
    const summary = await fetchPlatformBiSummary();
    updateDashboard(summary);
    clearAdminAuthRedirectGuard();
    if (manual) {
      setLiveBadge(`Updated ${new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`, 'good');
    }
  } catch (error) {
    const message = String(error.message || 'Could not refresh platform telemetry.');
    const lower = message.toLowerCase();
    if (lower.includes('not authorized') || lower.includes('allowlist')) {
      renderAccessDenied(message, AuthService.getCurrentUser()?.email);
      stopPolling();
      return;
    }
    if (lower.includes('sign in') || lower.includes('401') || lower.includes('403')) {
      clearInvalidAuthSession();
      stopPolling();
      redirectToPlatformLogin();
      return;
    }
    setAlert(`${message} — ${manual ? 'try again shortly.' : 'retrying on next interval.'}`);
    setLiveBadge(manual ? 'Refresh failed' : 'Refresh delayed', 'warn');
    console.warn('[Platform Admin] refresh failed:', error);
  } finally {
    refreshInFlight = false;
    if (refreshBtn) refreshBtn.disabled = false;
  }
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(() => refreshBi(false), POLL_MS);
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

async function bootstrap() {
  const user = getAuthState().user || AuthService.getCurrentUser();
  const access = await verifyPlatformAdminAccess(user);

  if (!access.allowed) {
    if (access.reason === 'not_allowlisted') {
      renderAccessDenied(
        'This console is restricted to allowlisted Zappora platform operators.',
        user?.email,
      );
      return;
    }
    if (access.reason === 'no_token' || access.reason === 'api_auth_failed') {
      clearInvalidAuthSession();
      const redirected = redirectToPlatformLogin();
      if (!redirected) {
        renderSessionIssue(
          access.error
            || 'Your Zappora session is missing or invalid. Sign in again with Cognito to load live telemetry.',
        );
      }
      return;
    }
    renderAccessDenied('Unable to verify platform admin access.', user?.email);
    return;
  }

  activeAdmin = access.admin;
  mountDashboard(access.admin);
  setLiveBadge('Loading telemetry', 'warn');

  try {
    await refreshBi(false);
    startPolling();
    clearAdminAuthRedirectGuard();
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (message.includes('sign in') || message.includes('401') || message.includes('403')) {
      clearInvalidAuthSession();
      redirectToPlatformLogin();
      return;
    }
    setAlert(`${error.message || 'Telemetry unavailable'} — auto-retry enabled.`);
    setLiveBadge('Telemetry delayed', 'warn');
    startPolling();
  }
}

async function init(isRetry = false) {
  if (!isRetry) document.body.classList.add('admin-loading');

  const hasSession = await ensurePlatformSession();
  const user = getAuthState().user || AuthService.getCurrentUser();

  if (!hasSession) {
    clearInvalidAuthSession();
    const redirected = redirectToPlatformLogin();
    if (!redirected) {
      renderSessionIssue('Sign in with your allowlisted Zappora account to open the operations console.');
    }
    document.body.classList.remove('admin-loading');
    return;
  }

  if (!isAllowlistedAdminEmail(user?.email)) {
    renderAccessDenied(
      'This console is restricted to allowlisted Zappora platform operators.',
      user?.email,
    );
    document.body.classList.remove('admin-loading');
    return;
  }

  try {
    await bootstrap();
    document.body.classList.remove('admin-loading');
  } catch (error) {
    console.error('[Platform Admin] bootstrap failed:', error);
    document.body.classList.remove('admin-loading');
    renderSessionIssue(error.message || 'Could not load platform admin telemetry.');
  }
}

init();
window.addEventListener('beforeunload', stopPolling);
