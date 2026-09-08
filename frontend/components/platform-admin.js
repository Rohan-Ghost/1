/**
 * Zappora platform admin — allowlist + API helpers (shared by dashboard & admin console).
 */
import { AuthService } from './auth/auth-service.js';
import { StorageService } from './auth/storage.js';
import { getLoginHref } from './dashboard-paths.js';

const AUTH_REDIRECT_GUARD = 'zappora.admin.auth_redirect_at';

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

export function clearAdminAuthRedirectGuard() {
  try {
    sessionStorage.removeItem(AUTH_REDIRECT_GUARD);
  } catch {
    /* ignore */
  }
}

export function redirectToPlatformLogin(returnPath) {
  const now = Date.now();
  try {
    const last = Number(sessionStorage.getItem(AUTH_REDIRECT_GUARD) || 0);
    if (last && now - last < 8000) {
      return false;
    }
    sessionStorage.setItem(AUTH_REDIRECT_GUARD, String(now));
  } catch {
    /* ignore */
  }

  const target = returnPath || `${window.location.pathname}${window.location.search}`;
  const url = new URL(getLoginHref(), window.location.href);
  url.searchParams.set('returnTo', target);
  window.location.replace(url.toString());
  return true;
}

export async function ensurePlatformSession() {
  try {
    const token = await AuthService.getApiToken?.();
    if (token) return true;
  } catch {
    /* try cached tokens below */
  }
  return Boolean(
    AuthService.getAccessToken?.()
    || AuthService.getIdToken?.()
    || AuthService.isAuthenticated?.(),
  );
}

function readStoredTokens() {
  try {
    return StorageService.loadTokens()?.tokens || null;
  } catch {
    return null;
  }
}

export async function getAdminAccessToken({ forceRefresh = false } = {}) {
  if (forceRefresh) {
    try {
      await AuthService.refreshSession?.();
    } catch {
      /* ignore */
    }
  }

  try {
    const apiToken = await AuthService.getApiToken?.();
    if (apiToken) return apiToken;
  } catch {
    /* fall through */
  }

  const stored = readStoredTokens();
  if (stored) {
    if (stored.expiresAt > Date.now()) {
      return stored.accessToken || stored.idToken || null;
    }
    try {
      const refreshed = await AuthService.refreshSession?.();
      if (refreshed?.accessToken || refreshed?.idToken) {
        return refreshed.accessToken || refreshed.idToken;
      }
    } catch {
      /* fall through */
    }
    return stored.accessToken || stored.idToken || null;
  }

  return AuthService.getAccessToken?.() || AuthService.getIdToken?.() || null;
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
    clearAdminAuthRedirectGuard();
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

export async function fetchPlatformBiSummary(options = {}) {
  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.getBiSummary) throw new Error('Platform admin API is unavailable.');
  let token = await getAdminAccessToken(options);
  if (!token) throw new Error('Sign in required.');
  try {
    const result = await api.getBiSummary(token);
    clearAdminAuthRedirectGuard();
    return result.summary;
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (!options.retried && (message.includes('sign in') || message.includes('401') || message.includes('403'))) {
      token = await getAdminAccessToken({ forceRefresh: true });
      if (token) {
        const result = await api.getBiSummary(token);
        clearAdminAuthRedirectGuard();
        return result.summary;
      }
    }
    throw error;
  }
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
          <a class="btn btn--primary" href="${getAdminConsoleHref()}">Open ops console</a>
        </div>
      </div>
      <div class="platform-admin-kpis">
        <article class="platform-admin-kpi"><span>Live tenants</span><strong>${kpis.liveTenants || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Total tenants</span><strong>${kpis.totalTenants || 0}</strong></article>
        <article class="platform-admin-kpi"><span>Estimated MRR</span><strong>${formatAdminCurrency(kpis.estimatedMrrInr)}</strong></article>
        <article class="platform-admin-kpi"><span>Deploy success</span><strong>${kpis.deploymentSuccessRate || 0}%</strong></article>
      </div>
    </div>`;
}
