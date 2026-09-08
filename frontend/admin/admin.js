import { AuthService } from '../components/auth/auth-service.js';
import { getAuthState } from '../components/auth.js';
import { getHomeHref } from '../components/dashboard-paths.js';
import {
  clearAdminAuthRedirectGuard,
  ensurePlatformSession,
  fetchPlatformBiSummary,
  isAllowlistedAdminEmail,
  redirectToPlatformLogin,
  verifyPlatformAdminAccess,
} from '../components/platform-admin.js';

const root = document.getElementById('admin-root');
let pollTimer = null;
let lastSummary = null;
let activeAdmin = null;
let bootstrapped = false;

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

function renderGate({ title, message, email = '', primaryLabel, primaryHref, secondaryLabel, secondaryAction }) {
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

function renderDashboard(admin, summary) {
  activeAdmin = admin;
  const kpis = summary.kpis || {};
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
        <header class="admin-topbar">
          <div>
            <span class="live-badge" id="admin-live-badge">Live telemetry</span>
            <h1>Platform BI Dashboard</h1>
            <p>Production-grade view of tenants, deployments, plan mix, and estimated MRR.</p>
          </div>
          <div class="admin-actions">
            <button type="button" class="btn btn--ghost" id="admin-refresh">Refresh</button>
          </div>
        </header>

        <section class="kpi-grid">
          <article class="kpi-card"><span>Live tenants</span><strong>${kpis.liveTenants || 0}</strong><small>Active production tenants</small></article>
          <article class="kpi-card"><span>Total tenants</span><strong>${kpis.totalTenants || 0}</strong><small>All registered workspaces</small></article>
          <article class="kpi-card"><span>Estimated MRR</span><strong>${formatCurrency(kpis.estimatedMrrInr)}</strong><small>Based on live plan mix</small></article>
          <article class="kpi-card"><span>Deploy success rate</span><strong>${kpis.deploymentSuccessRate || 0}%</strong><small>Completed vs failed</small></article>
          <article class="kpi-card"><span>Deployments (24h)</span><strong>${kpis.deployments24h || 0}</strong><small>Rolling daily volume</small></article>
          <article class="kpi-card"><span>Deployments (7d)</span><strong>${kpis.deployments7d || 0}</strong><small>Weekly throughput</small></article>
          <article class="kpi-card"><span>Total deployments</span><strong>${kpis.deploymentsTotal || 0}</strong><small>All-time records</small></article>
          <article class="kpi-card"><span>Last updated</span><strong class="kpi-card__time">${formatDate(summary.updatedAt)}</strong><small>Auto refresh every 30s</small></article>
        </section>

        <section class="panel-grid">
          <article class="panel">
            <div class="panel__head"><h3>Plan distribution</h3><span>Live tenants</span></div>
            <div class="bar-list">${renderBarList(summary.plans || [], 'planId', 'count') || renderEmptyState('No plan data yet', 'Plans appear once tenants go live.')}</div>
          </article>
          <article class="panel">
            <div class="panel__head"><h3>Top verticals</h3><span>By tenant count</span></div>
            <div class="bar-list">${renderBarList(summary.verticals || [], 'vertical', 'count') || renderEmptyState('No vertical data yet', 'Vertical mix fills in after deployments.')}</div>
          </article>
        </section>

        <section class="panel panel--table">
          <div class="panel__head"><h3>Recent deployments</h3><span>Latest 12 records</span></div>
          <div class="table-wrap">
            <table class="table">
              <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
              <tbody>
                ${(summary.recentDeployments || []).map((row) => `
                  <tr>
                    <td>${escapeHtml(row.deploymentId || '—')}</td>
                    <td>${escapeHtml(row.tenantId || '—')}</td>
                    <td><span class="status-pill is-${escapeHtml((row.status || 'unknown').toLowerCase())}">${escapeHtml(row.status || 'unknown')}</span></td>
                    <td>${Number(row.percent || 0)}%</td>
                    <td>${formatDate(row.updatedAt)}</td>
                  </tr>`).join('') || `<tr><td colspan="5">${renderEmptyState('No deployments recorded yet', 'New SF2 runs will appear here automatically.')}</td></tr>`}
              </tbody>
            </table>
          </div>
        </section>
      </main>
    </div>`;

  document.getElementById('admin-logout').addEventListener('click', () => {
    stopPolling();
    AuthService.logout();
  });
  document.getElementById('admin-refresh').addEventListener('click', () => refreshBi(true));
}

async function refreshBi(showToast = false) {
  try {
    lastSummary = await fetchPlatformBiSummary({ retried: bootstrapped });
    renderDashboard(activeAdmin || { email: AuthService.getCurrentUser()?.email || 'Admin' }, lastSummary);
    bootstrapped = true;
    clearAdminAuthRedirectGuard();
    if (showToast) {
      const badge = document.getElementById('admin-live-badge');
      if (badge) badge.textContent = `Updated ${new Date().toLocaleTimeString('en-IN', { hour: '2-digit', minute: '2-digit' })}`;
    }
  } catch (error) {
    const message = String(error.message || '');
    const lower = message.toLowerCase();
    if (lower.includes('not authorized') || lower.includes('allowlist')) {
      renderAccessDenied(message, AuthService.getCurrentUser()?.email);
      stopPolling();
      return;
    }
    if (!bootstrapped) {
      throw error;
    }
    const badge = document.getElementById('admin-live-badge');
    if (badge) badge.textContent = 'Refresh failed — retrying on next interval';
    console.warn('[Platform Admin] refresh failed:', error);
  }
}

function startPolling() {
  stopPolling();
  pollTimer = setInterval(() => refreshBi(false), 30000);
}

function stopPolling() {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = null;
}

async function bootstrap() {
  const user = getAuthState().user || AuthService.getCurrentUser();
  const access = await verifyPlatformAdminAccess(user);
  if (!access.allowed) {
    renderAccessDenied(
      'This console is restricted to allowlisted Zappora platform operators.',
      user?.email,
    );
    return;
  }

  activeAdmin = access.admin;
  renderDashboard(access.admin, {
    kpis: {},
    plans: [],
    verticals: [],
    recentDeployments: [],
    updatedAt: new Date().toISOString(),
  });

  try {
    await refreshBi(false);
    startPolling();
    clearAdminAuthRedirectGuard();
  } catch (error) {
    if (isAllowlistedAdminEmail(user?.email)) {
      bootstrapped = true;
      const badge = document.getElementById('admin-live-badge');
      if (badge) {
        badge.textContent = 'Telemetry unavailable — retry shortly';
      }
      console.warn('[Platform Admin] initial BI load failed:', error);
      startPolling();
      return;
    }
    throw error;
  }
}

async function init(isRetry = false) {
  if (!isRetry) {
    document.body.classList.add('admin-loading');
  }

  const hasSession = await ensurePlatformSession();
  const user = getAuthState().user || AuthService.getCurrentUser();
  if (!hasSession && !isAllowlistedAdminEmail(user?.email)) {
    const redirected = redirectToPlatformLogin();
    if (!redirected) {
      renderSessionIssue('Your session could not be restored automatically. Retry or sign in again.');
    }
    return;
  }

  try {
    await bootstrap();
    document.body.classList.remove('admin-loading');
  } catch (error) {
    console.error('[Platform Admin] bootstrap failed:', error);
    document.body.classList.remove('admin-loading');
    if (isAllowlistedAdminEmail(user?.email)) {
      renderDashboard({ email: user.email, role: 'platform_admin' }, {
        kpis: {},
        plans: [],
        verticals: [],
        recentDeployments: [],
        updatedAt: new Date().toISOString(),
      });
      const badge = document.getElementById('admin-live-badge');
      if (badge) badge.textContent = 'Telemetry unavailable — use Refresh';
      return;
    }
    renderSessionIssue(error.message || 'Could not load platform admin telemetry.');
  }
}

init();
window.addEventListener('beforeunload', stopPolling);
