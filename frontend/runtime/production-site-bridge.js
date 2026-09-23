/**
 * Zappora Production Site Bridge — wires AI HTML to live tenant API + app shell.
 */
(function (global) {
  'use strict';

  const BRIDGE_VERSION = '2.3.0';
  const THEME_TOGGLE_ID = 'zp-theme-toggle';
  const AUTH_BADGE_ID = 'zp-auth-user-badge';

  let pendingShellView = '';

  function RT() { return global.ZapporaProductionRuntime; }
  function Shell() { return global.ZapporaProductionAppShell; }

  function getConfig() {
    return RT()?.getConfig() || {};
  }

  function escapeHtml(v) {
    return String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function isAuthenticated() {
    return Boolean(RT()?.getSession()?.authenticated);
  }

  function setPendingView(view) {
    pendingShellView = view || '';
  }

  function consumePendingView() {
    const view = pendingShellView;
    pendingShellView = '';
    return view;
  }

  function openShell(view) {
    const runtime = RT();
    const session = runtime?.getSession();
    const needsAuth = view === 'dashboard' || view === 'booking-wizard';
    if (needsAuth && !session?.authenticated) {
      setPendingView(view);
      Shell()?.open({ initialView: 'login' });
      return;
    }
    Shell()?.open({ initialView: view });
  }

  function portalLabel(role) {
    if (RT().isAdminRole(role)) return 'Dashboard';
    if (RT().isTrainerRole(role)) return 'Staff portal';
    return 'My portal';
  }

  function portalMenuLabel(role) {
    if (RT().isAdminRole(role)) return 'Open dashboard';
    if (RT().isTrainerRole(role)) return 'Open staff portal';
    return 'Open my portal';
  }

  function userDisplayName(session) {
    const user = session?.user || {};
    return user.name || user.email || 'Account';
  }

  function handleAction(action, el) {
    const runtime = RT();
    if (!runtime) return;
    switch (action) {
      case 'login':
        if (isAuthenticated()) {
          openShell('dashboard');
          return;
        }
        openShell('login');
        break;
      case 'signup':
        if (isAuthenticated()) {
          openShell('dashboard');
          return;
        }
        openShell('signup');
        break;
      case 'dashboard':
        openShell('dashboard');
        break;
      case 'book':
      case 'book-now':
        if (!isAuthenticated()) {
          setPendingView('booking-wizard');
          openShell('login');
          return;
        }
        openShell('booking-wizard');
        break;
      case 'logout':
        runtime.logout();
        setPendingView('');
        Shell()?.close?.();
        resetMarketingAuthUi();
        updateAuthUi();
        break;
      case 'plan-select':
      case 'checkout': {
        if (!isAuthenticated()) {
          setPendingView('dashboard');
          openShell('login');
          return;
        }
        const planId = el?.dataset?.zpPlanId || el?.closest('[data-zp-plan-id]')?.dataset?.zpPlanId || inferPlanFromElement(el);
        const plan = runtime.listPlans().find((p) => p.id === planId) || runtime.listPlans()[0];
        runtime.checkoutPlan(planId || plan?.id, plan).then(() => {
          runtime.refreshCache();
        }).catch((err) => console.warn('[ZapporaProduction]', err.message));
        break;
      }
      case 'toggle-theme':
        runtime.toggleTheme();
        break;
      default:
        break;
    }
  }

  function inferPlanFromElement(el) {
    const text = (el.textContent || '').toLowerCase();
    if (/enterprise|chain|franchise/.test(text)) return 'enterprise';
    if (/pro|popular|growing/.test(text)) return 'pro';
    if (/starter|basic|new gym/.test(text)) return 'starter';
    return 'pro';
  }

  function scrollToSection(slug) {
    const id = slug.toLowerCase().replace(/[^a-z0-9-]/g, '');
    const aliases = { services: ['services', 'offerings', 'features', 'what-we-offer'], pricing: ['pricing', 'plans'], about: ['about'], faq: ['faq', 'faqs'], contact: ['contact'], reviews: ['reviews', 'community', 'testimonials'] };
    const candidates = aliases[id] || [id];
    for (const c of candidates) {
      const target = document.getElementById(c) || document.querySelector(`[id*="${c}" i]`);
      if (target) { target.scrollIntoView({ behavior: 'smooth' }); return true; }
    }
    for (const h of document.querySelectorAll('h1,h2,h3')) {
      const t = (h.textContent || '').toLowerCase();
      if (candidates.some((c) => t.includes(c.replace(/-/g, ' ')))) {
        (h.closest('section') || h).scrollIntoView({ behavior: 'smooth' });
        return true;
      }
    }
    return false;
  }

  function bindAction(el) {
    if (el.dataset.zpBound === '1') return;
    const action = el.getAttribute('data-zp-action');
    if (!action) return;
    el.dataset.zpBound = '1';
    el.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); handleAction(action, el); }, true);
  }

  function wireDataZpActions() {
    document.querySelectorAll('[data-zp-action]').forEach(bindAction);
  }

  function wireHashNav() {
    document.querySelectorAll('a[href*="#"]').forEach((el) => {
      if (el.dataset.zpBound === '1') return;
      const hash = (el.getAttribute('href') || '').split('#')[1];
      if (!hash) return;
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => { e.preventDefault(); scrollToSection(hash); }, true);
    });
  }

  function formatInr(amount) {
    return `₹${Number(amount || 0).toLocaleString('en-IN')}`;
  }

  /** Sync public marketing #services / #pricing from tenant API (single source of truth). */
  function hydrateMarketingCatalog() {
    const runtime = RT();
    if (!runtime) return;
    const services = runtime.listServices().filter((s) => s.active !== false);
    const plans = runtime.listPlans();
    const servicesSection = document.getElementById('services');
    if (servicesSection && services.length) {
      const articles = [...servicesSection.querySelectorAll('article')];
      const container = articles[0]?.parentElement || servicesSection.querySelector('[class*="grid"]') || servicesSection;
      const sample = articles[0];
      const articleClass = sample?.className || 'rounded-2xl border p-6';
      const buildCard = (s) => {
        const mins = s.durationMin ? `${s.durationMin} min` : '';
        return `<article class="${articleClass}" data-zp-service-card data-service-id="${escapeHtml(s.id)}">
          <div class="flex justify-between items-start gap-4">
            <h3 class="font-semibold text-lg">${escapeHtml(s.name)}</h3>
            <span class="text-sm font-bold shrink-0" data-zp-market-price>${formatInr(s.price)}</span>
          </div>
          ${mins ? `<p class="text-sm mt-2 zp-muted">${escapeHtml(mins)}</p>` : ''}
          <button type="button" data-zp-action="book" data-service-id="${escapeHtml(s.id)}" class="mt-4 text-sm font-semibold">Book →</button>
        </article>`;
      };
      if (articles.length && services.length <= articles.length + 2) {
        services.slice(0, articles.length).forEach((s, i) => {
          const art = articles[i];
          if (!art) return;
          const h3 = art.querySelector('h3');
          if (h3) h3.textContent = s.name;
          const priceNode = art.querySelector('[data-zp-market-price]')
            || [...art.querySelectorAll('span, p')].find((el) => /₹/.test(el.textContent) || el.className.includes('font-bold'));
          if (priceNode) priceNode.textContent = formatInr(s.price);
          const meta = art.querySelector('p');
          if (meta && s.durationMin) meta.textContent = `${s.durationMin} min`;
          art.dataset.serviceId = s.id;
        });
      } else if (container) {
        container.innerHTML = services.slice(0, 12).map(buildCard).join('');
        wireDataZpActions();
      }
    }
    const pricingSection = document.getElementById('pricing');
    if (pricingSection && plans.length) {
      const articles = [...pricingSection.querySelectorAll('article')];
      plans.slice(0, articles.length || plans.length).forEach((plan, i) => {
        const art = articles[i];
        if (!art) return;
        const h3 = art.querySelector('h3');
        if (h3) h3.textContent = plan.name;
        const priceWrap = art.querySelector('[class*="text-4xl"], .text-4xl') || art.querySelector('p');
        if (priceWrap) {
          const period = plan.periodLabel || '/month';
          priceWrap.innerHTML = `${formatInr(plan.price)}<span class="text-base font-normal opacity-70">${escapeHtml(period)}</span>`;
        }
        const btn = art.querySelector('[data-zp-plan-id], [data-zp-action="plan-select"], button');
        if (btn) {
          btn.dataset.zpPlanId = plan.id;
          btn.setAttribute('data-zp-plan-id', plan.id);
          if (!btn.getAttribute('data-zp-action')) btn.setAttribute('data-zp-action', 'plan-select');
        }
        art.classList.toggle('is-popular', Boolean(plan.popular));
      });
      wirePricingButtons();
    }
    document.body.dataset.zpCatalogHydrated = '1';
  }

  function wireMarketingNav() {
    const map = [
      { re: /\babout\b/i, section: 'about' },
      { re: /\bservices|offerings|features\b/i, section: 'services' },
      { re: /\bpricing|plans|membership\b/i, section: 'pricing' },
      { re: /\breviews|testimonials\b/i, section: 'reviews' },
      { re: /\bfaq\b/i, section: 'faq' },
      { re: /\bcontact\b/i, section: 'contact' },
    ];
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      const text = el.textContent || '';
      for (const m of map) {
        if (!m.re.test(text)) continue;
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); scrollToSection(m.section); }, true);
        break;
      }
    });
  }

  function wirePricingButtons() {
    document.querySelectorAll('button, a, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      const text = (el.textContent || '').toLowerCase();
      const isPricingCta = /get started|start free trial|subscribe|choose plan|select|upgrade/.test(text);
      if (!isPricingCta) return;
      const card = el.closest('article, .plan, [class*="plan" i], [class*="pricing" i]') || el.parentElement;
      const cardText = (card?.textContent || text).toLowerCase();
      let planId = 'pro';
      if (/starter|basic|999/.test(cardText)) planId = 'starter';
      else if (/enterprise|chain|5999/.test(cardText)) planId = 'enterprise';
      el.dataset.zpBound = '1';
      el.dataset.zpPlanId = planId;
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        handleAction('plan-select', el);
      }, true);
    });
    document.querySelectorAll('[data-zp-plan-id]').forEach((el) => {
      if (el.dataset.zpBound === '1') return;
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => { e.preventDefault(); handleAction('plan-select', el); }, true);
    });
  }

  function wireHeuristicCtas() {
    const bookPattern = /book|trial|join|reserve|schedule|get started|start free/i;
    const authPattern = /log\s*in|sign\s*in|staff\s*login/i;
    const signupPattern = /sign\s*up|create\s*account|register/i;
    const dashPattern = /dashboard|admin|portal|my account/i;
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      if (el.closest(`#${AUTH_BADGE_ID}`)) return;
      const text = (el.textContent || '').toLowerCase();
      if (dashPattern.test(text)) {
        if (isAuthenticated() && /^(my account|my portal)$/i.test(text.trim())) return;
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); handleAction('dashboard', el); }, true);
        return;
      }
      if (authPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.dataset.zpHeuristic = 'login';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          handleAction(isAuthenticated() ? 'dashboard' : 'login', el);
        }, true);
        return;
      }
      if (signupPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.dataset.zpHeuristic = 'signup';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          handleAction(isAuthenticated() ? 'dashboard' : 'signup', el);
        }, true);
        return;
      }
      if (bookPattern.test(text) && !/view plan/i.test(text)) {
        el.dataset.zpBound = '1';
        el.dataset.zpHeuristic = 'book';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          handleAction('book', el);
        }, true);
      }
    });
  }

  function ensureThemeToggle() {
    if (document.getElementById(THEME_TOGGLE_ID)) return;
    const btn = document.createElement('button');
    btn.id = THEME_TOGGLE_ID;
    btn.type = 'button';
    btn.setAttribute('data-zp-action', 'toggle-theme');
    btn.setAttribute('aria-label', 'Toggle dark mode');
    btn.textContent = '🌓';
    btn.style.cssText = 'position:fixed;bottom:20px;right:20px;z-index:99999;width:44px;height:44px;border-radius:50%;border:none;background:#7c3aed;color:#fff;font-size:18px;cursor:pointer;box-shadow:0 4px 20px rgba(0,0,0,.3)';
    document.body.appendChild(btn);
    bindAction(btn);
  }

  function normalizeAuthLabels() {
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      const text = (el.textContent || '').trim();
      if (/staff\s*login/i.test(text)) el.textContent = text.replace(/staff\s*login/gi, 'Log in');
      const aria = el.getAttribute('aria-label') || '';
      if (/staff\s*login/i.test(aria)) el.setAttribute('aria-label', aria.replace(/staff\s*login/gi, 'Log in'));
    });
  }

  function ensureAuthBadge(session) {
    const authenticated = session?.authenticated;
    const existing = document.getElementById(AUTH_BADGE_ID);
    if (!authenticated) {
      existing?.remove();
      document.body.classList.remove('zp-user-authenticated');
      return;
    }
    document.body.classList.add('zp-user-authenticated');
    const name = userDisplayName(session);
    const email = session.user?.email || '';
    const initials = name.replace(/[^a-zA-Z0-9]/g, '').slice(0, 2).toUpperCase() || 'ME';
    const label = portalLabel(session.user?.role);
    let badge = existing;
    if (!badge) {
      badge = document.createElement('div');
      badge.id = AUTH_BADGE_ID;
      badge.className = 'zp-auth-user-badge';
      badge.innerHTML = `
        <button type="button" class="zp-auth-user-badge__trigger" data-zp-badge-account aria-haspopup="true">
          <span class="zp-auth-user-badge__avatar" aria-hidden="true">${escapeHtml(initials)}</span>
          <span class="zp-auth-user-badge__meta">
            <span class="zp-auth-user-badge__name">${escapeHtml(name)}</span>
            <span class="zp-auth-user-badge__role">${escapeHtml(label)}</span>
          </span>
        </button>
        <div class="zp-auth-user-badge__menu" hidden>
          <button type="button" data-zp-badge-account>${escapeHtml(portalMenuLabel(session.user?.role))}</button>
          <button type="button" data-zp-badge-book>Book appointment</button>
          <button type="button" data-zp-badge-logout>Log out</button>
        </div>`;
      document.body.appendChild(badge);
      const trigger = badge.querySelector('.zp-auth-user-badge__trigger');
      const menu = badge.querySelector('.zp-auth-user-badge__menu');
      trigger.addEventListener('click', (e) => {
        e.stopPropagation();
        menu.hidden = !menu.hidden;
      });
      document.addEventListener('click', () => { menu.hidden = true; });
      badge.querySelectorAll('[data-zp-badge-account]').forEach((btn) => {
        btn.addEventListener('click', (e) => { e.preventDefault(); menu.hidden = true; handleAction('dashboard'); });
      });
      badge.querySelector('[data-zp-badge-book]')?.addEventListener('click', (e) => {
        e.preventDefault(); menu.hidden = true; handleAction('book');
      });
      badge.querySelector('[data-zp-badge-logout]')?.addEventListener('click', (e) => {
        e.preventDefault(); menu.hidden = true; handleAction('logout');
      });
    } else {
      badge.querySelector('.zp-auth-user-badge__avatar').textContent = initials;
      badge.querySelector('.zp-auth-user-badge__name').textContent = name;
      badge.querySelector('.zp-auth-user-badge__role').textContent = label;
      const menuLabel = portalMenuLabel(session.user?.role);
      badge.querySelector('.zp-auth-user-badge__role').textContent = label;
      badge.querySelectorAll('[data-zp-badge-account]').forEach((btn) => { btn.textContent = menuLabel; });
    }
    if (email) badge.title = email;
    hideDuplicateAccountControls();
  }

  function hideDuplicateAccountControls() {
    const dupPattern = /^(my account|my portal|dashboard|staff portal|log\s*out|sign\s*out)$/i;
    document.querySelectorAll('header a, header button, nav a, nav button, [role="banner"] a, [role="banner"] button').forEach((el) => {
      if (el.closest(`#${AUTH_BADGE_ID}`) || el.closest('#zp-production-shell-overlay')) return;
      const text = (el.textContent || '').trim();
      if (!dupPattern.test(text)) return;
      el.setAttribute('data-zp-hide-when-badge', '1');
      el.style.display = 'none';
      el.setAttribute('aria-hidden', 'true');
      el.tabIndex = -1;
    });
  }

  function resetMarketingAuthUi() {
    document.body.classList.remove('zp-user-authenticated');
    document.querySelectorAll('[data-zp-auth-original]').forEach((el) => {
      const original = el.getAttribute('data-zp-auth-original');
      if (original) el.textContent = original;
      el.removeAttribute('data-zp-auth-original');
      if (el.dataset.zpAuthAction) {
        el.setAttribute('data-zp-action', el.dataset.zpAuthAction);
        delete el.dataset.zpAuthAction;
      }
      el.style.display = '';
      el.removeAttribute('aria-hidden');
    });
    document.querySelectorAll('[data-zp-heuristic="signup"]').forEach((el) => {
      el.style.display = '';
      el.removeAttribute('aria-hidden');
    });
    document.querySelectorAll('[data-zp-hide-when-badge]').forEach((el) => {
      el.style.display = '';
      el.removeAttribute('aria-hidden');
      el.removeAttribute('data-zp-hide-when-badge');
      el.tabIndex = 0;
    });
  }

  function syncMarketingAuthButtons(session) {
    const authenticated = session?.authenticated;
    const authPattern = /log\s*in|sign\s*in|staff\s*login/i;
    const signupPattern = /sign\s*up|create\s*account|register/i;
    document.querySelectorAll('[data-zp-heuristic="login"], [data-zp-heuristic="signup"]').forEach((el) => {
      if (!authenticated) return;
      if (!el.getAttribute('data-zp-auth-original')) {
        el.setAttribute('data-zp-auth-original', (el.textContent || '').trim());
      }
      if (/^(my account|my portal)$/i.test((el.textContent || '').trim())) {
        el.setAttribute('data-zp-hide-when-badge', '1');
        el.style.display = 'none';
        el.setAttribute('aria-hidden', 'true');
        return;
      }
      el.textContent = portalLabel(session.user?.role);
      el.setAttribute('aria-label', `${userDisplayName(session)} — open account`);
    });
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.closest(`#${AUTH_BADGE_ID}`)) return;
      const text = (el.textContent || '').trim();
      if (authenticated && /^(my account|my portal)$/i.test(text) && !el.dataset.zpHeuristic) {
        el.setAttribute('data-zp-hide-when-badge', '1');
        el.style.display = 'none';
        el.setAttribute('aria-hidden', 'true');
        return;
      }
      if (authenticated && signupPattern.test(text)) {
        el.style.display = 'none';
        el.setAttribute('aria-hidden', 'true');
      } else if (authenticated && authPattern.test(text) && !el.dataset.zpHeuristic) {
        if (!el.getAttribute('data-zp-auth-original')) {
          el.setAttribute('data-zp-auth-original', text);
        }
        el.textContent = portalLabel(session.user?.role);
      }
    });
  }

  function updateAuthUi() {
    const session = RT()?.getSession();
    const authenticated = session?.authenticated;
    ensureAuthBadge(session);
    syncMarketingAuthButtons(session);
    document.querySelectorAll('[data-zp-action="dashboard"]').forEach((el) => {
      if (!authenticated) {
        el.style.display = 'none';
        el.setAttribute('aria-hidden', 'true');
        return;
      }
      el.style.display = '';
      el.setAttribute('aria-hidden', 'false');
      el.textContent = portalLabel(session.user?.role);
    });
    document.querySelectorAll('[data-zp-action="login"]').forEach((el) => {
      if (authenticated) {
        if (!el.dataset.zpAuthAction) el.dataset.zpAuthAction = 'login';
        if (!el.getAttribute('data-zp-auth-original')) {
          el.setAttribute('data-zp-auth-original', (el.textContent || '').trim());
        }
        el.textContent = portalLabel(session.user?.role);
        el.setAttribute('data-zp-action', 'dashboard');
        el.dataset.zpBound = '0';
        bindAction(el);
      }
    });
  }

  function afterAuthSuccess(openDefaultDashboard) {
    updateAuthUi();
    const pending = consumePendingView();
    if (pending) {
      openShell(pending);
      return;
    }
    const role = RT()?.getSession()?.user?.role;
    const openAdmin = openDefaultDashboard || RT()?.isAdminRole?.(role) || RT()?.isTrainerRole?.(role);
    if (openAdmin) openShell('dashboard');
  }

  async function init() {
    const runtime = RT();
    if (!runtime) return;
    try {
      const relayRestored = runtime.restoreOAuthSessionFromRelay?.();
      const oauthHandled = relayRestored || (await runtime.handleOAuthCallback?.());
      if (relayRestored || oauthHandled) {
        afterAuthSuccess(false);
      }
    } catch (err) {
      console.warn('[ZapporaProduction] OAuth callback failed:', err.message);
    }
    runtime.initTheme();
    wireDataZpActions();
    wireHashNav();
    wireMarketingNav();
    wirePricingButtons();
    wireHeuristicCtas();
    normalizeAuthLabels();
    updateAuthUi();
    try {
      await runtime.refreshCache();
      hydrateMarketingCatalog();
    } catch (err) {
      console.warn('[ZapporaProduction] Live data unavailable:', err.message);
    }
    global.addEventListener('zappora-production-runtime', (e) => {
      if (e.detail?.type === 'auth.login') afterAuthSuccess(false);
      if (e.detail?.type === 'auth.logout') {
        Shell()?.close?.();
        resetMarketingAuthUi();
        updateAuthUi();
      }
      if (e.detail?.type === 'data.refresh') {
        runtime.bindLiveData();
        hydrateMarketingCatalog();
      }
    });
    const observer = new MutationObserver(() => {
      wireDataZpActions();
      wirePricingButtons();
      wireHeuristicCtas();
      updateAuthUi();
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  global.ZapporaProductionSiteBridge = {
    init,
    updateAuthUi,
    handleAction,
    setPendingView,
    consumePendingView,
    afterAuthSuccess,
    hydrateMarketingCatalog,
    VERSION: BRIDGE_VERSION,
  };
})(typeof window !== 'undefined' ? window : globalThis);
