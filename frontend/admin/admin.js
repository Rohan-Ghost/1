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

const KPI_IDS = [
  'liveTenants',
  'totalTenants',
  'estimatedMrrInr',
  'deploymentSuccessRate',
  'deployments24h',
  'deployments7d',
  'deploymentsTotal',
  'capturedRevenueInr',
  'capturedRevenue30dInr',
  'capturedPayments',
  'onboardingRecords',
];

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
        <strong>${escapeHtml(row.appName || '—')}</strong>
        <span class="table-sub">${escapeHtml(row.tenantId || '—')}</span>
      </td>
      <td>${escapeHtml(row.planId || '—')}</td>
      <td>${escapeHtml(row.vertical || '—')}</td>
      <td>${renderStatusPill(row.status)}</td>
      <td>${row.webUrl ? `<a class="table-link" href="${escapeHtml(row.webUrl)}" target="_blank" rel="noopener">Open app</a>` : '—'}</td>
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
      <span>${escapeHtml(card.label)}</span>
      <strong>${escapeHtml(card.value)}</strong>
    </article>`).join('');
}

function mountDashboard(admin) {
  activeAdmin = admin;
  dashboardMounted = true;
  root.innerHTML = `
    <div class="admin-shell">
      <aside class="admin-sidebar">
        <div class="admin-brand">zappora <span>ops</span></div>
        <div class="admin-user">
          <span>Signed in</span>
          <strong>${escapeHtml(admin.email)}</strong>
          <em>Platform Admin</em>
        </div>
        <nav class="admin-nav" aria-label="Platform admin">
          <button type="button" class="is-active">Business Intelligence</button>
        </nav>
        <div class="admin-sidebar__footer">
          <a href="../dashboard/dashboard.html" class="btn btn--ghost btn--block">Customer dashboard</a>
          <button type="button" class="btn btn--ghost btn--block" id="admin-logout">Sign out</button>
        </div>
      </aside>
      <main class="admin-main">
        <div class="admin-alert is-hidden" id="admin-alert" role="status"></div>
        <header class="admin-topbar">
          <div>
            <span class="live-badge" id="admin-live-badge">Connecting telemetry</span>
            <h1>Platform BI Dashboard</h1>
            <p>Executive view of tenants, deployments, payments, onboarding, and platform health across Zappora production.</p>
          </div>
          <div class="admin-actions">
            <button type="button" class="btn btn--ghost" id="admin-refresh">Refresh now</button>
          </div>
        </header>

        <section class="kpi-grid" id="admin-kpi-grid">
          ${KPI_IDS.map((id) => `<article class="kpi-card" data-kpi="${id}"><span></span><strong>—</strong><small></small></article>`).join('')}
        </section>

        <section class="panel-grid panel-grid--triple">
          <article class="panel">
            <div class="panel__head"><h3>Plan distribution</h3><span>Live tenants</span></div>
            <div class="bar-list" id="admin-plans"></div>
          </article>
          <article class="panel">
            <div class="panel__head"><h3>Top verticals</h3><span>By tenant count</span></div>
            <div class="bar-list" id="admin-verticals"></div>
          </article>
          <article class="panel">
            <div class="panel__head"><h3>Deployment status</h3><span>Pipeline mix</span></div>
            <div class="bar-list" id="admin-deploy-status"></div>
          </article>
        </section>

        <section class="panel panel--table">
          <div class="panel__head"><h3>Recent deployments</h3><span id="admin-deploy-count">Latest records</span></div>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
              <tbody id="admin-deployments-body"></tbody>
            </table>
          </div>
        </section>

        <section class="panel-grid">
          <article class="panel panel--table">
            <div class="panel__head"><h3>Live tenants</h3><span>Production workspaces</span></div>
            <div class="table-wrap">
              <table class="table">
                <thead><tr><th>App</th><th>Plan</th><th>Vertical</th><th>Status</th><th>Frontend</th></tr></thead>
                <tbody id="admin-tenants-body"></tbody>
              </table>
            </div>
          </article>
          <article class="panel panel--table">
            <div class="panel__head"><h3>Recent payments</h3><span>Razorpay captures</span></div>
            <div class="table-wrap">
              <table class="table">
                <thead><tr><th>Payment</th><th>Plan</th><th>Amount</th><th>Status</th><th>Captured</th></tr></thead>
                <tbody id="admin-payments-body"></tbody>
              </table>
            </div>
          </article>
        </section>

        <section class="panel">
          <div class="panel__head"><h3>Platform health</h3><span>Backend + frontend footprint</span></div>
          <div class="health-grid" id="admin-health"></div>
        </section>
      </main>
    </div>`;

  document.getElementById('admin-logout').addEventListener('click', () => {
    stopPolling();
    AuthService.logout();
  });
  document.getElementById('admin-refresh').addEventListener('click', () => refreshBi(true));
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
  KPI_IDS.forEach((id) => {
    const card = root.querySelector(`[data-kpi="${id}"]`);
    if (!card) return;
    const meta = KPI_META[id];
    const formatter = meta.format || ((value) => value ?? 0);
    card.querySelector('span').textContent = meta.label;
    card.querySelector('strong').textContent = formatter(kpis[id]);
    card.querySelector('small').textContent = meta.hint;
  });

  const timeCard = root.querySelector('[data-kpi="onboardingRecords"]');
  if (timeCard) {
    const updated = document.getElementById('admin-updated-at');
    if (updated) updated.textContent = formatDate(lastSummary?.updatedAt);
  }
}

function updateBarSection(elementId, items, labelKey, valueKey, emptyTitle, emptyCopy) {
  const node = document.getElementById(elementId);
  if (!node) return;
  node.innerHTML = renderBarList(items, labelKey, valueKey)
    || renderEmptyState(emptyTitle, emptyCopy);
}

function updateDashboard(summary) {
  if (!dashboardMounted) mountDashboard(activeAdmin || { email: 'Admin', role: 'platform_admin' });
  lastSummary = summary || {};
  const kpis = lastSummary.kpis || {};

  updateKpis(kpis);
  updateBarSection('admin-plans', lastSummary.plans, 'planId', 'count', 'No plan data yet', 'Plans appear once tenants go live.');
  updateBarSection('admin-verticals', lastSummary.verticals, 'vertical', 'count', 'No vertical data yet', 'Vertical mix fills in after deployments.');
  updateBarSection('admin-deploy-status', lastSummary.deploymentStatus, 'status', 'count', 'No deployment status yet', 'SF2 runs will populate this chart.');

  const deployBody = document.getElementById('admin-deployments-body');
  if (deployBody) deployBody.innerHTML = renderDeploymentRows(lastSummary.recentDeployments);

  const tenantBody = document.getElementById('admin-tenants-body');
  if (tenantBody) tenantBody.innerHTML = renderTenantRows(lastSummary.recentTenants);

  const paymentBody = document.getElementById('admin-payments-body');
  if (paymentBody) paymentBody.innerHTML = renderPaymentRows(lastSummary.recentPayments);

  const health = document.getElementById('admin-health');
  if (health) {
    health.innerHTML = renderHealthCards(lastSummary.platformHealth, lastSummary.dataSources);
  }

  const deployCount = document.getElementById('admin-deploy-count');
  if (deployCount) deployCount.textContent = `Latest ${lastSummary.recentDeployments?.length || 0} records`;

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
