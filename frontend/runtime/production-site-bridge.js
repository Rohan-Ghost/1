/**
 * Zappora Production Site Bridge — wires AI HTML to live tenant API + app shell.
 */
(function (global) {
  'use strict';

  const BRIDGE_VERSION = '2.0.0';
  const THEME_TOGGLE_ID = 'zp-theme-toggle';

  function RT() { return global.ZapporaProductionRuntime; }
  function Shell() { return global.ZapporaProductionAppShell; }

  function getConfig() {
    return RT()?.getConfig() || {};
  }

  function escapeHtml(v) {
    return String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }

  function openShell(view) {
    const session = RT()?.getSession();
    if (view === 'dashboard' && !session?.authenticated) {
      openShell('login');
      return;
    }
    Shell()?.open({ initialView: view });
  }

  function portalLabel(role) {
    if (RT().isAdminRole(role)) return 'Dashboard';
    if (RT().isTrainerRole(role)) return 'Staff portal';
    return 'My account';
  }

  function handleAction(action, el) {
    const runtime = RT();
    if (!runtime) return;
    switch (action) {
      case 'login':
        openShell('login');
        break;
      case 'signup':
        openShell('signup');
        break;
      case 'dashboard':
        openShell('dashboard');
        break;
      case 'book':
      case 'book-now':
        openShell('booking-wizard');
        break;
      case 'logout':
        runtime.logout();
        updateAuthUi();
        break;
      case 'plan-select':
      case 'checkout': {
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
    const text = (el?.textContent || '').toLowerCase();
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
      const inPricing = el.closest('#pricing, [id*="pricing" i], section');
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
        const session = RT()?.getSession();
        if (!session?.authenticated) {
          openShell('login');
          return;
        }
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
      const text = (el.textContent || '').toLowerCase();
      if (dashPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); handleAction('dashboard', el); }, true);
        return;
      }
      if (authPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); handleAction('login', el); }, true);
        return;
      }
      if (signupPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); handleAction('signup', el); }, true);
        return;
      }
      if (bookPattern.test(text) && !/view plan/i.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => { e.preventDefault(); handleAction('book', el); }, true);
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

  function updateAuthUi() {
    const session = RT()?.getSession();
    const authenticated = session?.authenticated;
    const role = session?.user?.role;
    document.querySelectorAll('[data-zp-action="dashboard"]').forEach((el) => {
      if (!authenticated) {
        el.style.display = 'none';
        el.setAttribute('aria-hidden', 'true');
        return;
      }
      el.style.display = '';
      el.setAttribute('aria-hidden', 'false');
      el.textContent = portalLabel(role);
    });
    document.querySelectorAll('[data-zp-action="login"]').forEach((el) => {
      if (authenticated) {
        el.textContent = portalLabel(role);
        el.setAttribute('data-zp-action', 'dashboard');
        el.dataset.zpBound = '0';
        bindAction(el);
      }
    });
  }

  async function init() {
    const runtime = RT();
    if (!runtime) return;
    try {
      const relayRestored = runtime.restoreOAuthSessionFromRelay?.();
      const oauthHandled = relayRestored || (await runtime.handleOAuthCallback?.());
      if (oauthHandled || relayRestored) {
        updateAuthUi();
        openShell('dashboard');
      }
    } catch (err) {
      console.warn('[ZapporaProduction] OAuth callback failed:', err.message);
    }
    runtime.initTheme();
    ensureThemeToggle();
    wireDataZpActions();
    wireHashNav();
    wireMarketingNav();
    wirePricingButtons();
    wireHeuristicCtas();
    normalizeAuthLabels();
    updateAuthUi();
    try {
      await runtime.refreshCache();
    } catch (err) {
      console.warn('[ZapporaProduction] Live data unavailable:', err.message);
    }
    global.addEventListener('zappora-production-runtime', (e) => {
      if (e.detail?.type === 'auth.login' || e.detail?.type === 'auth.logout') updateAuthUi();
      if (e.detail?.type === 'data.refresh') runtime.bindLiveData();
    });
    const observer = new MutationObserver(() => {
      wireDataZpActions();
      wirePricingButtons();
      wireHeuristicCtas();
      updateAuthUi();
    });
    observer.observe(document.body, { childList: true, subtree: true });
  }

  global.ZapporaProductionSiteBridge = { init, updateAuthUi, handleAction, VERSION: BRIDGE_VERSION };
})(typeof window !== 'undefined' ? window : globalThis);
