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

function decodeJwtPart(part) {
  return JSON.parse(atob(part.replace(/-/g, '+').replace(/_/g, '/')));
}

export function inspectCognitoToken(token) {
  if (!token || typeof token !== 'string') {
    return { valid: false, reason: 'missing' };
  }
  const parts = token.split('.');
  if (parts.length !== 3) {
    return { valid: false, reason: 'malformed' };
  }
  try {
    const header = decodeJwtPart(parts[0]);
    const payload = decodeJwtPart(parts[1]);
    if (header.alg !== 'RS256') {
      return { valid: false, reason: 'unsigned_or_mock', alg: header.alg || 'unknown' };
    }
    if (!payload.exp || payload.exp * 1000 <= Date.now()) {
      return { valid: false, reason: 'expired' };
    }
    return {
      valid: true,
      email: payload.email || '',
      tokenUse: payload.token_use || '',
      sub: payload.sub || '',
    };
  } catch {
    return { valid: false, reason: 'decode_error' };
  }
}

export function isValidCognitoToken(token) {
  return inspectCognitoToken(token).valid;
}

export function clearInvalidAuthSession() {
  try {
    StorageService.clearTokens();
  } catch {
    /* ignore */
  }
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

  let stored = readStoredTokens();
  if (stored) {
    const candidate = stored.idToken || stored.accessToken || null;
    const inspection = inspectCognitoToken(candidate);
    if (!inspection.valid) {
      if (inspection.reason === 'unsigned_or_mock' || inspection.reason === 'malformed') {
        clearInvalidAuthSession();
        return null;
      }
      if (stored.expiresAt <= Date.now() || inspection.reason === 'expired') {
        try {
          const refreshed = await AuthService.refreshSession?.();
          if (refreshed?.idToken || refreshed?.accessToken) {
            stored = refreshed;
          }
        } catch {
          clearInvalidAuthSession();
          return null;
        }
      }
    }
  }

  try {
    const apiToken = await AuthService.getApiToken?.();
    const preferred = stored?.idToken || apiToken || stored?.accessToken || null;
    if (preferred && isValidCognitoToken(preferred)) {
      return stored?.idToken || preferred;
    }
  } catch {
    /* fall through */
  }

  const fallback = stored?.idToken || stored?.accessToken || null;
  if (fallback && isValidCognitoToken(fallback)) {
    return stored?.idToken || fallback;
  }

  if (fallback && !isValidCognitoToken(fallback)) {
    clearInvalidAuthSession();
  }

  const liveAccess = AuthService.getAccessToken?.();
  const liveId = AuthService.getIdToken?.();
  const live = liveId || liveAccess || null;
  return live && isValidCognitoToken(live) ? liveId || live : null;
}

export async function ensurePlatformSession() {
  const token = await getAdminAccessToken({ forceRefresh: false });
  return Boolean(token && isValidCognitoToken(token));
}

export async function verifyPlatformAdminAccess(user) {
  if (!isAllowlistedAdminEmail(user?.email)) {
    return { allowed: false, reason: 'not_allowlisted' };
  }

  const token = await getAdminAccessToken();
  if (!token) {
    return { allowed: false, reason: 'no_token' };
  }

  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.checkAccess) {
    return { allowed: true, admin: { email: user.email, role: 'platform_admin' }, mode: 'allowlist_only' };
  }

  try {
    const result = await api.checkAccess(token);
    clearAdminAuthRedirectGuard();
    return { allowed: true, admin: result.admin, mode: 'verified' };
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (message.includes('sign in') || message.includes('401') || message.includes('403')) {
      try {
        const refreshedToken = await getAdminAccessToken({ forceRefresh: true });
        if (refreshedToken) {
          const retry = await api.checkAccess(refreshedToken);
          clearAdminAuthRedirectGuard();
          return { allowed: true, admin: retry.admin, mode: 'verified_refresh' };
        }
      } catch {
        /* fall through */
      }
    }
    return { allowed: false, reason: 'api_auth_failed', error: error.message || 'Could not verify with API' };
  }
}

export async function fetchPlatformBiSummary({ forceRefresh = false } = {}) {
  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.getBiSummary) throw new Error('Platform admin API is unavailable.');

  const attempt = async (refresh) => {
    const token = await getAdminAccessToken({ forceRefresh: refresh || forceRefresh });
    if (!token) throw new Error('Sign in required.');
    const result = await api.getBiSummary(token);
    clearAdminAuthRedirectGuard();
    return result.summary;
  };

  try {
    return await attempt(false);
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (message.includes('sign in') || message.includes('401') || message.includes('403') || message.includes('unauthorized')) {
      return attempt(true);
    }
    throw error;
  }
}

export async function fetchPlatformOpsCatalog({ forceRefresh = false } = {}) {
  const api = globalThis.ZapporaPlatformAdminAPI;
  if (!api?.getOpsCatalog) {
    const summary = await fetchPlatformBiSummary({ forceRefresh });
    return {
      updatedAt: summary.updatedAt,
      summary,
      tenants: summary.recentTenants || [],
      deployments: summary.recentDeployments || [],
      payments: summary.recentPayments || [],
      onboarding: [],
    };
  }

  const attempt = async (refresh) => {
    const token = await getAdminAccessToken({ forceRefresh: refresh || forceRefresh });
    if (!token) throw new Error('Sign in required.');
    const result = await api.getOpsCatalog(token);
    clearAdminAuthRedirectGuard();
    return {
      updatedAt: result.updatedAt,
      summary: result.summary,
      tenants: result.tenants || [],
      deployments: result.deployments || [],
      payments: result.payments || [],
      onboarding: result.onboarding || [],
    };
  };

  try {
    return await attempt(false);
  } catch (error) {
    const message = String(error.message || '').toLowerCase();
    if (message.includes('sign in') || message.includes('401') || message.includes('403') || message.includes('unauthorized')) {
      return attempt(true);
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
