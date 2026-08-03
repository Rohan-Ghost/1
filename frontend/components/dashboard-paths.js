/**
 * Resolve dashboard URLs from any page in the app.
 */
export function getDashboardBase() {
  const path = window.location.pathname.replace(/\\/g, '/');

  if (path.includes('/dashboard/')) {
    return './dashboard.html';
  }
  if (path.includes('/deploy/') || path.includes('/auth/') || path.includes('/preview/')) {
    return '../dashboard/dashboard.html';
  }
  return 'dashboard/dashboard.html';
}

export function dashboardHref(hash = '') {
  const normalized = hash && !hash.startsWith('#') ? `#${hash}` : hash;
  return `${getDashboardBase()}${normalized}`;
}

/** Shared account-menu links used by headers and the dashboard sidebar. */
export function getAccountLinks() {
  return [
    { id: 'overview', label: 'Dashboard', href: dashboardHref() },
    { id: 'apps', label: 'My Apps', href: dashboardHref('apps') },
    { id: 'deployments', label: 'Deployments', href: dashboardHref('deployments') },
    { id: 'billing', label: 'Billing', href: dashboardHref('billing') },
    { id: 'settings', label: 'Settings', href: dashboardHref('settings') },
    { id: 'support', label: 'Support', href: dashboardHref('support') },
  ];
}

export const DASHBOARD_SECTIONS = ['overview', 'apps', 'deployments', 'billing', 'settings', 'support'];

export function normalizeSection(hash) {
  const value = String(hash || '').replace(/^#/, '').trim().toLowerCase();
  if (!value || value === 'dashboard') return 'overview';
  return DASHBOARD_SECTIONS.includes(value) ? value : 'overview';
}
