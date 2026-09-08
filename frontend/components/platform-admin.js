/**
 * Zappora platform admin — allowlist + API helpers (shared by dashboard & admin console).
 */
import { AuthService } from './auth/auth-service.js';
import { dashboardHref, getLoginHref } from './dashboard-paths.js';

export const PLATFORM_ADMIN_EMAILS = [
  'payghanrohan@gmail.com',
  'rohanpayghan@gmail.com',
  'zappora.dev@gmail.com',
];

export function isAllowlistedAdminEmail(email) {
  return PLATFORM_ADMIN_EMAILS.includes(String(email || '').trim().toLowerCase());
}

export function getAdminConsoleHref() {
  const path = window.location.pathname.replace(/\\/g, '/');
  if (path.includes('/dashboard/')) return '../admin/admin.html';
  if (path.includes('/admin/')) return './admin.html';
  if (path.includes('/deploy/') || path.includes('/auth/')) return '../admin/admin.html';
  return 'admin/admin.html';
}

export function getPlatformAdminNavLink(user) {
  if (!isAllowlistedAdminEmail(user?.email)) return null;
  return {
    id: 'platform-admin',
    label: 'Platform Admin',
    href: getAdminConsoleHref(),
    highlight: true,
    external: true,
  };
}

export async function ensurePlatformSession() {
  if (AuthService.isAuthenticated?.()) return true;
  try {
    const token = await AuthService.getApiToken?.();
    return Boolean(token);
  } catch {
    return false;
  }
}

export function redirectToPlatformLogin(returnPath) {
  const target = returnPath || `${window.location.pathname}${window.location.search}${window.location.hash}`;
  const url = new URL(getLoginHref(), window.location.href);
  url.searchParams.set('returnTo', target);
  window.location.replace(url.toString());
}

export async function getAdminAccessToken() {
  try {
    const refreshed = await AuthService.getApiToken?.();
    if (refreshed) return refreshed;
  } catch {
    /* fall through to cached access token */
  }
  return AuthService.getAccessToken?.() || null;
}

export async function verifyPlatformAdminAccess(user) {
  if (!isAllowlistedAdminEmail(user?.email)) {
    return { allowed: false, reason: 'not_allowlisted' };
  }
  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.checkAccess) {
    return { allowed: true, admin: { email: user.email, role: 'platform_admin' }, mode: 'allowlist_only' };
  }
  try {
    const token = await getAdminAccessToken();
    if (!token) return { allowed: false, reason: 'no_token' };
    const result = await api.checkAccess(token);
    return { allowed: true, admin: result.admin, mode: 'verified' };
  } catch (error) {
    return {
      allowed: true,
      admin: { email: user.email, role: 'platform_admin' },
      mode: 'allowlist_fallback',
      warning: error.message || 'Could not verify with API',
    };
  }
}

export async function fetchPlatformBiSummary() {
  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.getBiSummary) throw new Error('Platform admin API is unavailable.');
  const token = await getAdminAccessToken();
  if (!token) throw new Error('Sign in required.');
  const result = await api.getBiSummary(token);
  return result.summary;
}

export function formatAdminCurrency(amount) {
  try {
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(amount || 0);
  } catch {
    return `₹${amount || 0}`;
  }
}

export function formatAdminDate(value) {
  if (!value) return '—';
  try {
    return new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
  } catch {
    return value;
  }
}

export function renderAdminBarList(items, labelKey, valueKey) {
  const max = Math.max(...items.map((item) => Number(item[valueKey] || 0)), 1);
  return items.map((item) => {
    const value = Number(item[valueKey] || 0);
    const width = Math.round((value / max) * 100);
    return `
      <div class="admin-bar-row">
        <span>${escapeHtml(String(item[labelKey] || ''))}</span>
        <div class="admin-bar-track"><div class="admin-bar-fill" style="width:${width}%"></div></div>
        <strong>${value}</strong>
      </div>`;
  }).join('');
}

function escapeHtml(value) {
  return String(value ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

export function renderPlatformBiDashboard(summary, { updatedLabel = '' } = {}) {
  const kpis = summary?.kpis || {};
  return `
    <div class="platform-admin-shell">
      <div class="platform-admin-head">
        <div>
          <span class="platform-admin-live">${updatedLabel || 'Live platform telemetry'}</span>
          <h2>Platform Business Intelligence</h2>
          <p>Real-time tenants, deployments, plan mix, and estimated MRR across Zappora production.</p>
        </div>
        <div class="platform-admin-head__actions">
          <button type="button" class="btn btn--secondary" data-action="refresh-platform-bi">Refresh</button>
          <a class="btn btn--ghost" href="${getAdminConsoleHref()}">Open full-screen console</a>
        </div>
      </div>
      <div class="platform-admin-kpis">
        <article class="platform-admin-kpi"><span>Live tenants</span><strong>${kpis.liveTenants || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Total tenants</span><strong>${kpis.totalTenants || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Estimated MRR</span><strong>${formatAdminCurrency(kpis.estimatedMrrInr)}</strong></article>
        <article class="platform-admin-kpi"><span>Deploy success</span><strong>${kpis.deploymentSuccessRate || 0}%</strong></article>
        <article class="platform-admin-kpi"><span>Deployments (24h)</span><strong>${kpis.deployments24h || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Deployments (7d)</span><strong>${kpis.deployments7d || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Total deployments</span><strong>${kpis.deploymentsTotal || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Last updated</span><strong class="platform-admin-kpi__small">${formatAdminDate(summary?.updatedAt)}</strong></article>
      </div>
      <div class="platform-admin-grid">
        <article class="dashboard-card">
          <p class="dashboard-card__eyebrow">Plan distribution</p>
          <div class="admin-bar-list">${renderAdminBarList(summary?.plans || [], 'planId', 'count') || '<p class="card-copy">No plan data yet.</p>'}</div>
        </article>
        <article class="dashboard-card">
          <p class="dashboard-card__eyebrow">Top verticals</p>
          <div class="admin-bar-list">${renderAdminBarList(summary?.verticals || [], 'vertical', 'count') || '<p class="card-copy">No vertical data yet.</p>'}</div>
        </article>
      </div>
      <article class="dashboard-card">
        <p class="dashboard-card__eyebrow">Recent deployments</p>
        <div class="platform-admin-table-wrap">
          <table class="platform-admin-table">
            <thead><tr><th>Deployment</th><th>Tenant</th><th>Status</th><th>Progress</th><th>Updated</th></tr></thead>
            <tbody>
              ${(summary?.recentDeployments || []).map((row) => `
                <tr>
                  <td>${escapeHtml(row.deploymentId || '—')}</td>
                  <td>${escapeHtml(row.tenantId || '—')}</td>
                  <td><span class="status-badge status-badge--${['ready', 'live', 'completed'].includes(String(row.status || '').toLowerCase()) ? 'success' : 'idle'}">${escapeHtml(row.status || 'unknown')}</span></td>
                  <td>${Number(row.percent || 0)}%</td>
                  <td>${formatAdminDate(row.updatedAt)}</td>
                </tr>`).join('') || '<tr><td colspan="5">No deployments recorded yet.</td></tr>'}
            </tbody>
          </table>
        </div>
      </article>
    </div>`;
}
