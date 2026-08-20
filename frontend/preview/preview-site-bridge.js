/**
 * Injected into generated preview pages — guarantees Login + Dashboard
 * and production-grade admin/customer experiences.
 */
(function (global) {
  'use strict';

  const STYLE_ID = 'zappora-preview-bridge-styles';
  const CHROME_ID = 'zp-app-chrome';
  const BRIDGE_VERSION = '2.0.0';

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
      if (config.previewUrl) sessionStorage.setItem('zappora_preview_url', config.previewUrl);
      if (config.businessConfiguration) {
        sessionStorage.setItem('zappora_business_config', JSON.stringify(config.businessConfiguration));
      }
    } catch {
      /* ignore */
    }
  }

  function injectStyles(accent) {
    if (document.getElementById(STYLE_ID)) return;
    const style = document.createElement('style');
    style.id = STYLE_ID;
    style.textContent = `
      body { padding-top: 56px !important; }
      #${CHROME_ID} {
        position: fixed; top: 0; left: 0; right: 0; z-index: 2147482000;
        height: 56px; display: flex; align-items: center; justify-content: space-between;
        padding: 0 20px; gap: 16px;
        background: rgba(255,255,255,.97); border-bottom: 1px solid #e5e7eb;
        backdrop-filter: blur(12px); font-family: Inter, Poppins, system-ui, sans-serif;
        box-shadow: 0 4px 24px rgba(15,23,42,.06);
      }
      #${CHROME_ID} .zp-chrome-brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
      #${CHROME_ID} .zp-chrome-logo {
        width: 34px; height: 34px; border-radius: 10px; display: grid; place-items: center;
        font-size: 13px; font-weight: 800; color: #fff;
        background: linear-gradient(135deg, ${accent}, color-mix(in srgb, ${accent} 65%, #1e1b4b));
      }
      #${CHROME_ID} .zp-chrome-title { font-size: 14px; font-weight: 700; color: #111827; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
      #${CHROME_ID} .zp-chrome-sub { font-size: 10px; color: #6b7280; text-transform: uppercase; letter-spacing: .06em; }
      #${CHROME_ID} .zp-chrome-actions { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
      #${CHROME_ID} .zp-chrome-btn {
        border: 1px solid #d1d5db; background: #fff; color: #111827;
        border-radius: 10px; padding: 8px 14px; font-size: 13px; font-weight: 600; cursor: pointer;
      }
      #${CHROME_ID} .zp-chrome-btn--primary {
        border: none; color: #fff;
        background: linear-gradient(135deg, ${accent}, color-mix(in srgb, ${accent} 70%, #473091));
      }
      #${CHROME_ID} .zp-chrome-user {
        display: flex; align-items: center; gap: 8px; font-size: 12px; font-weight: 600; color: #374151;
      }
      #${CHROME_ID} .zp-chrome-avatar {
        width: 30px; height: 30px; border-radius: 999px; display: grid; place-items: center;
        background: ${accent}; color: #fff; font-size: 12px; font-weight: 700;
      }
      .zp-overlay { position: fixed; inset: 0; z-index: 2147483000; background: rgba(15,23,42,.55); display: grid; place-items: center; padding: 20px; }
      .zp-modal, .zp-panel { background: #fff; border-radius: 18px; box-shadow: 0 24px 80px rgba(15,23,42,.28); color: #111827; font-family: Inter, Poppins, system-ui, sans-serif; }
      .zp-modal { width: min(100%, 440px); }
      .zp-panel { width: min(100%, 1180px); max-height: 92vh; overflow: hidden; display: grid; grid-template-columns: 220px 1fr; }
      .zp-modal__head, .zp-panel__head { padding: 22px 24px 12px; border-bottom: 1px solid #e5e7eb; display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; }
      .zp-modal__head h2, .zp-panel__head h2 { margin: 0; font-size: 22px; }
      .zp-modal__head p, .zp-panel__head p { margin: 6px 0 0; color: #6b7280; font-size: 13px; }
      .zp-close { border: none; background: #f3f4f6; width: 36px; height: 36px; border-radius: 10px; cursor: pointer; font-size: 18px; }
      .zp-modal__body, .zp-panel__body { padding: 20px 24px 24px; overflow: auto; }
      .zp-sidebar { background: #111827; color: #e5e7eb; padding: 18px 12px; display: flex; flex-direction: column; gap: 6px; }
      .zp-sidebar h3 { margin: 0 0 12px; padding: 0 10px; font-size: 11px; text-transform: uppercase; letter-spacing: .08em; color: #9ca3af; }
      .zp-nav-btn { border: none; background: transparent; color: #9ca3af; border-radius: 10px; padding: 10px 12px; text-align: left; font-size: 13px; cursor: pointer; }
      .zp-nav-btn.is-active, .zp-nav-btn:hover { background: rgba(255,255,255,.08); color: #fff; }
      .zp-main { display: flex; flex-direction: column; min-width: 0; }
      .zp-form { display: grid; gap: 14px; }
      .zp-form label { display: grid; gap: 6px; font-size: 12px; font-weight: 600; color: #374151; }
      .zp-form input, .zp-form select { border: 1px solid #d1d5db; border-radius: 10px; padding: 11px 12px; font-size: 14px; }
      .zp-btn { border: none; border-radius: 10px; padding: 12px 16px; font-size: 14px; font-weight: 700; cursor: pointer; }
      .zp-btn--primary { background: linear-gradient(135deg, ${accent}, color-mix(in srgb, ${accent} 70%, #473091)); color: #fff; }
      .zp-btn--ghost { background: #fff; border: 1px solid #d1d5db; color: #111827; }
      .zp-row { display: flex; justify-content: space-between; gap: 12px; align-items: center; flex-wrap: wrap; }
      .zp-link { border: none; background: transparent; color: ${accent}; font-weight: 600; cursor: pointer; }
      .zp-hint { margin-top: 12px; font-size: 12px; color: #6b7280; }
      .zp-error { color: #b91c1c; font-size: 12px; min-height: 18px; }
      .zp-kpis { display: grid; grid-template-columns: repeat(4,minmax(0,1fr)); gap: 12px; margin-bottom: 16px; }
      .zp-kpi { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 14px; padding: 14px; }
      .zp-kpi span { display: block; font-size: 11px; color: #6b7280; text-transform: uppercase; }
      .zp-kpi strong { display: block; margin-top: 6px; font-size: 24px; color: #111827; }
      .zp-table { width: 100%; border-collapse: collapse; font-size: 13px; }
      .zp-table th, .zp-table td { padding: 10px 8px; border-bottom: 1px solid #f3f4f6; text-align: left; }
      .zp-table th { font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: #6b7280; }
      .zp-badge { display: inline-block; padding: 4px 8px; border-radius: 999px; font-size: 11px; font-weight: 700; text-transform: capitalize; background: #ecfdf5; color: #047857; }
      .zp-badge.is-pending { background: #fffbeb; color: #b45309; }
      .zp-grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
      @media (max-width: 900px) {
        .zp-panel { grid-template-columns: 1fr; }
        .zp-sidebar { display: none; }
        .zp-kpis { grid-template-columns: repeat(2,minmax(0,1fr)); }
        .zp-grid-2 { grid-template-columns: 1fr; }
        #${CHROME_ID} .zp-chrome-sub { display: none; }
      }
    `;
    document.head.appendChild(style);
  }

  function injectAppChrome(config) {
    if (document.getElementById(CHROME_ID)) return;
    const initial = config.appName.charAt(0).toUpperCase();
    const chrome = document.createElement('header');
    chrome.id = CHROME_ID;
    chrome.setAttribute('role', 'banner');
    chrome.innerHTML = `
      <div class="zp-chrome-brand">
        <span class="zp-chrome-logo" aria-hidden="true">${escapeHtml(initial)}</span>
        <div>
          <div class="zp-chrome-title">${escapeHtml(config.appName)}</div>
          <div class="zp-chrome-sub">Business App</div>
        </div>
      </div>
      <div class="zp-chrome-actions" id="zp-chrome-actions">
        <button type="button" class="zp-chrome-btn" data-zp-action="login">Log in</button>
        <button type="button" class="zp-chrome-btn zp-chrome-btn--primary" data-zp-action="dashboard">Dashboard</button>
      </div>`;
    document.body.prepend(chrome);

    chrome.addEventListener('click', (event) => {
      const button = event.target.closest('[data-zp-action]');
      if (!button) return;
      const action = button.dataset.zpAction;
      if (action === 'login') requireAuth(false);
      if (action === 'dashboard') requireAuth(true);
      if (action === 'logout') {
        global.ZapporaPreviewRuntime.logout();
        refreshChrome();
      }
    });
  }

  function refreshChrome() {
    const actions = document.getElementById('zp-chrome-actions');
    if (!actions || !global.ZapporaPreviewRuntime) return;
    const session = global.ZapporaPreviewRuntime.getSession();
    if (!session.authenticated) {
      actions.innerHTML = `
        <button type="button" class="zp-chrome-btn" data-zp-action="login">Log in</button>
        <button type="button" class="zp-chrome-btn zp-chrome-btn--primary" data-zp-action="dashboard">Dashboard</button>`;
      return;
    }
    const user = session.user;
    actions.innerHTML = `
      <div class="zp-chrome-user">
        <span class="zp-chrome-avatar">${escapeHtml(user.name.charAt(0).toUpperCase())}</span>
        <span>${escapeHtml(user.name)} · ${escapeHtml(user.role)}</span>
      </div>
      <button type="button" class="zp-chrome-btn zp-chrome-btn--primary" data-zp-action="dashboard">Dashboard</button>
      <button type="button" class="zp-chrome-btn" data-zp-action="logout">Sign out</button>`;
  }

  function showLoginModal(onSuccess) {
    document.getElementById('zp-login-overlay')?.remove();
    const config = getConfig();
    const overlay = document.createElement('div');
    overlay.id = 'zp-login-overlay';
    overlay.className = 'zp-overlay';
    overlay.innerHTML = `
      <div class="zp-modal" role="dialog" aria-modal="true">
        <div class="zp-modal__head">
          <div>
            <h2>Sign in to ${escapeHtml(config.appName)}</h2>
            <p>Secure access for admins, staff, and customers.</p>
          </div>
          <button type="button" class="zp-close" data-zp-close>&times;</button>
        </div>
        <div class="zp-modal__body">
          <form class="zp-form" id="zp-login-form">
            <label>Email<input type="email" name="email" value="${escapeHtml(defaultAdminEmail(config))}" autocomplete="username" required /></label>
            <label>Password<input type="password" name="password" value="demo" autocomplete="current-password" required /></label>
            <div class="zp-row">
              <label><input type="checkbox" checked /> Remember me</label>
              <button type="button" class="zp-link" data-zp-forgot>Forgot password?</button>
            </div>
            <div class="zp-error" id="zp-login-error"></div>
            <button type="submit" class="zp-btn zp-btn--primary">Sign in</button>
          </form>
          <p class="zp-hint"><strong>Admin:</strong> admin@yourbusiness.in · <strong>Customer:</strong> any email · Password: <strong>demo</strong></p>
        </div>
      </div>`;

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay || e.target.closest('[data-zp-close]')) overlay.remove();
    });
    overlay.querySelector('[data-zp-forgot]')?.addEventListener('click', () => {
      overlay.querySelector('#zp-login-error').textContent = 'Password reset unlocks after production deployment.';
    });
    overlay.querySelector('#zp-login-form')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const form = e.target;
      const errorEl = overlay.querySelector('#zp-login-error');
      try {
        const auth = global.ZapporaPreviewRuntime.login(form.email.value.trim(), form.password.value);
        overlay.remove();
        refreshChrome();
        onSuccess?.(auth.user);
      } catch (error) {
        errorEl.textContent = error.message || 'Sign in failed.';
      }
    });
    document.body.appendChild(overlay);
  }

  function renderAdminView(view, state, user) {
    if (view === 'bookings') {
      const bookings = global.ZapporaPreviewRuntime.listBookings();
      return `
        <h2 style="margin:0 0 16px">Bookings</h2>
        <table class="zp-table"><thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Amount</th><th>Status</th></tr></thead>
        <tbody>${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${formatCurrency(b.amount, state.business.currency)}</td><td><span class="zp-badge${b.status === 'pending' ? ' is-pending' : ''}">${escapeHtml(b.status)}</span></td></tr>`).join('')}</tbody></table>`;
    }
    if (view === 'customers') {
      return `
        <h2 style="margin:0 0 16px">Customers</h2>
        <table class="zp-table"><thead><tr><th>Name</th><th>Phone</th></tr></thead>
        <tbody>${(state.customers || []).map((c) => `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.phone)}</td></tr>`).join('')}</tbody></table>`;
    }
    if (view === 'plans') {
      const plans = global.ZapporaPreviewRuntime.listPlans();
      return `
        <h2 style="margin:0 0 16px">Plans &amp; billing</h2>
        <div class="zp-grid-2">${plans.map((p) => `<div class="zp-kpi"><span>${escapeHtml(p.name)}</span><strong>${formatCurrency(p.price, state.business.currency)}</strong><small>/month</small></div>`).join('')}</div>`;
    }
    const dash = global.ZapporaPreviewRuntime.getDashboard();
    const bookings = global.ZapporaPreviewRuntime.listBookings().slice(0, 6);
    return `
      <h2 style="margin:0 0 16px">Overview</h2>
      <div class="zp-kpis">
        <div class="zp-kpi"><span>Today</span><strong>${dash.todayBookings}</strong></div>
        <div class="zp-kpi"><span>Pending</span><strong>${dash.pendingBookings}</strong></div>
        <div class="zp-kpi"><span>Customers</span><strong>${dash.activeCustomers}</strong></div>
        <div class="zp-kpi"><span>Revenue</span><strong>${formatCurrency(dash.monthlyRevenue, state.business.currency)}</strong></div>
      </div>
      <h3>Recent bookings</h3>
      <table class="zp-table"><thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Status</th></tr></thead>
      <tbody>${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td><span class="zp-badge">${escapeHtml(b.status)}</span></td></tr>`).join('')}</tbody></table>
      <p class="zp-hint">Signed in as ${escapeHtml(user.name)} (${escapeHtml(user.role)}).</p>`;
  }

  function renderCustomerView(state, user) {
    const bookings = global.ZapporaPreviewRuntime.listBookings();
    const services = global.ZapporaPreviewRuntime.listServices();
    return `
      <h2 style="margin:0 0 16px">My account</h2>
      <p class="zp-hint">Welcome back, ${escapeHtml(user.name)}. Manage your bookings at ${escapeHtml(state.business.name)}.</p>
      <table class="zp-table"><thead><tr><th>Service</th><th>When</th><th>Status</th></tr></thead>
      <tbody>${bookings.slice(0, 6).map((b) => `<tr><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td><span class="zp-badge">${escapeHtml(b.status)}</span></td></tr>`).join('') || `<tr><td colspan="3">No bookings yet.</td></tr>`}</tbody></table>
      <p class="zp-hint" style="margin-top:16px">Book: ${services.map((s) => escapeHtml(s.name)).join(' · ')}</p>`;
  }

  function showDashboardPanel(user, initialView) {
    document.getElementById('zp-dashboard-overlay')?.remove();
    const state = global.ZapporaPreviewRuntime.loadState();
    const isAdmin = ['owner', 'admin', 'staff'].includes(user.role);
    let activeView = initialView || 'overview';

    const overlay = document.createElement('div');
    overlay.id = 'zp-dashboard-overlay';
    overlay.className = 'zp-overlay';
    overlay.innerHTML = `
      <div class="zp-panel" role="dialog" aria-modal="true">
        <aside class="zp-sidebar" id="zp-dash-sidebar">
          <h3>${isAdmin ? 'Admin' : 'Account'}</h3>
          ${isAdmin ? `
            <button type="button" class="zp-nav-btn is-active" data-zp-view="overview">Overview</button>
            <button type="button" class="zp-nav-btn" data-zp-view="bookings">Bookings</button>
            <button type="button" class="zp-nav-btn" data-zp-view="customers">Customers</button>
            <button type="button" class="zp-nav-btn" data-zp-view="plans">Plans</button>` : `
            <button type="button" class="zp-nav-btn is-active" data-zp-view="account">My bookings</button>`}
        </aside>
        <div class="zp-main">
          <div class="zp-panel__head">
            <div>
              <h2>${escapeHtml(state.business.name)}</h2>
              <p>${isAdmin ? 'Operations dashboard' : 'Customer portal'} · Preview mode</p>
            </div>
            <div class="zp-row">
              <button type="button" class="zp-btn zp-btn--ghost" data-zp-logout>Sign out</button>
              <button type="button" class="zp-close" data-zp-close>&times;</button>
            </div>
          </div>
          <div class="zp-panel__body" id="zp-dashboard-body"></div>
        </div>
      </div>`;

    const body = overlay.querySelector('#zp-dashboard-body');
    const render = () => {
      body.innerHTML = isAdmin ? renderAdminView(activeView, state, user) : renderCustomerView(state, user);
    };
    render();

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay || e.target.closest('[data-zp-close]')) overlay.remove();
      const nav = e.target.closest('[data-zp-view]');
      if (nav) {
        activeView = nav.dataset.zpView;
        overlay.querySelectorAll('.zp-nav-btn').forEach((btn) => btn.classList.toggle('is-active', btn === nav));
        render();
      }
      if (e.target.closest('[data-zp-logout]')) {
        global.ZapporaPreviewRuntime.logout();
        refreshChrome();
        overlay.remove();
      }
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

  function wireCtaButtons() {
    const pattern = /join now|free trial|book now|book appointment|get started|sign up|register/i;
    document.querySelectorAll('a, button').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.closest(`#${CHROME_ID}`)) return;
      const text = (el.textContent || '').trim();
      if (!pattern.test(text)) return;
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        requireAuth(true);
      }, true);
    });
  }

  function wireExistingAuthButtons() {
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.closest(`#${CHROME_ID}`)) return;
      const text = `${el.textContent || ''} ${el.getAttribute('href') || ''}`.toLowerCase();
      if (!/login|sign[\s-]?in|dashboard|account|portal|admin/.test(text)) return;
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        requireAuth(/dashboard|admin|portal|account/.test(text));
      }, true);
    });
  }

  function boot() {
    if (!global.ZapporaPreviewRuntime || !global.ZapporaPreviewMockData) {
      console.warn('[ZapporaPreview] Runtime not loaded — preview served without proxy injection.');
      return;
    }
    const config = getConfig();
    global.__ZAPPORA_PREVIEW_CONFIG__ = { ...config, ...(global.__ZAPPORA_PREVIEW_CONFIG__ || {}) };
    seedConfig(config);
    injectStyles(config.color);
    injectAppChrome(config);
    global.ZapporaPreviewRuntime.loadState();
    refreshChrome();
    wireExistingAuthButtons();
    wireCtaButtons();

    const observer = new MutationObserver(() => {
      wireExistingAuthButtons();
      wireCtaButtons();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });

    global.addEventListener('zappora-preview-runtime', refreshChrome);
    global.parent?.postMessage({
      protocol: global.ZapporaPreviewRuntime.PROTOCOL,
      type: 'bridge.ready',
      version: BRIDGE_VERSION,
    }, '*');
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})(typeof window !== 'undefined' ? window : globalThis);
