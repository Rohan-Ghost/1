/**
 * Injected into generated preview pages — wires Login / Dashboard clicks
 * to Zappora preview runtime with admin vs customer experiences.
 */
(function (global) {
  'use strict';

  const STYLE_ID = 'zappora-preview-bridge-styles';

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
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
      return new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    } catch {
      return value;
    }
  }

  function seedConfig() {
    const config = global.__ZAPPORA_PREVIEW_CONFIG__ || {};
    if (!config.appName) return;
    try {
      sessionStorage.setItem('zappora_app_name', config.appName);
      sessionStorage.setItem('zappora_app_prompt', config.prompt || '');
      sessionStorage.setItem('zappora_app_color', config.color || '#8a3293');
      if (config.previewUrl) sessionStorage.setItem('zappora_preview_url', config.previewUrl);
      if (config.businessConfiguration) {
        sessionStorage.setItem('zappora_business_config', JSON.stringify(config.businessConfiguration));
      }
    } catch {
      /* ignore */
    }
  }

  function injectStyles() {
    if (document.getElementById(STYLE_ID)) return;
    const accent = global.__ZAPPORA_PREVIEW_CONFIG__?.color || '#6d28d9';
    const style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = `
      .zp-overlay { position: fixed; inset: 0; z-index: 2147483000; background: rgba(15,23,42,.55); display: grid; place-items: center; padding: 20px; }
      .zp-modal, .zp-panel { width: min(100%, 420px); background: #fff; border-radius: 18px; box-shadow: 0 24px 80px rgba(15,23,42,.28); color: #111827; font-family: Inter, Poppins, system-ui, sans-serif; }
      .zp-panel { width: min(100%, 1120px); max-height: 92vh; overflow: hidden; display: flex; flex-direction: column; }
      .zp-modal__head, .zp-panel__head { padding: 22px 24px 12px; border-bottom: 1px solid #e5e7eb; display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
      .zp-modal__head h2, .zp-panel__head h2 { margin: 0; font-size: 22px; }
      .zp-modal__head p, .zp-panel__head p { margin: 6px 0 0; color: #6b7280; font-size: 13px; }
      .zp-close { border: none; background: #f3f4f6; width: 36px; height: 36px; border-radius: 10px; cursor: pointer; font-size: 18px; }
      .zp-modal__body, .zp-panel__body { padding: 20px 24px 24px; overflow: auto; }
      .zp-form { display: grid; gap: 14px; }
      .zp-form label { display: grid; gap: 6px; font-size: 12px; font-weight: 600; color: #374151; }
      .zp-form input, .zp-form select { border: 1px solid #d1d5db; border-radius: 10px; padding: 11px 12px; font-size: 14px; }
      .zp-btn { border: none; border-radius: 10px; padding: 12px 16px; font-size: 14px; font-weight: 700; cursor: pointer; }
      .zp-btn--primary { background: linear-gradient(135deg, ${accent}, #473091); color: #fff; }
      .zp-btn--ghost { background: #fff; border: 1px solid #d1d5db; color: #111827; }
      .zp-row { display: flex; justify-content: space-between; gap: 12px; align-items: center; }
      .zp-link { border: none; background: transparent; color: ${accent}; font-weight: 600; cursor: pointer; }
      .zp-hint { margin-top: 12px; font-size: 12px; color: #6b7280; }
      .zp-error { color: #b91c1c; font-size: 12px; min-height: 18px; }
      .zp-kpis { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 12px; margin-bottom: 16px; }
      .zp-kpi { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 14px; padding: 14px; }
      .zp-kpi span { display: block; font-size: 11px; color: #6b7280; text-transform: uppercase; }
      .zp-kpi strong { display: block; margin-top: 6px; font-size: 24px; }
      .zp-table { width: 100%; border-collapse: collapse; font-size: 13px; }
      .zp-table th, .zp-table td { padding: 10px 8px; border-bottom: 1px solid #f3f4f6; text-align: left; }
      .zp-badge { display: inline-block; padding: 4px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: capitalize; background: #ecfdf5; color: #047857; }
      .zp-tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
      .zp-tab { border: 1px solid #e5e7eb; background: #f9fafb; border-radius: 999px; padding: 8px 12px; cursor: pointer; font-size: 12px; font-weight: 600; }
      .zp-tab.is-active { background: #eef2ff; border-color: ${accent}; color: ${accent}; }
      @media (max-width: 800px) { .zp-kpis { grid-template-columns: repeat(2,minmax(0,1fr)); } }
    `;
    document.head.appendChild(style);
  }

  function isAuthAction(element) {
    const text = `${element.textContent || ''} ${element.getAttribute('aria-label') || ''} ${element.getAttribute('title') || ''}`.toLowerCase();
    const href = (element.getAttribute('href') || '').toLowerCase();
    return /login|sign[\s-]?in|log[\s-]?in|dashboard|admin|account|portal/.test(text)
      || /login|dashboard|signin|sign-in|account/.test(href);
  }

  function isDashboardAction(element) {
    const text = `${element.textContent || ''} ${element.getAttribute('href') || ''}`.toLowerCase();
    return /dashboard|admin|portal|my account/.test(text);
  }

  function defaultAdminEmail() {
    const business = global.__ZAPPORA_PREVIEW_CONFIG__?.appName || 'business';
    const slug = String(business).toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 16) || 'business';
    return `admin@${slug}.in`;
  }

  function showLoginModal(onSuccess) {
    const existing = document.getElementById('zp-login-overlay');
    if (existing) existing.remove();

    const overlay = document.createElement('div');
    overlay.id = 'zp-login-overlay';
    overlay.className = 'zp-overlay';
    overlay.innerHTML = `
      <div class="zp-modal" role="dialog" aria-modal="true" aria-labelledby="zp-login-title">
        <div class="zp-modal__head">
          <div>
            <h2 id="zp-login-title">Welcome back</h2>
            <p>Sign in with your work email. Admins and customers use the same login.</p>
          </div>
          <button type="button" class="zp-close" data-zp-close aria-label="Close">&times;</button>
        </div>
        <div class="zp-modal__body">
          <form class="zp-form" id="zp-login-form">
            <label>Email address<input type="email" name="email" value="${escapeHtml(defaultAdminEmail())}" autocomplete="username" required /></label>
            <label>Password<input type="password" name="password" value="demo" autocomplete="current-password" required /></label>
            <div class="zp-row">
              <label><input type="checkbox" checked /> Remember me</label>
              <button type="button" class="zp-link" data-zp-forgot>Forgot password?</button>
            </div>
            <div class="zp-error" id="zp-login-error"></div>
            <button type="submit" class="zp-btn zp-btn--primary">Sign in</button>
          </form>
          <p class="zp-hint">Preview mode: password is <strong>demo</strong>. Use <strong>admin@...</strong> for admin dashboard or any customer email for user view.</p>
        </div>
      </div>`;

    overlay.addEventListener('click', (event) => {
      if (event.target === overlay || event.target.closest('[data-zp-close]')) overlay.remove();
    });
    overlay.querySelector('[data-zp-forgot]')?.addEventListener('click', () => {
      overlay.querySelector('#zp-login-error').textContent = 'Password reset is available after production deployment.';
    });
    overlay.querySelector('#zp-login-form')?.addEventListener('submit', (event) => {
      event.preventDefault();
      const form = event.target;
      const errorEl = overlay.querySelector('#zp-login-error');
      try {
        const auth = global.ZapporaPreviewRuntime.login(form.email.value.trim(), form.password.value);
        overlay.remove();
        onSuccess?.(auth.user);
      } catch (error) {
        errorEl.textContent = error.message || 'Sign in failed.';
      }
    });

    document.body.appendChild(overlay);
  }

  function renderAdminPanel(state, user) {
    const dash = global.ZapporaPreviewRuntime.getDashboard();
    const bookings = global.ZapporaPreviewRuntime.listBookings();
    return `
      <div class="zp-kpis">
        <div class="zp-kpi"><span>Today</span><strong>${dash.todayBookings}</strong></div>
        <div class="zp-kpi"><span>Pending</span><strong>${dash.pendingBookings}</strong></div>
        <div class="zp-kpi"><span>Customers</span><strong>${dash.activeCustomers}</strong></div>
        <div class="zp-kpi"><span>Revenue</span><strong>${formatCurrency(dash.monthlyRevenue, state.business.currency)}</strong></div>
      </div>
      <table class="zp-table">
        <thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Status</th></tr></thead>
        <tbody>
          ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td><span class="zp-badge">${escapeHtml(b.status)}</span></td></tr>`).join('')}
        </tbody>
      </table>
      <p class="zp-hint">Signed in as <strong>${escapeHtml(user.name)}</strong> (${escapeHtml(user.role)}).</p>`;
  }

  function renderCustomerPanel(state, user) {
    const bookings = global.ZapporaPreviewRuntime.listBookings().filter((b) =>
      b.customer.toLowerCase().includes(user.name.toLowerCase()) || user.role === 'customer'
    ).slice(0, 5);
    const services = global.ZapporaPreviewRuntime.listServices();
    return `
      <div class="zp-tabs">
        <button type="button" class="zp-tab is-active">My bookings</button>
        <button type="button" class="zp-tab">Book service</button>
      </div>
      <table class="zp-table">
        <thead><tr><th>Service</th><th>When</th><th>Status</th></tr></thead>
        <tbody>
          ${bookings.length ? bookings.map((b) => `<tr><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td><span class="zp-badge">${escapeHtml(b.status)}</span></td></tr>`).join('') : `<tr><td colspan="3">No bookings yet for ${escapeHtml(user.email)}.</td></tr>`}
        </tbody>
      </table>
      <p class="zp-hint">Available services: ${services.map((s) => escapeHtml(s.name)).join(', ')}.</p>`;
  }

  function showDashboardPanel(user) {
    const existing = document.getElementById('zp-dashboard-overlay');
    if (existing) existing.remove();

    const state = global.ZapporaPreviewRuntime.loadState();
    const isAdmin = ['owner', 'admin', 'staff'].includes(user.role);
    const overlay = document.createElement('div');
    overlay.id = 'zp-dashboard-overlay';
    overlay.className = 'zp-overlay';
    overlay.innerHTML = `
      <div class="zp-panel" role="dialog" aria-modal="true">
        <div class="zp-panel__head">
          <div>
            <h2>${isAdmin ? 'Admin Dashboard' : 'My Account'}</h2>
            <p>${escapeHtml(state.business.name)} · ${isAdmin ? 'Manage bookings, customers, and revenue' : 'View your bookings and services'}</p>
          </div>
          <div class="zp-row">
            <button type="button" class="zp-btn zp-btn--ghost" data-zp-logout>Sign out</button>
            <button type="button" class="zp-close" data-zp-close aria-label="Close">&times;</button>
          </div>
        </div>
        <div class="zp-panel__body" id="zp-dashboard-body"></div>
      </div>`;

    const body = overlay.querySelector('#zp-dashboard-body');
    body.innerHTML = isAdmin ? renderAdminPanel(state, user) : renderCustomerPanel(state, user);

    overlay.addEventListener('click', (event) => {
      if (event.target === overlay || event.target.closest('[data-zp-close]')) overlay.remove();
    });
    overlay.querySelector('[data-zp-logout]')?.addEventListener('click', () => {
      global.ZapporaPreviewRuntime.logout();
      overlay.remove();
    });

    document.body.appendChild(overlay);
  }

  function requireAuth(openDashboard) {
    const session = global.ZapporaPreviewRuntime.getSession();
    if (session.authenticated) {
      showDashboardPanel(session.user);
      return;
    }
    showLoginModal((user) => {
      if (openDashboard) showDashboardPanel(user);
    });
  }

  function wireInteractiveElements() {
    const selectors = 'a, button, [role="button"], input[type="button"], input[type="submit"]';
    document.querySelectorAll(selectors).forEach((element) => {
      if (element.dataset.zpBound === '1') return;
      if (!isAuthAction(element)) return;
      element.dataset.zpBound = '1';
      element.addEventListener('click', (event) => {
        event.preventDefault();
        event.stopPropagation();
        if (isDashboardAction(element)) {
          requireAuth(true);
        } else {
          requireAuth(false);
        }
      }, true);
    });
  }

  function boot() {
    if (!global.ZapporaPreviewRuntime || !global.ZapporaPreviewMockData) return;
    seedConfig();
    injectStyles();
    global.ZapporaPreviewRuntime.loadState();
    wireInteractiveElements();

    const observer = new MutationObserver(() => wireInteractiveElements());
    observer.observe(document.documentElement, { childList: true, subtree: true });

    global.parent?.postMessage({ protocol: global.ZapporaPreviewRuntime.PROTOCOL, type: 'bridge.ready' }, '*');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(typeof window !== 'undefined' ? window : globalThis);
