/**
 * Zappora Preview Site Bridge — invisible Layer 2 wiring.
 * Wires AI-generated UI to PreviewRuntime SDK via data-zp-* attributes
 * and heuristics. Does NOT impose visible sameness when AI already
 * generated auth/dashboard UI.
 */
(function (global) {
  'use strict';

  const STYLE_ID = 'zappora-preview-bridge-styles';
  const FALLBACK_ID = 'zp-auth-fallback';
  const BRIDGE_VERSION = '4.0.0';

  const RT = () => global.ZapporaPreviewRuntime;
  const Shell = () => global.ZapporaPreviewAppShell;

  function openAppShell(initialView) {
    const shell = Shell();
    if (!shell?.open) {
      console.warn('[ZapporaPreview] App shell not loaded.');
      return null;
    }
    const config = getConfig();
    return shell.open({ initialView, accent: config.color });
  }

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function getConfig() {
    const inline = global.__ZAPPORA_PREVIEW_CONFIG__ || {};
    const businessName = inline.appName
      || (document.querySelector('h1, .logo, header')?.textContent || '').trim().split('\n')[0]
      || document.title
      || 'My Business';
    return {
      appName: businessName.slice(0, 48),
      prompt: inline.prompt || '',
      color: inline.color || '#ea580c',
      jobId: inline.jobId || '',
      previewUrl: inline.previewUrl || '',
      businessConfiguration: inline.businessConfiguration || { businessName, market: 'SMB' },
    };
  }

  function slugify(name) {
    return String(name || 'business').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 16) || 'business';
  }

  function defaultAdminEmail(config) {
    return `admin@${slugify(config.appName)}.in`;
  }

  function formatCurrency(amount, currency) {
    try {
      return new Intl.NumberFormat('en-IN', { style: 'currency', currency: currency || 'INR', maximumFractionDigits: 0 }).format(amount || 0);
    } catch {
      return `₹${amount || 0}`;
    }
  }

  function formatDate(value) {
    try {
      return new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch {
      return value;
    }
  }

  function seedConfig(config) {
    try {
      sessionStorage.setItem('zappora_app_name', config.appName);
      sessionStorage.setItem('zappora_app_prompt', config.prompt || '');
      sessionStorage.setItem('zappora_app_color', config.color || '#ea580c');
      if (config.jobId) sessionStorage.setItem('zappora_job_id', config.jobId);
      if (config.previewUrl) sessionStorage.setItem('zappora_preview_url', config.previewUrl);
      if (config.businessConfiguration) {
        sessionStorage.setItem('zappora_business_config', JSON.stringify(config.businessConfiguration));
      }
    } catch {
      /* ignore */
    }
  }

  function injectBridgeStyles(accent) {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = `
      #${FALLBACK_ID} {
        position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%); z-index: 2147482000;
        display: flex; gap: 8px; align-items: center; padding: 6px;
        background: rgba(17,24,39,.92); border: 1px solid rgba(255,255,255,.12);
        border-radius: 999px; box-shadow: 0 12px 40px rgba(0,0,0,.35);
        backdrop-filter: blur(12px); font-family: system-ui, sans-serif;
      }
      #${FALLBACK_ID}::before {
        content: 'Preview app'; font-size: 10px; font-weight: 700; letter-spacing: .06em;
        text-transform: uppercase; color: #9ca3af; padding: 0 6px 0 10px;
      }
      #${FALLBACK_ID} button {
        border: 1px solid rgba(255,255,255,.14); background: rgba(255,255,255,.08);
        color: #f9fafb; border-radius: 999px; padding: 9px 16px;
        font-size: 13px; font-weight: 600; cursor: pointer;
      }
      #${FALLBACK_ID} button[data-zp-action="dashboard"] {
        border: none; color: #fff; background: ${accent};
      }
      .zp-overlay { position: fixed; inset: 0; z-index: 2147483000; background: rgba(15,23,42,.55); display: grid; place-items: center; padding: 20px; }
      .zp-modal { background: #fff; border-radius: 18px; box-shadow: 0 24px 80px rgba(15,23,42,.28); color: #111827; font-family: system-ui, sans-serif; width: min(100%, 440px); }
      .zp-modal__head { padding: 22px 24px 12px; border-bottom: 1px solid #e5e7eb; display: flex; justify-content: space-between; gap: 12px; }
      .zp-modal__head h2 { margin: 0; font-size: 22px; }
      .zp-modal__head p { margin: 6px 0 0; color: #6b7280; font-size: 13px; }
      .zp-modal__body { padding: 20px 24px 24px; }
      .zp-form { display: grid; gap: 14px; }
      .zp-form label { display: grid; gap: 6px; font-size: 12px; font-weight: 600; color: #374151; }
      .zp-form input, .zp-form select { border: 1px solid #d1d5db; border-radius: 10px; padding: 11px 12px; font-size: 14px; }
      .zp-btn { border: none; border-radius: 10px; padding: 12px 16px; font-size: 14px; font-weight: 700; cursor: pointer; }
      .zp-btn--primary { background: ${accent}; color: #fff; }
      .zp-close { border: none; background: #f3f4f6; width: 36px; height: 36px; border-radius: 10px; cursor: pointer; font-size: 18px; }
      .zp-hint { margin-top: 12px; font-size: 12px; color: #6b7280; }
      .zp-error { color: #b91c1c; font-size: 12px; min-height: 18px; }
      .zp-panel { background: #fff; border-radius: 18px; box-shadow: 0 24px 80px rgba(15,23,42,.28); color: #111827; width: min(100%, 920px); max-height: 88vh; overflow: auto; }
      .zp-panel__head { padding: 22px 24px 12px; border-bottom: 1px solid #e5e7eb; display: flex; justify-content: space-between; gap: 12px; }
      .zp-panel__head h2 { margin: 0; font-size: 22px; }
      .zp-panel__body { padding: 20px 24px 24px; }
      .zp-kpis { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 12px; margin-bottom: 16px; }
      .zp-kpi { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 14px; padding: 14px; }
      .zp-kpi span { display: block; font-size: 11px; color: #6b7280; text-transform: uppercase; }
      .zp-kpi strong { display: block; margin-top: 6px; font-size: 24px; color: #111827; }
      .zp-table { width: 100%; border-collapse: collapse; font-size: 13px; }
      .zp-table th, .zp-table td { padding: 10px 8px; border-bottom: 1px solid #f3f4f6; text-align: left; }
      .zp-badge { display: inline-block; padding: 4px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: capitalize; background: #ecfdf5; color: #047857; }
      [data-zp-bound="1"] { transition: opacity .2s; }
      @media (max-width: 768px) { .zp-kpis { grid-template-columns: repeat(2,minmax(0,1fr)); } }
    `;
    document.head.appendChild(style);
  }

  function isElementVisible(el) {
    if (!el || el.closest(`#${FALLBACK_ID}`)) return false;
    if (el.closest('[hidden], .hidden, [aria-hidden="true"]')) return false;
    const style = global.getComputedStyle(el);
    if (style.display === 'none' || style.visibility === 'hidden' || Number(style.opacity) === 0) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 4 && rect.height > 4;
  }

  function hasAiAuthUi() {
    const explicit = document.querySelector('[data-zp-action="login"], [data-zp-action="dashboard"], [data-zp-action="signin"]');
    if (explicit && isElementVisible(explicit)) return true;

    for (const el of document.querySelectorAll('a, button, [role="button"]')) {
      if (!isElementVisible(el)) continue;
      const inChrome = el.closest('header, nav, [role="banner"], [role="navigation"]');
      const rect = el.getBoundingClientRect();
      const inTopStrip = rect.top >= 0 && rect.top < 140;
      if (!inChrome && !inTopStrip) continue;
      const text = `${el.textContent || ''} ${el.getAttribute('href') || ''}`.toLowerCase();
      if (/login|sign[\s-]?in|dashboard|my account|portal|admin/.test(text)) return true;
    }
    return false;
  }

  function injectFallbackAuth(config) {
    if (document.getElementById(FALLBACK_ID) || hasAiAuthUi()) return;
    const bar = document.createElement('div');
    bar.id = FALLBACK_ID;
    bar.setAttribute('aria-label', 'Preview authentication');
    bar.innerHTML = `
      <button type="button" data-zp-action="login">Log in</button>
      <button type="button" data-zp-action="dashboard">Dashboard</button>`;
    document.body.appendChild(bar);
  }

  function resolveBindValue(path) {
    const runtime = RT();
    if (!runtime) return '';
    const state = runtime.loadState();
    const stats = runtime.dashboard.getStats();

    const map = {
      'dashboard.todayBookings': stats.todayBookings,
      'dashboard.pendingBookings': stats.pendingBookings,
      'dashboard.activeCustomers': stats.activeCustomers,
      'dashboard.monthlyRevenue': stats.monthlyRevenue,
      'business.name': state.business.name,
      'business.category': state.business.category,
      'session.user.name': runtime.auth.getSession().user?.name || '',
      'session.user.role': runtime.auth.getSession().user?.role || '',
    };

    if (map[path] !== undefined) return map[path];

    if (path === 'bookings.list') return runtime.bookings.list();
    if (path === 'services.list') return runtime.services.list();
    if (path === 'plans.list') return runtime.plans.list();
    if (path === 'dashboard.recentBookings') return runtime.dashboard.getRecentBookings();

    return '';
  }

  function formatBindValue(value, format, currency) {
    if (format === 'currency') return formatCurrency(value, currency);
    if (format === 'date') return formatDate(value);
    if (Array.isArray(value)) return String(value.length);
    return value == null ? '' : String(value);
  }

  function bindDataTargets() {
    const runtime = RT();
    if (!runtime) return;
    const state = runtime.loadState();
    const currency = state.business.currency;

    document.querySelectorAll('[data-zp-bind]:not([data-zp-bound="1"])').forEach((el) => {
      const path = el.getAttribute('data-zp-bind');
      const format = el.getAttribute('data-zp-format') || 'text';
      const value = resolveBindValue(path);

      if (Array.isArray(value) && el.hasAttribute('data-zp-template')) {
        const template = el.querySelector('[data-zp-item]') || el.firstElementChild;
        if (!template) return;
        const html = value.map((item) => {
          let row = template.outerHTML;
          Object.keys(item).forEach((key) => {
            row = row.replace(new RegExp(`\\{\\{${key}\\}\\}`, 'g'), escapeHtml(item[key]));
          });
          return row;
        }).join('');
        el.innerHTML = html;
      } else {
        el.textContent = formatBindValue(value, format, currency);
      }
      el.dataset.zpBound = '1';
    });
  }

  function showLoginModal(onSuccess) {
    const instance = openAppShell('login');
    if (instance && onSuccess) {
      const handler = (e) => {
        if (e.detail?.user) {
          global.removeEventListener('zappora-preview-auth', handler);
          onSuccess(e.detail.user);
        }
      };
      global.addEventListener('zappora-preview-auth', handler);
    }
  }

  function showBookingModal() {
    const runtime = RT();
    const session = runtime.auth.getSession();
    if (!session.authenticated) {
      showLoginModal(() => openAppShell('booking-wizard'));
      return;
    }
    openAppShell('booking-wizard');
  }

  function navigateToDashboardRegion() {
    const region = document.querySelector('[data-zp-region="dashboard"]');
    if (region) {
      region.scrollIntoView({ behavior: 'smooth', block: 'start' });
      bindDataTargets();
      return true;
    }
    return false;
  }

  function showDashboardPanel(user) {
    openAppShell(['owner', 'admin', 'staff'].includes(user.role) ? 'dashboard' : 'bookings');
  }

  function openDashboard(user) {
    if (!navigateToDashboardRegion()) showDashboardPanel(user);
  }

  function handleAction(action, el) {
    const runtime = RT();
    if (!runtime) return;

    if (action === 'login' || action === 'signin') {
      const session = runtime.auth.getSession();
      if (session.authenticated) return;
      showLoginModal();
      return;
    }

    if (action === 'logout' || action === 'signout') {
      runtime.auth.logout();
      bindDataTargets();
      return;
    }

    if (action === 'dashboard' || action === 'account' || action === 'portal') {
      const session = runtime.auth.getSession();
      if (!session.authenticated) {
        showLoginModal((user) => openDashboard(user));
        return;
      }
      openDashboard(session.user);
      return;
    }

    if (action === 'book' || action === 'booking') {
      const session = runtime.auth.getSession();
      if (!session.authenticated) {
        showLoginModal(() => showBookingModal());
        return;
      }
      showBookingModal();
      return;
    }

    if (action === 'plan-select') {
      const planId = el?.getAttribute('data-zp-plan-id') || el?.dataset?.zpPlanId;
      if (!planId) return;
      try {
        runtime.plans.select(planId);
        bindDataTargets();
        global.dispatchEvent(new CustomEvent('zappora-preview-plan', { detail: { planId } }));
      } catch (error) {
        console.warn('[ZapporaPreview]', error.message);
      }
    }
  }

  function bindActionElement(el) {
    if (el.dataset.zpBound === '1') return;
    const action = el.getAttribute('data-zp-action');
    if (!action) return;
    el.dataset.zpBound = '1';
    el.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      handleAction(action, el);
    }, true);
  }

  function wireDataZpActions() {
    document.querySelectorAll('[data-zp-action]').forEach(bindActionElement);
  }

  function wireHashNavigation() {
    document.querySelectorAll('a[href^="#"]').forEach((el) => {
      if (el.dataset.zpBound === '1') return;
      const href = el.getAttribute('href') || '';
      if (href === '#' || href === '#!') {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          global.scrollTo({ top: 0, behavior: 'smooth' });
        }, true);
        return;
      }
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const targetId = href.slice(1);
        const target = document.getElementById(targetId) || document.querySelector(`[name="${CSS.escape(targetId)}"]`);
        if (target) {
          target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          return;
        }
        console.warn('[ZapporaPreview] Section not found:', targetId);
      }, true);
    });
  }

  function wireHeuristicCtas() {
    const ctaPattern = /join now|free trial|book now|book appointment|get started|sign up|register|start trial/i;
    const authPattern = /login|sign[\s-]?in|dashboard|account|portal|admin/i;

    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      if (el.closest(`#${FALLBACK_ID}`)) return;

      const text = `${el.textContent || ''} ${el.getAttribute('href') || ''}`.toLowerCase();

      if (authPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          handleAction(/dashboard|admin|portal|account/.test(text) ? 'dashboard' : 'login', el);
        }, true);
        return;
      }

      if (ctaPattern.test(text)) {
        el.dataset.zpBound = '1';
        el.addEventListener('click', (e) => {
          e.preventDefault();
          e.stopPropagation();
          handleAction('book', el);
        }, true);
      }
    });

    document.querySelectorAll('[data-zp-plan-id]').forEach((el) => {
      if (el.dataset.zpBound === '1') return;
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        handleAction('plan-select', el);
      }, true);
    });
  }

  function boot() {
    if (!RT() || !global.ZapporaPreviewMockData) {
      console.warn('[ZapporaPreview] Runtime not loaded — preview served without proxy injection.');
      return;
    }
    if (!global.ZapporaPreviewDomainPacks) {
      console.warn('[ZapporaPreview] Domain packs missing — using generic business semantics.');
    }
    if (!Shell()?.open) {
      console.warn('[ZapporaPreview] App shell missing — falling back to basic overlays only.');
    }

    const config = getConfig();
    global.__ZAPPORA_PREVIEW_CONFIG__ = { ...config, ...(global.__ZAPPORA_PREVIEW_CONFIG__ || {}) };
    seedConfig(config);
    injectBridgeStyles(config.color);
    RT().loadState();

    injectFallbackAuth(config);
    wireDataZpActions();
    wireHashNavigation();
    wireHeuristicCtas();
    bindDataTargets();

    const observer = new MutationObserver(() => {
      injectFallbackAuth(config);
      wireDataZpActions();
      wireHashNavigation();
      wireHeuristicCtas();
      bindDataTargets();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });

    global.addEventListener('zappora-preview-runtime', () => {
      bindDataTargets();
    });

    global.addEventListener('message', (event) => {
      const data = event.data;
      if (!data || data.protocol !== RT().PROTOCOL) return;
      if (data.type === 'parent.action' && data.action) {
        handleAction(String(data.action), null);
      }
    });

    global.parent?.postMessage({
      protocol: RT().PROTOCOL,
      type: 'bridge.ready',
      version: BRIDGE_VERSION,
      mode: hasAiAuthUi() ? 'hybrid-shell' : 'fallback-auth',
      shell: Boolean(Shell()?.open),
      pack: global.ZapporaPreviewDomainPacks?.VERSION || null,
    }, '*');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(typeof window !== 'undefined' ? window : globalThis);
