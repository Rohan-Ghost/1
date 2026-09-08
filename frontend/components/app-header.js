import { getAuthState, logout, startCognitoAuth } from './auth.js';
import { dashboardHref, getAccountLinks, getDeployHref, getHomeHref } from './dashboard-paths.js';
import { attachAccountMenu, buildAccountIdentity, buildMobileAccountSection } from './header-menu.js';
import { getPlatformAdminNavLink } from './platform-admin.js';

function resolveLogoutTarget() {
  const home = getHomeHref();
  return home === '/' ? '/' : home;
}

function applyHeaderPaths(host) {
  const brand = host.querySelector('.zappora-header__brand');
  if (brand) brand.setAttribute('href', getHomeHref());

  const sectionLinks = [
    { section: 'overview', href: dashboardHref() },
    { section: 'apps', href: dashboardHref('apps') },
    { section: 'deployments', href: dashboardHref('deployments') },
  ];

  host.querySelectorAll('.zappora-header__nav a, .zappora-header__drawer nav a').forEach((link, index) => {
    const mapped = sectionLinks[index];
    if (mapped) link.setAttribute('href', mapped.href);
  });

  host.querySelectorAll('a[href="/deploy/deploy.html"]').forEach((link) => {
    link.setAttribute('href', getDeployHref());
  });
  host.querySelectorAll('a[href="/"]').forEach((link) => {
    if (!link.classList.contains('zappora-header__brand')) {
      link.setAttribute('href', getHomeHref());
    }
  });
}

/** Initialise one application header instance without introducing global state. */
export function initialiseHeader(host) {
  if (host.dataset.headerInit === 'true') return;
  host.dataset.headerInit = 'true';

  applyHeaderPaths(host);

  const toggle = host.querySelector('.zappora-header__toggle');
  const drawer = host.querySelector('.zappora-header__drawer');
  const setDrawer = (open) => {
    drawer.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
  };
  toggle.addEventListener('click', () => setDrawer(drawer.hidden));
  host.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') setDrawer(false);
  });
  renderAuth(host);
}

function renderAuth(host) {
  const state = getAuthState();
  const links = getAccountLinks(state.user);
  const adminLink = getPlatformAdminNavLink(state.user);
  if (adminLink) links.unshift(adminLink);

  host.querySelectorAll('[data-auth-area]').forEach((area) => {
    area.replaceChildren();
    area.classList.remove('zappora-header__actions--account');
    if (!state.isAuthenticated) {
      area.append(action('Log in', () => startCognitoAuth()), action('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }
    area.classList.add('zappora-header__actions--account');
    area.append(notification(), account(state.user, links));
  });

  host.querySelectorAll('[data-mobile-auth]').forEach((area) => {
    area.replaceChildren();
    if (!state.isAuthenticated) {
      area.append(action('Log in', () => startCognitoAuth()), action('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }
    area.append(buildMobileAccountSection(state.user, action('Log out', () => {
      logout();
      window.location.assign(resolveLogoutTarget());
    }), links));
  });
}

function action(label, handler, primary = false) {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = `zappora-header__button${primary ? ' zappora-header__button--primary' : ''}`;
  element.textContent = label;
  element.addEventListener('click', handler);
  return element;
}

function notification() {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'zappora-header__bell';
  button.setAttribute('aria-label', 'Notifications');
  button.textContent = '🔔';
  return button;
}

function account(user, links) {
  const wrap = document.createElement('div');
  wrap.className = 'zappora-header__user';
  const trigger = document.createElement('button');
  trigger.type = 'button';
  trigger.className = 'zappora-header__avatar';
  trigger.textContent = user.initial;
  trigger.setAttribute('aria-label', `Open account menu for ${user.name}`);
  trigger.setAttribute('aria-expanded', 'false');
  const menu = document.createElement('div');
  menu.className = 'zappora-header__menu';
  menu.hidden = true;
  menu.append(buildAccountIdentity(user));
  links.forEach((item) => {
    const link = document.createElement('a');
    link.textContent = item.label;
    link.href = item.href;
    if (item.highlight) link.className = 'zappora-header__menu-link--admin';
    menu.append(link);
  });
  menu.append(action('Log out', () => {
    logout();
    window.location.assign(resolveLogoutTarget());
  }));
  attachAccountMenu(trigger, menu);
  wrap.append(trigger);
  return wrap;
}
