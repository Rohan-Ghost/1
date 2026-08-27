import { getAuthState, logout, startCognitoAuth } from './auth.js';
import { getAccountLinks } from './dashboard-paths.js';
import { attachAccountMenu, buildAccountIdentity, buildMobileAccountSection } from './header-menu.js';

/** Initialise one website header instance without introducing global state. */
export function initialiseHeader(host) {
  if (host.dataset.headerInit === 'true') return;
  host.dataset.headerInit = 'true';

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
    if (`${target.pathname}${target.hash}` === current || (target.pathname === '/' && current === '/index.html')) {
      link.setAttribute('aria-current', 'page');
    }
  });
}

function renderAuth(host) {
  const state = getAuthState();
  const links = getAccountLinks();

  host.querySelectorAll('[data-auth-area], [data-mobile-auth]').forEach((area) => {
    area.replaceChildren();
    if (!state.isAuthenticated) {
      area.append(button('Log in', () => startCognitoAuth('login')), button('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }

    if (area.matches('[data-mobile-auth]')) {
      area.append(buildMobileAccountSection(state.user, button('Log out', () => {
        logout();
        window.location.assign('/');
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
    menu.append(link);
  });
  menu.append(button('Log out', () => {
    logout();
    window.location.assign('/');
  }));
  attachAccountMenu(trigger, menu);
  wrap.append(trigger);
  return wrap;
}
