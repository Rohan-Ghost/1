import { getAuthState, logout, startCognitoAuth } from './auth.js';
import { getAccountLinks, getDeployHref, getHomeHref, isHomePage } from './dashboard-paths.js';
import { attachAccountMenu, buildAccountIdentity, buildMobileAccountSection } from './header-menu.js';
import { getPlatformAdminNavLink } from './platform-admin.js';

function resolveLogoutTarget() {
  const home = getHomeHref();
  return home === '/' ? '/' : home;
}

function applyHeaderPaths(host) {
  const brand = host.querySelector('.zappora-header__brand');
  if (brand) brand.setAttribute('href', getHomeHref());

  host.querySelectorAll('a[href="/deploy/deploy.html"]').forEach((link) => {
    link.setAttribute('href', getDeployHref());
  });
  host.querySelectorAll('a[href="/#why"]').forEach((link) => {
    link.setAttribute('href', `${getHomeHref()}#why`);
  });
  host.querySelectorAll('a[href="/#how"]').forEach((link) => {
    link.setAttribute('href', `${getHomeHref()}#how`);
  });
}

/** Initialise one website header instance without introducing global state. */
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
  setCurrentPage(host);
  renderAuth(host);
}

function setCurrentPage(host) {
  const current = `${window.location.pathname}${window.location.hash}`;
  host.querySelectorAll('a[href]').forEach((link) => {
    const target = new URL(link.href, window.location.origin);
    if (`${target.pathname}${target.hash}` === current || isHomePage(target.pathname)) {
      link.setAttribute('aria-current', 'page');
    }
  });
}

function renderAuth(host) {
  const state = getAuthState();
  const links = getAccountLinks(state.user);
  const adminLink = getPlatformAdminNavLink(state.user);
  if (adminLink) links.unshift(adminLink);

  host.querySelectorAll('[data-auth-area], [data-mobile-auth]').forEach((area) => {
    area.replaceChildren();
    if (!state.isAuthenticated) {
      area.append(button('Log in', () => startCognitoAuth('login')), button('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }

    if (area.matches('[data-mobile-auth]')) {
      area.append(buildMobileAccountSection(state.user, button('Log out', () => {
        logout();
        window.location.assign(resolveLogoutTarget());
      }), links));
      return;
    }

    area.append(userMenu(state.user, links));
  });
}

function button(label, onClick, primary = false) {
  const element = document.createElement('button');
  element.type = 'button';
  element.className = `zappora-header__button${primary ? ' zappora-header__button--primary' : ''}`;
  element.textContent = label;
  element.addEventListener('click', onClick);
  return element;
}

function userMenu(user, links) {
  const wrap = document.createElement('div');
  wrap.className = 'zappora-header__user';
  const trigger = document.createElement('button');
  trigger.className = 'zappora-header__avatar';
  trigger.type = 'button';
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
  menu.append(button('Log out', () => {
    logout();
    window.location.assign(resolveLogoutTarget());
  }));
  attachAccountMenu(trigger, menu);
  wrap.append(trigger);
  return wrap;
}
