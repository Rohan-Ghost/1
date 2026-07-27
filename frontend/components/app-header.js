import { getAuthState, logout, startCognitoAuth } from './auth.js';
import { ACCOUNT_LINKS, attachAccountMenu, buildMobileAccountSection } from './header-menu.js';

/** Initialise one application header instance without introducing global state. */
export function initialiseHeader(host) {
  const toggle = host.querySelector('.zappora-header__toggle');
  const drawer = host.querySelector('.zappora-header__drawer');
  const setDrawer = (open) => {
    drawer.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation');
  };
  toggle.addEventListener('click', () => setDrawer(drawer.hidden));
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') setDrawer(false);
  });
  host.querySelectorAll('a[href]').forEach((link) => {
    if (new URL(link.href, window.location.origin).pathname === window.location.pathname) {
      link.setAttribute('aria-current', 'page');
    }
  });
  renderAuth(host);
}

function renderAuth(host) {
  const state = getAuthState();
  host.querySelectorAll('[data-auth-area]').forEach((area) => {
    area.replaceChildren();
    area.classList.remove('zappora-header__actions--account');
    if (!state.isAuthenticated) {
      area.append(action('Log in', () => startCognitoAuth()), action('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }
    area.classList.add('zappora-header__actions--account');
    area.append(notification(), account(state.user));
  });
  host.querySelectorAll('[data-mobile-auth]').forEach((area) => {
    area.replaceChildren();
    if (!state.isAuthenticated) {
      area.append(action('Log in', () => startCognitoAuth()), action('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }
    area.append(buildMobileAccountSection(state.user, action('Log out', () => {
      logout();
      window.location.assign('/');
    })));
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

function account(user) {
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
  const identity = document.createElement('p');
  identity.textContent = user.email || user.name;
  menu.append(identity);
  ACCOUNT_LINKS.forEach(([label, href]) => {
    const link = document.createElement('a');
    link.textContent = label;
    link.href = href;
    menu.append(link);
  });
  menu.append(action('Log out', () => {
    logout();
    window.location.assign('/');
  }));
  attachAccountMenu(trigger, menu);
  wrap.append(trigger);
  return wrap;
}
