/**
 * Resolve dashboard URLs from any page in the app.
 */
/** Public URL segment for the homepage (physical file remains index.html). */
export const HOME_PATH = 'home';

function normalizePath(path = window.location.pathname) {
  return String(path).replace(/\\/g, '/');
}

function isPreviewPage(path) {
  const normalized = normalizePath(path);
  return normalized.includes('/preview/') || normalized.endsWith('/preview.html') || normalized.endsWith('preview.html');
}

/** App root relative prefix for the current page. */
export function getAppRoot() {
  const path = normalizePath();

  if (path.includes('/dashboard/')) return '../';
  if (path.includes('/deploy/') || path.includes('/auth/')) return '../';
  if (isPreviewPage(path)) return './';
  return '';
}

export function getHomeHref() {
  const root = getAppRoot();
  const href = root ? `${root}${HOME_PATH}` : '/home';
  return href.replace(/\/+$/, '') || '/home';
}

/** Dedicated auth page (iOS-safe fallback; also used by route guards). */
export function getLoginHref() {
  const root = getAppRoot();
  return root ? `${root}auth/login.html` : '/login';
}

export function getSignupHref() {
  const login = getLoginHref();
  if (login.startsWith('/')) {
    return '/signup';
  }
  return `${login}?mode=signup`;
}

/** True when the current path is the marketing homepage. */
export function isHomePage(path = window.location.pathname) {
  const normalized = normalizePath(path).toLowerCase().replace(/\/+$/, '') || '/';
  if (normalized === '/' || normalized === '') return true;
  const segment = normalized.split('/').pop() || '';
  return segment === HOME_PATH || segment === 'index.html';
}

/** Normalize homepage URLs to /home without a trailing slash. */
export function canonicalizeHomeUrl(pathname = window.location.pathname, search = window.location.search, hash = window.location.hash) {
  const normalized = normalizePath(pathname);
  if (normalized === '/home/' || /^\/home\/+$/i.test(normalized)) {
    return `/home${search || ''}${hash || ''}`;
  }
  return null;
}

export function getPreviewHref() {
  const root = getAppRoot();
  return `${root || ''}preview.html`;
}

export function getDeployHref() {
  const root = getAppRoot();
  return `${root}deploy/deploy.html`;
}

export function getPricingHref() {
  return `${getDeployHref()}?from=dashboard`;
}

export function getDashboardBase() {
  const path = normalizePath();

  if (path.includes('/dashboard/')) {
    return './dashboard.html';
  }
  if (path.includes('/deploy/') || path.includes('/auth/') || isPreviewPage(path)) {
    return '../dashboard/dashboard.html';
  }
  return 'dashboard/dashboard.html';
}

export function dashboardHref(hash = '') {
  const normalized = hash && !hash.startsWith('#') ? `#${hash}` : hash;
  return `${getDashboardBase()}${normalized}`;
}

/** Shared account-menu links used by headers and the dashboard sidebar. */
export function getAccountLinks(user = null) {
  const links = [
    { id: 'overview', label: 'Dashboard', href: dashboardHref() },
    { id: 'apps', label: 'My Apps', href: dashboardHref('apps') },
    { id: 'deployments', label: 'Deployments', href: dashboardHref('deployments') },
    { id: 'billing', label: 'Billing', href: dashboardHref('billing') },
    { id: 'settings', label: 'Settings', href: dashboardHref('settings') },
    { id: 'support', label: 'Support', href: dashboardHref('support') },
  ];
  return links;
}

export const DASHBOARD_SECTIONS = ['overview', 'platform-admin', 'apps', 'deployments', 'billing', 'settings', 'support'];

export function normalizeSection(hash) {
  const value = String(hash || '').replace(/^#/, '').trim().toLowerCase();
  if (!value || value === 'dashboard') return 'overview';
  return DASHBOARD_SECTIONS.includes(value) ? value : 'overview';
}
