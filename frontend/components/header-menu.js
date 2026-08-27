const MENU_OFFSET = 10;
const VIEWPORT_PADDING = maxSafeInset();

function maxSafeInset() {
  return Math.max(8, Number.parseFloat(getComputedStyle(document.documentElement).getPropertyValue('env(safe-area-inset-right)')) || 8);
}

/** Portal an account dropdown so it is never clipped by overflow ancestors. */
export function attachAccountMenu(trigger, menu, { onClose } = {}) {
  trigger.setAttribute('aria-haspopup', 'menu');
  menu.setAttribute('role', 'menu');
  menu.querySelectorAll('a, button').forEach((item) => item.setAttribute('role', 'menuitem'));

  let repositionFrame = 0;
  let layoutListenersBound = false;

  const onLayoutChange = () => schedulePosition();

  const bindLayoutListeners = () => {
    if (layoutListenersBound) return;
    layoutListenersBound = true;
    window.addEventListener('resize', onLayoutChange, { passive: true });
    window.addEventListener('scroll', onLayoutChange, { passive: true, capture: true });
  };

  const unbindLayoutListeners = () => {
    if (!layoutListenersBound) return;
    layoutListenersBound = false;
    window.removeEventListener('resize', onLayoutChange);
    window.removeEventListener('scroll', onLayoutChange, true);
  };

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
    bindLayoutListeners();
    schedulePosition();
    const firstItem = menu.querySelector('[role="menuitem"]');
    firstItem?.focus({ preventScroll: true });
  };

  const close = () => {
    menu.hidden = true;
    menu.classList.remove('is-open');
    trigger.setAttribute('aria-expanded', 'false');
    unbindLayoutListeners();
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

  menu.addEventListener('click', (event) => {
    event.stopPropagation();
    if (event.target.closest('a[href]')) close();
  });

  document.addEventListener('click', (event) => {
    if (!menu.hidden && !trigger.contains(event.target) && !menu.contains(event.target)) close();
  });

  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !menu.hidden) {
      close();
      trigger.focus();
    }
  });

  return { open, close, toggle, position: schedulePosition };
}

/** Name and email block for account menus. */
export function buildAccountIdentity(user) {
  const fragment = document.createDocumentFragment();
  const name = document.createElement('p');
  name.className = 'zappora-header__menu-name';
  name.textContent = user.name;
  fragment.append(name);
  if (user.email) {
    const email = document.createElement('p');
    email.className = 'zappora-header__menu-email';
    email.textContent = user.email;
    fragment.append(email);
  }
  return fragment;
}

/** Inline account links for the mobile drawer (no nested dropdown). */
export function buildMobileAccountSection(user, logoutButton, links) {
  const section = document.createElement('div');
  section.className = 'zappora-header__mobile-account';
  section.append(buildAccountIdentity(user));

  const nav = document.createElement('nav');
  nav.setAttribute('aria-label', 'Account navigation');
  links.forEach((item) => {
    const link = document.createElement('a');
    link.textContent = item.label;
    link.href = item.href;
    nav.append(link);
  });
  section.append(nav, logoutButton);
  return section;
}
