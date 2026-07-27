const MENU_OFFSET = 10;
const VIEWPORT_PADDING = maxSafeInset();

/** Shared account-menu links used by desktop dropdown and mobile drawer. */
export const ACCOUNT_LINKS = [
  ['Dashboard', '/dashboard/dashboard.html'],
  ['My Apps', '/dashboard/dashboard.html#apps'],
  ['Deployments', '/dashboard/dashboard.html#deployments'],
  ['Billing', '/dashboard/dashboard.html#billing'],
  ['Settings', '/dashboard/dashboard.html#settings'],
  ['Support', 'mailto:support@zappora.co'],
];

function maxSafeInset() {
  return Math.max(8, Number.parseFloat(getComputedStyle(document.documentElement).getPropertyValue('env(safe-area-inset-right)')) || 8);
}

/** Portal an account dropdown so it is never clipped by overflow ancestors. */
export function attachAccountMenu(trigger, menu, { onClose } = {}) {
  trigger.setAttribute('aria-haspopup', 'menu');
  menu.setAttribute('role', 'menu');
  menu.querySelectorAll('a, button').forEach((item) => item.setAttribute('role', 'menuitem'));

  let repositionFrame = 0;

  const position = () => {
    const triggerRect = trigger.getBoundingClientRect();
    const menuWidth = menu.offsetWidth || 230;
    const menuHeight = menu.offsetHeight || 320;
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    const pad = VIEWPORT_PADDING;

    let top = triggerRect.bottom + MENU_OFFSET;
    let left = triggerRect.right - menuWidth;

    if (left + menuWidth > viewportWidth - pad) left = viewportWidth - menuWidth - pad;
    if (left < pad) left = pad;

    if (top + menuHeight > viewportHeight - pad) {
      const above = triggerRect.top - menuHeight - MENU_OFFSET;
      top = above >= pad ? above : viewportHeight - menuHeight - pad;
    }

    menu.style.top = `${Math.round(top)}px`;
    menu.style.left = `${Math.round(left)}px`;
    menu.style.width = `${Math.min(menuWidth, viewportWidth - pad * 2)}px`;
  };

  const schedulePosition = () => {
    cancelAnimationFrame(repositionFrame);
    repositionFrame = requestAnimationFrame(position);
  };

  const open = () => {
    document.body.append(menu);
    menu.hidden = false;
    menu.classList.add('is-open');
    trigger.setAttribute('aria-expanded', 'true');
    schedulePosition();
    const firstItem = menu.querySelector('[role="menuitem"]');
    firstItem?.focus({ preventScroll: true });
  };

  const close = () => {
    menu.hidden = true;
    menu.classList.remove('is-open');
    trigger.setAttribute('aria-expanded', 'false');
    onClose?.();
  };

  const toggle = () => {
    if (menu.hidden) open();
    else close();
  };

  trigger.addEventListener('click', (event) => {
    event.stopPropagation();
    toggle();
  });

  menu.addEventListener('click', (event) => event.stopPropagation());

  document.addEventListener('click', (event) => {
    if (!menu.hidden && !trigger.contains(event.target) && !menu.contains(event.target)) close();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !menu.hidden) {
      close();
      trigger.focus();
    }
  });

  window.addEventListener('resize', schedulePosition, { passive: true });
  window.addEventListener('scroll', schedulePosition, { passive: true, capture: true });

  return { open, close, toggle, position: schedulePosition };
}

/** Inline account links for the mobile drawer (no nested dropdown). */
export function buildMobileAccountSection(user, logoutButton) {
  const section = document.createElement('div');
  section.className = 'zappora-header__mobile-account';

  const identity = document.createElement('p');
  identity.className = 'zappora-header__mobile-account-email';
  identity.textContent = user.email || user.name;
  section.append(identity);

  const nav = document.createElement('nav');
  nav.setAttribute('aria-label', 'Account navigation');
  ACCOUNT_LINKS.forEach(([label, href]) => {
    const link = document.createElement('a');
    link.textContent = label;
    link.href = href;
    nav.append(link);
  });
  section.append(nav, logoutButton);
  return section;
}
