import { AuthService } from '../components/auth/auth-service.js';

const root = document.getElementById('admin-root');
let pollTimer = null;
let lastSummary = null;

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

function renderLogin(errorMessage = '') {
  root.innerHTML = `
    <div class="login-card">
      <h1>Zappora <span style="color:#a855f7">Admin</span></h1>
      <p>Platform operations console. Only allowlisted operator emails can access BI and deployment telemetry.</p>
      ${errorMessage ? `<p class="login-error">${escapeHtml(errorMessage)}</p>` : ''}
      <form id="admin-login-form">
        <label>Email<input type="email" name="email" required autocomplete="username" /></label>
        <label>Password<input type="password" name="password" required autocomplete="current-password" /></label>
        <button type="submit" class="btn btn--primary" style="width:100%;margin-top:0.5rem">Sign in to Admin</button>
      </form>
      <p style="margin-top:1rem;color:#94a3b8;font-size:0.85rem">Need access? Ask the Zappora owner to add your email to the platform admin allowlist.</p>
    </div>`;

  document.getElementById('admin-login-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    try {
      await AuthService.loginWithEmail(form.email.value.trim(), form.password.value, true);
      await bootstrap();
    } catch (error) {
      renderLogin(error.message || 'Sign in failed.');
    }
  });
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

function renderDashboard(admin, summary) {
  const kpis = summary.kpis || {};
  root.innerHTML = `
    <div class="admin-shell">
      <aside class="admin-sidebar">
        <div class="admin-brand">zappora <span>ops</span></div>
        <div class="admin-user">
          <span>Signed in</span>
          <strong>${escapeHtml(admin.email)}</strong>
          <span>Platform Admin</span>
        </div>
        <nav class="admin-nav">
          <button type="button" class="is-active">Business Intelligence</button>
        </nav>
        <button type="button" class="btn btn--ghost" id="admin-logout" style="margin-top:1rem;width:100%">Sign out</button>
      </aside>
      <main class="admin-main">
        <header class="admin-topbar">
          <div>
            <span class="live-badge">Live telemetry</span>
            <h1>Platform BI Dashboard</h1>
            <p>Real-time view of tenants, deployments, plan mix, and estimated MRR across Zappora production.</p>
          </div>
          <div class="admin-actions">
            <button type="button" class="btn btn--ghost" id="admin-refresh">Refresh now</button>
            <a href="../dashboard/dashboard.html" class="btn btn--ghost">Customer Dashboard</a>
          </div>
        </header>

        <section class="kpi-grid">
          <article class="kpi-card"><span>Live tenants</span><strong>${kpis.liveTenants || 0}</strong></article>
          <article class="kpi-card"><span>Total tenants</span><strong>${kpis.totalTenants || 0}</strong></article>
          <article class="kpi-card"><span>Estimated MRR</span><strong>${formatCurrency(kpis.estimatedMrrInr)}</strong></article>
          <article class="kpi-card"><span>Deploy success rate</span><strong>${kpis.deploymentSuccessRate || 0}%</strong></article>
          <article class="kpi-card"><span>Deployments (24h)</span><strong>${kpis.deployments24h || 0}</strong></article>
          <article class="kpi-card"><span>Deployments (7d)</span><strong>${kpis.deployments7d || 0}</strong></article>
          <article class="kpi-card"><span>Total deployments</span><strong>${kpis.deploymentsTotal || 0}</strong></article>
          <article class="kpi-card"><span>Last updated</span><strong style="font-size:1rem">${formatDate(summary.updatedAt)}</strong></article>
        </section>

        <section class="panel-grid">
          <article class="panel">
            <h3>Plan distribution</h3>
            <div class="bar-list">${renderBarList(summary.plans || [], 'planId', 'count') || '<p>No plan data yet.</p>'}</div>
          </article>
          <article class="panel">
            <h3>Top verticals</h3>
            <div class="bar-list">${renderBarList(summary.verticals || [], 'vertical', 'count') || '<p>No vertical data yet.</p>'}</div>
          </article>
        </section>

        <section class="panel" style="margin-top:1rem">
          <h3>Recent deployments</h3>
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
                </tr>`).join('') || '<tr><td colspan="5">No deployments recorded yet.</td></tr>'}
            </tbody>
          </table>
        </section>
      </main>
    </div>`;

  document.getElementById('admin-logout').addEventListener('click', () => {
    stopPolling();
    AuthService.logout();
    renderLogin();
  });
  document.getElementById('admin-refresh').addEventListener('click', () => refreshBi(true));
}

async function getAdminToken() {
  return AuthService.getAccessToken?.() || AuthService.getApiToken?.() || null;
}

async function refreshBi(showToast = false) {
  const token = await getAdminToken();
  if (!token) {
    renderLogin('Session expired. Sign in again.');
    return;
  }
  try {
    const result = await window.ZapporaPlatformAdminAPI.getBiSummary(token);
    lastSummary = result.summary;
    renderDashboard(result.admin, lastSummary);
    if (showToast) {
      const badge = document.querySelector('.live-badge');
      if (badge) badge.textContent = `Updated ${new Date().toLocaleTimeString()}`;
    }
  } catch (error) {
    if (String(error.message || '').toLowerCase().includes('authorized')) {
      renderLogin(error.message);
      return;
    }
    throw error;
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
  const token = await getAdminToken();
  if (!token) {
    renderLogin();
    return;
  }
  try {
    const access = await window.ZapporaPlatformAdminAPI.checkAccess(token);
    renderDashboard(access.admin, { kpis: {}, plans: [], verticals: [], recentDeployments: [] });
    await refreshBi(false);
    startPolling();
  } catch (error) {
    renderLogin(error.message || 'You are not authorized for platform admin.');
  }
}

if (AuthService.isAuthenticated()) {
  bootstrap();
} else {
  renderLogin();
}

window.addEventListener('beforeunload', stopPolling);
