import { getAuthState, logout, startCognitoAuth } from './auth.js';

/** Initialise one website header instance without introducing global state. */
export function initialiseHeader(host) {
  const toggle = host.querySelector('.zappora-header__toggle');
  const drawer = host.querySelector('.zappora-header__drawer');
  const setDrawer = (open) => { drawer.hidden = !open; toggle.setAttribute('aria-expanded', String(open)); toggle.setAttribute('aria-label', open ? 'Close navigation' : 'Open navigation'); };
  toggle.addEventListener('click', () => setDrawer(drawer.hidden));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setDrawer(false); });
  setCurrentPage(host);
  renderAuth(host, 'website');
}

function setCurrentPage(host) {
  const current = `${window.location.pathname}${window.location.hash}`;
  host.querySelectorAll('a[href]').forEach((link) => {
    const target = new URL(link.href, window.location.origin);
    if (`${target.pathname}${target.hash}` === current || (target.pathname === '/' && current === '/index.html')) link.setAttribute('aria-current', 'page');
  });
}

function renderAuth(host) {
  const state = getAuthState();
  host.querySelectorAll('[data-auth-area], [data-mobile-auth]').forEach((area) => {
    area.replaceChildren();
    if (!state.isAuthenticated) {
      area.append(button('Log in', () => startCognitoAuth('login')), button('Sign up', () => startCognitoAuth('signup'), true));
      return;
    }
    area.append(userMenu(state.user));
  });
}
function button(label, onClick, primary = false) { const element = document.createElement('button'); element.type = 'button'; element.className = `zappora-header__button${primary ? ' zappora-header__button--primary' : ''}`; element.textContent = label; element.addEventListener('click', onClick); return element; }
function userMenu(user) { const wrap = document.createElement('div'); wrap.className = 'zappora-header__user'; const trigger = document.createElement('button'); trigger.className = 'zappora-header__avatar'; trigger.type = 'button'; trigger.textContent = user.initial; trigger.setAttribute('aria-label', `Open account menu for ${user.name}`); trigger.setAttribute('aria-expanded', 'false'); const menu = document.createElement('div'); menu.className = 'zappora-header__menu'; menu.hidden = true; menu.innerHTML = `<p></p><a href="/dashboard/dashboard.html">Dashboard</a><a href="/dashboard/dashboard.html#apps">My Apps</a><a href="/dashboard/dashboard.html#deployments">Deployments</a><a href="/dashboard/dashboard.html#billing">Billing</a><a href="/dashboard/dashboard.html#settings">Settings</a><a href="mailto:support@zappora.co">Support</a>`; menu.querySelector('p').textContent = user.email || user.name; menu.append(button('Log out', () => { logout(); window.location.assign('/'); })); const close = () => { menu.hidden = true; trigger.setAttribute('aria-expanded', 'false'); }; trigger.addEventListener('click', () => { menu.hidden = !menu.hidden; trigger.setAttribute('aria-expanded', String(!menu.hidden)); }); document.addEventListener('click', (event) => { if (!wrap.contains(event.target)) close(); }); document.addEventListener('keydown', (event) => { if (event.key === 'Escape') { close(); trigger.focus(); } }); wrap.append(trigger, menu); return wrap; }
