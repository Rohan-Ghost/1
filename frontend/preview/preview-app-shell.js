/**
 * Industry-standard App Dashboard shell for preview mode.
 * Full login gate, sidebar navigation, and admin layouts.
 */
(function (global) {
  'use strict';

  const NAV_ITEMS = [
    { id: 'dashboard', label: 'Dashboard', icon: '▦' },
    { id: 'bookings', label: 'Bookings', icon: '📅' },
    { id: 'plans', label: 'Plans & Billing', icon: '💳' },
    { id: 'customers', label: 'Customers', icon: '👥' },
    { id: 'settings', label: 'Settings', icon: '⚙' },
  ];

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
      return new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch {
      return value;
    }
  }

  function slugify(name) {
    return String(name || 'mybusiness')
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '')
      .slice(0, 12) || 'mybusiness';
  }

  function defaultAdminEmail(businessName) {
    return `admin@${slugify(businessName)}.in`;
  }

  function statusBadge(status) {
    const map = {
      confirmed: 'is-success',
      pending: 'is-warning',
      cancelled: 'is-muted',
    };
    return map[status] || 'is-muted';
  }

  class PreviewAppShell {
    constructor(root) {
      this.root = root;
      this.runtime = global.ZapporaPreviewRuntime;
      this.activeView = 'dashboard';
      this.renderShell();
      this.bindEvents();
      this.refresh();
    }

    renderShell() {
      this.root.innerHTML = `<div class="app-shell" id="app-shell-root"></div>`;
      this.shellEl = this.root.querySelector('#app-shell-root');
    }

    bindEvents() {
      this.root.addEventListener('click', (event) => this.handleClick(event));
      this.root.addEventListener('submit', (event) => this.handleSubmit(event));
      global.addEventListener('zappora-preview-runtime', () => this.refresh());
    }

    notify(message, type) {
      const el = this.shellEl?.querySelector('#app-shell-toast');
      if (!el) return;
      el.hidden = !message;
      el.textContent = message;
      el.className = `app-shell__toast is-${type || 'info'}`;
      if (message) {
        clearTimeout(this._toastTimer);
        this._toastTimer = setTimeout(() => {
          el.hidden = true;
        }, 4000);
      }
    }

    setView(view) {
      const session = this.runtime.getSession();
      if (!session.authenticated && view !== 'login') {
        this.activeView = 'login';
      } else {
        this.activeView = view;
      }
      this.refresh();
    }

    refresh() {
      const session = this.runtime.getSession();
      const state = this.runtime.loadState();
      this.applyBrandColor(state.business?.color);

      if (!session.authenticated) {
        this.shellEl.innerHTML = this.renderLoginPage(state);
        return;
      }

      this.shellEl.innerHTML = this.renderAppLayout(session, state);
      const main = this.shellEl.querySelector('#app-shell-main');
      if (!main) return;

      if (this.activeView === 'dashboard') main.innerHTML = this.renderDashboard(state);
      else if (this.activeView === 'bookings') main.innerHTML = this.renderBookings(state);
      else if (this.activeView === 'plans') main.innerHTML = this.renderPlans(state);
      else if (this.activeView === 'customers') main.innerHTML = this.renderCustomers(state);
      else if (this.activeView === 'settings') main.innerHTML = this.renderSettings(state);
      else main.innerHTML = this.renderDashboard(state);
    }

    applyBrandColor(color) {
      if (color) this.root.style.setProperty('--preview-accent', color);
    }

    renderLoginPage(state) {
      const business = state.business?.name || 'Your Business';
      const email = defaultAdminEmail(business);
      const initial = business.charAt(0).toUpperCase();

      return `
        <div class="app-shell__login">
          <div class="app-shell__login-card">
            <div class="app-shell__login-brand">
              <span class="app-shell__login-logo" aria-hidden="true">${escapeHtml(initial)}</span>
              <div>
                <h1>${escapeHtml(business)}</h1>
                <p>Sign in to your business dashboard</p>
              </div>
            </div>
            <div class="app-shell__login-tabs">
              <button type="button" class="is-active" disabled>Sign in</button>
              <button type="button" data-action="demo-signup">Create account</button>
            </div>
            <div class="app-shell__toast" id="app-shell-toast" hidden></div>
            <form class="app-shell__login-form" data-form="login">
              <label>
                <span>Work email</span>
                <input type="email" name="email" value="${escapeHtml(email)}" autocomplete="username" required />
              </label>
              <label>
                <span>Password</span>
                <input type="password" name="password" value="demo" autocomplete="current-password" required />
              </label>
              <div class="app-shell__login-row">
                <label class="app-shell__checkbox">
                  <input type="checkbox" name="remember" checked />
                  <span>Remember me</span>
                </label>
                <button type="button" class="app-shell__link" data-action="forgot-password">Forgot password?</button>
              </div>
              <button type="submit" class="app-shell__btn app-shell__btn--primary app-shell__btn--block">Sign in</button>
            </form>
            <p class="app-shell__login-hint">Preview mode: use password <strong>demo</strong> with any work email.</p>
          </div>
        </div>`;
    }

    renderAppLayout(session, state) {
      const business = state.business?.name || 'Dashboard';
      const initial = business.charAt(0).toUpperCase();

      return `
        <div class="app-shell__layout">
          <aside class="app-shell__sidebar">
            <div class="app-shell__sidebar-brand">
              <span class="app-shell__sidebar-logo">${escapeHtml(initial)}</span>
              <div>
                <strong>${escapeHtml(business)}</strong>
                <small>${escapeHtml(state.business?.category || 'Business')}</small>
              </div>
            </div>
            <nav class="app-shell__sidebar-nav">
              ${NAV_ITEMS.map((item) => `
                <button type="button" class="app-shell__nav-item${this.activeView === item.id ? ' is-active' : ''}" data-view="${item.id}">
                  <span aria-hidden="true">${item.icon}</span>
                  ${escapeHtml(item.label)}
                </button>`).join('')}
            </nav>
            <div class="app-shell__sidebar-foot">
              <span class="app-shell__preview-pill">Preview data</span>
              <button type="button" class="app-shell__btn app-shell__btn--primary app-shell__btn--block app-shell__go-live" data-action="go-live">Go live with Zappora</button>
            </div>
          </aside>
          <div class="app-shell__main-wrap">
            <header class="app-shell__topbar">
              <div>
                <p class="app-shell__topbar-eyebrow">Admin</p>
                <h2>${escapeHtml(NAV_ITEMS.find((i) => i.id === this.activeView)?.label || 'Dashboard')}</h2>
              </div>
              <div class="app-shell__topbar-actions">
                <button type="button" class="app-shell__icon-btn" title="Notifications" data-action="notifications">🔔</button>
                <div class="app-shell__user-menu">
                  <button type="button" class="app-shell__user-btn" data-action="toggle-user-menu">
                    <span class="app-shell__avatar">${escapeHtml(session.user.name.charAt(0).toUpperCase())}</span>
                    <span>${escapeHtml(session.user.name)}</span>
                  </button>
                  <div class="app-shell__user-dropdown" id="app-shell-user-dropdown" hidden>
                    <p>${escapeHtml(session.user.email)}</p>
                    <small>${escapeHtml(session.user.role)}</small>
                    <button type="button" data-action="logout">Sign out</button>
                  </div>
                </div>
              </div>
            </header>
            <div class="app-shell__toast" id="app-shell-toast" hidden></div>
            <main class="app-shell__main" id="app-shell-main"></main>
          </div>
        </div>`;
    }

    renderDashboard(state) {
      const dash = this.runtime.getDashboard();
      const bookings = this.runtime.listBookings().slice(0, 5);

      return `
        <section class="app-shell__page">
          <div class="app-shell__kpi-grid">
            <article class="app-shell__kpi"><span>Today's bookings</span><strong>${dash.todayBookings}</strong></article>
            <article class="app-shell__kpi"><span>Pending approval</span><strong>${dash.pendingBookings}</strong></article>
            <article class="app-shell__kpi"><span>Active customers</span><strong>${dash.activeCustomers}</strong></article>
            <article class="app-shell__kpi"><span>Monthly revenue</span><strong>${formatCurrency(dash.monthlyRevenue, state.business.currency)}</strong></article>
          </div>
          <div class="app-shell__grid-2">
            <div class="app-shell__panel">
              <div class="app-shell__panel-head">
                <h3>Recent bookings</h3>
                <button type="button" class="app-shell__link" data-view="bookings">View all</button>
              </div>
              <div class="app-shell__table-wrap">
                <table class="app-shell__table">
                  <thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Status</th></tr></thead>
                  <tbody>
                    ${bookings.map((b) => `
                      <tr>
                        <td>${escapeHtml(b.customer)}</td>
                        <td>${escapeHtml(b.serviceName)}</td>
                        <td>${formatDate(b.start)}</td>
                        <td><span class="app-shell__badge ${statusBadge(b.status)}">${escapeHtml(b.status)}</span></td>
                      </tr>`).join('') || '<tr><td colspan="4">No bookings yet.</td></tr>'}
                  </tbody>
                </table>
              </div>
            </div>
            <div class="app-shell__panel">
              <div class="app-shell__panel-head"><h3>Quick actions</h3></div>
              <div class="app-shell__quick-actions">
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="bookings">+ New booking</button>
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="customers">View customers</button>
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="plans">Manage plans</button>
              </div>
              ${state.subscription ? `
                <div class="app-shell__subscription-card">
                  <p>Current plan</p>
                  <strong>${escapeHtml(state.subscription.planName)}</strong>
                  <span>${formatCurrency(state.subscription.price, state.business.currency)}/month</span>
                </div>` : '<p class="app-shell__muted">No subscription selected yet. Choose a plan in Plans & Billing.</p>'}
            </div>
          </div>
        </section>`;
    }

    renderBookings(state) {
      const bookings = this.runtime.listBookings();
      const services = this.runtime.listServices();
      const staff = this.runtime.listStaff();
      const defaultStart = new Date(Date.now() + 86400000);
      defaultStart.setMinutes(0, 0, 0);
      const defaultLocal = new Date(defaultStart.getTime() - defaultStart.getTimezoneOffset() * 60000).toISOString().slice(0, 16);

      return `
        <section class="app-shell__page app-shell__grid-2">
          <div class="app-shell__panel">
            <div class="app-shell__panel-head"><h3>Schedule new booking</h3></div>
            <form class="app-shell__form" data-form="booking">
              <label><span>Customer name</span><input name="customerName" required placeholder="Full name" /></label>
              <label><span>Service</span>
                <select name="serviceId" required>
                  ${services.map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)} — ${formatCurrency(s.price, state.business.currency)}</option>`).join('')}
                </select>
              </label>
              <label><span>Assign staff</span>
                <select name="staffId">${staff.map((s) => `<option value="${escapeHtml(s.id)}">${escapeHtml(s.name)}</option>`).join('')}</select>
              </label>
              <label><span>Date & time</span><input type="datetime-local" name="start" value="${defaultLocal}" required /></label>
              <button type="submit" class="app-shell__btn app-shell__btn--primary">Confirm booking</button>
            </form>
          </div>
          <div class="app-shell__panel">
            <div class="app-shell__panel-head"><h3>All bookings</h3></div>
            <div class="app-shell__table-wrap">
              <table class="app-shell__table">
                <thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Amount</th><th>Status</th></tr></thead>
                <tbody>
                  ${bookings.map((b) => `
                    <tr>
                      <td>${escapeHtml(b.customer)}</td>
                      <td>${escapeHtml(b.serviceName)}</td>
                      <td>${formatDate(b.start)}</td>
                      <td>${formatCurrency(b.amount, state.business.currency)}</td>
                      <td><span class="app-shell__badge ${statusBadge(b.status)}">${escapeHtml(b.status)}</span></td>
                    </tr>`).join('') || '<tr><td colspan="5">No bookings scheduled.</td></tr>'}
                </tbody>
              </table>
            </div>
          </div>
        </section>`;
    }

    renderPlans(state) {
      const plans = this.runtime.listPlans();
      return `
        <section class="app-shell__page">
          <p class="app-shell__muted app-shell__page-intro">Choose the plan your customers will subscribe to. Payments are simulated in preview mode.</p>
          <div class="app-shell__plans-grid">
            ${plans.map((plan) => `
              <article class="app-shell__plan-card${plan.popular ? ' is-popular' : ''}${state.subscription?.planId === plan.id ? ' is-current' : ''}">
                ${plan.popular ? '<span class="app-shell__plan-badge">Most popular</span>' : ''}
                <h3>${escapeHtml(plan.name)}</h3>
                <p class="app-shell__plan-price">${formatCurrency(plan.price, state.business.currency)}<span>/month</span></p>
                <ul>${plan.features.map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>
                <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="select-plan" data-plan-id="${escapeHtml(plan.id)}">
                  ${state.subscription?.planId === plan.id ? 'Current plan' : 'Subscribe'}
                </button>
              </article>`).join('')}
          </div>
        </section>`;
    }

    renderCustomers(state) {
      const customers = state.customers || [];
      return `
        <section class="app-shell__page">
          <div class="app-shell__panel">
            <div class="app-shell__panel-head"><h3>Customer directory</h3></div>
            <div class="app-shell__table-wrap">
              <table class="app-shell__table">
                <thead><tr><th>Name</th><th>Phone</th><th>ID</th></tr></thead>
                <tbody>
                  ${customers.map((c) => `
                    <tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.phone)}</td><td>${escapeHtml(c.id)}</td></tr>`).join('') || '<tr><td colspan="3">No customers yet.</td></tr>'}
                </tbody>
              </table>
            </div>
          </div>
        </section>`;
    }

    renderSettings(state) {
      return `
        <section class="app-shell__page">
          <div class="app-shell__panel app-shell__settings">
            <h3>Business profile</h3>
            <dl>
              <div><dt>Business name</dt><dd>${escapeHtml(state.business.name)}</dd></div>
              <div><dt>Category</dt><dd>${escapeHtml(state.business.category)}</dd></div>
              <div><dt>Timezone</dt><dd>${escapeHtml(state.business.timezone)}</dd></div>
              <div><dt>Currency</dt><dd>${escapeHtml(state.business.currency)}</dd></div>
            </dl>
            <p class="app-shell__muted">These settings will sync to production after you go live with Zappora.</p>
          </div>
        </section>`;
    }

    handleSubmit(event) {
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;

      if (form.dataset.form === 'login') {
        event.preventDefault();
        try {
          this.runtime.login(form.email.value.trim(), form.password.value);
          this.notify('Welcome back. Dashboard loaded.', 'success');
          this.activeView = 'dashboard';
          this.refresh();
        } catch (error) {
          this.notify(error.message || 'Sign in failed.', 'error');
        }
        return;
      }

      if (form.dataset.form === 'booking') {
        event.preventDefault();
        const startLocal = form.start.value;
        this.runtime.createBooking({
          customerName: form.customerName.value.trim(),
          serviceId: form.serviceId.value,
          staffId: form.staffId.value,
          start: startLocal ? new Date(startLocal).toISOString() : undefined,
        });
        this.notify('Booking confirmed.', 'success');
        this.refresh();
      }
    }

    handleClick(event) {
      const viewBtn = event.target.closest('[data-view]');
      if (viewBtn && !viewBtn.dataset.action) {
        this.setView(viewBtn.dataset.view);
        return;
      }

      const button = event.target.closest('[data-action]');
      if (!button) return;

      const action = button.dataset.action;
      if (action === 'logout') {
        this.runtime.logout();
        this.activeView = 'login';
        this.refresh();
        return;
      }
      if (action === 'toggle-user-menu') {
        const menu = this.shellEl.querySelector('#app-shell-user-dropdown');
        if (menu) menu.hidden = !menu.hidden;
        return;
      }
      if (action === 'forgot-password' || action === 'demo-signup') {
        this.notify('Preview mode — use password "demo" to sign in.', 'info');
        return;
      }
      if (action === 'notifications') {
        this.notify('No new notifications in preview mode.', 'info');
        return;
      }
      if (action === 'select-plan') {
        this.runtime.selectPlan(button.dataset.planId);
        this.runtime.mockPayment({});
        this.notify('Plan activated with demo payment.', 'success');
        this.refresh();
        return;
      }
      if (action === 'go-live') {
        if (typeof global.deployPreview === 'function') {
          global.deployPreview();
        } else {
          global.location.href = 'deploy/deploy.html?from=preview&intent=checkout';
        }
      }
    }

    show() {
      this.root.hidden = false;
      this.refresh();
    }

    hide() {
      this.root.hidden = true;
    }
  }

  function mount(selector) {
    const root = document.querySelector(selector);
    if (!root) return null;
    return new PreviewAppShell(root);
  }

  global.ZapporaPreviewAppShell = { mount, PreviewAppShell };
})(typeof window !== 'undefined' ? window : globalThis);
