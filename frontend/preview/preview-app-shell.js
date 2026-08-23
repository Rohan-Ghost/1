/**
 * Zappora Preview App Shell — Layer 2 hybrid UI (purplezary-grade).
 * Full-screen login, admin dashboard, multi-step booking + UPI, domain packs.
 */
(function (global) {
  'use strict';

  const SHELL_VERSION = '4.3.0';
  const UPI_APPS = [
    { id: 'gpay', label: 'Google Pay' },
    { id: 'phonepe', label: 'PhonePe' },
    { id: 'paytm', label: 'Paytm' },
  ];

  let activeInstance = null;
  let runtimeListenerInstalled = false;

  function onRuntimeEvent(event) {
    if (!activeInstance || activeInstance._suppressRuntimeRefresh) return;
    if (event?.detail?.type === 'auth.login') return;
    activeInstance.refresh();
  }

  function installRuntimeListener() {
    if (runtimeListenerInstalled) return;
    runtimeListenerInstalled = true;
    global.addEventListener('zappora-preview-runtime', onRuntimeEvent);
  }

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
    return String(name || 'mybusiness').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 12) || 'mybusiness';
  }

  function defaultAdminEmail(businessName) {
    return `admin@${slugify(businessName)}.in`;
  }

  function statusBadge(status) {
    return { confirmed: 'is-success', pending: 'is-warning', cancelled: 'is-muted' }[status] || 'is-muted';
  }

  function getPack(state) {
    const name = state.business?.name || '';
    return global.ZapporaPreviewDomainPacks?.resolve(state.business?.category, name) || {
      bookingSingular: 'Booking',
      bookingPlural: 'Bookings',
      bookCta: 'Book now',
      adminEyebrow: 'Admin',
      kpis: { today: "Today's bookings", pending: 'Pending', customers: 'Customers', revenue: 'Revenue' },
      paymentNote: 'Pay via UPI to confirm.',
    };
  }

  function getNav(pack, role) {
    return global.ZapporaPreviewDomainPacks?.navForRole(pack, role) || pack.nav || [];
  }

  class PreviewAppShell {
    constructor(root, options) {
      this.root = root;
      this.options = options || {};
      this.runtime = global.ZapporaPreviewRuntime;
      this.activeView = options.initialView || 'dashboard';
      this.wizardStep = 0;
      this.wizardDraft = {};
      this.loginError = '';
      this._bound = false;
      this._suppressRuntimeRefresh = false;
      this.renderShell();
      this.bindEvents();
      this.refresh();
      activeInstance = this;
    }

    destroy() {
      this.unbindEvents();
      if (activeInstance === this) activeInstance = null;
    }

    unbindEvents() {
      if (!this._bound || !this.root) return;
      this.root.removeEventListener('click', this._onClick, true);
      this.root.removeEventListener('submit', this._onSubmit, true);
      this.root.removeEventListener('change', this._onChange);
      this._bound = false;
    }

    renderShell() {
      this.root.innerHTML = '<div class="app-shell" id="app-shell-root"></div>';
      this.shellEl = this.root.querySelector('#app-shell-root');
    }

    bindEvents() {
      if (this._bound) return;
      this._bound = true;
      this._onClick = (e) => this.handleClick(e);
      this._onSubmit = (e) => this.handleSubmit(e);
      this._onChange = (e) => this.handleChange(e);
      this.root.addEventListener('click', this._onClick, true);
      this.root.addEventListener('submit', this._onSubmit, true);
      this.root.addEventListener('change', this._onChange);
      installRuntimeListener();
    }

    notify(message, type) {
      const el = this.shellEl?.querySelector('#app-shell-toast');
      if (!el) return;
      el.hidden = !message;
      el.textContent = message;
      el.className = `app-shell__toast is-${type || 'info'}`;
      if (message) {
        clearTimeout(this._toastTimer);
        this._toastTimer = setTimeout(() => { el.hidden = true; }, 4000);
      }
    }

    setView(view) {
      const session = this.runtime.getSession();
      if (!session.authenticated && view !== 'login' && view !== 'booking-wizard') {
        this.activeView = 'login';
      } else {
        this.activeView = view;
      }
      if (view === 'booking-wizard') {
        this.wizardStep = 0;
        this.wizardDraft = {};
      }
      this.refresh();
    }

    refresh() {
      const session = this.runtime.getSession();
      const state = this.runtime.loadState();
      this.pack = getPack(state);
      this.applyBrandColor(state.business?.color);

      if (!session.authenticated && this.activeView !== 'booking-wizard') {
        this.shellEl.innerHTML = this.renderLoginPage(state);
        this.ensureLoginDefaults();
        return;
      }

      if (this.activeView === 'booking-wizard') {
        this.shellEl.innerHTML = this.renderBookingWizardLayout(session, state);
        const main = this.shellEl.querySelector('#app-shell-main');
        if (main) main.innerHTML = this.renderWizardStep(state);
        return;
      }

      this.shellEl.innerHTML = this.renderAppLayout(session, state);
      const main = this.shellEl.querySelector('#app-shell-main');
      if (!main) return;

      const views = {
        dashboard: () => this.renderDashboard(state),
        bookings: () => this.renderBookings(state),
        services: () => this.renderServices(state),
        customers: () => this.renderCustomers(state),
        plans: () => this.renderPlans(state),
        settings: () => this.renderSettings(state),
      };
      main.innerHTML = (views[this.activeView] || views.dashboard)();
    }

    applyBrandColor(color) {
      const accent = color || this.options.accent || '#7c3aed';
      this.root.style.setProperty('--preview-accent', accent);
      if (this.shellEl) this.shellEl.style.setProperty('--preview-accent', accent);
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
                <p>Sign in to your ${escapeHtml(this.pack.adminEyebrow.toLowerCase())}</p>
              </div>
            </div>
            <div class="app-shell__login-tabs">
              <button type="button" class="is-active" disabled>Sign in</button>
              <button type="button" data-action="demo-signup">Create account</button>
            </div>
            <div class="app-shell__toast" id="app-shell-toast" hidden></div>
            ${this.loginError ? `<p class="app-shell__login-error" role="alert">${escapeHtml(this.loginError)}</p>` : ''}
            <form class="app-shell__login-form" data-form="login" novalidate>
              <label><span>Work email</span><input type="email" name="email" value="${escapeHtml(email)}" autocomplete="username" required /></label>
              <label><span>Password</span><input type="text" name="password" value="demo" autocomplete="current-password" required /></label>
              <div class="app-shell__login-row">
                <label class="app-shell__checkbox"><input type="checkbox" name="remember" checked /><span>Remember me</span></label>
                <button type="button" class="app-shell__link" data-action="forgot-password">Forgot password?</button>
              </div>
              <button type="submit" class="app-shell__btn app-shell__btn--primary app-shell__btn--block" data-action="login-submit">Sign in</button>
              <button type="button" class="app-shell__btn app-shell__btn--secondary app-shell__btn--block" data-action="demo-login">Continue with demo account</button>
            </form>
            <p class="app-shell__login-hint">Preview: password <strong>demo</strong> · Admin <strong>${escapeHtml(email)}</strong></p>
          </div>
        </div>`;
    }

    renderAppLayout(session, state) {
      const business = state.business?.name || 'Dashboard';
      const initial = business.charAt(0).toUpperCase();
      const isAdmin = ['owner', 'admin', 'staff'].includes(session.user.role);
      const nav = getNav(this.pack, session.user.role);
      const eyebrow = isAdmin ? this.pack.adminEyebrow : 'My account';

      return `
        <div class="app-shell__layout">
          <aside class="app-shell__sidebar">
            <div class="app-shell__sidebar-brand">
              <span class="app-shell__sidebar-logo">${escapeHtml(initial)}</span>
              <div><strong>${escapeHtml(business)}</strong><small>${escapeHtml(state.business?.category || '')}</small></div>
            </div>
            <nav class="app-shell__sidebar-nav">
              ${nav.map((item) => `
                <button type="button" class="app-shell__nav-item${this.activeView === item.id ? ' is-active' : ''}" data-view="${item.id}">
                  <span aria-hidden="true">${item.icon}</span>${escapeHtml(item.label)}
                </button>`).join('')}
            </nav>
            <div class="app-shell__sidebar-foot">
              <span class="app-shell__preview-pill">Preview · ${escapeHtml(this.pack.id || 'hybrid')}</span>
              <button type="button" class="app-shell__btn app-shell__btn--primary app-shell__btn--block" data-action="book-wizard">${escapeHtml(this.pack.bookCta)}</button>
            </div>
          </aside>
          <div class="app-shell__main-wrap">
            <header class="app-shell__topbar">
              <div><p class="app-shell__topbar-eyebrow">${escapeHtml(eyebrow)}</p><h2>${escapeHtml(nav.find((i) => i.id === this.activeView)?.label || 'Dashboard')}</h2></div>
              <div class="app-shell__topbar-actions">
                <button type="button" class="app-shell__icon-btn" title="Notifications" data-action="notifications">🔔</button>
                <div class="app-shell__user-menu">
                  <button type="button" class="app-shell__user-btn" data-action="toggle-user-menu">
                    <span class="app-shell__avatar">${escapeHtml(session.user.name.charAt(0).toUpperCase())}</span>
                    <span>${escapeHtml(session.user.name)}</span>
                  </button>
                  <div class="app-shell__user-dropdown" id="app-shell-user-dropdown" hidden>
                    <p>${escapeHtml(session.user.email)}</p><small>${escapeHtml(session.user.role)}</small>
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

    renderBookingWizardLayout(session, state) {
      const business = state.business?.name || 'Book';
      return `
        <div class="app-shell__main-wrap" style="height:100%">
          <header class="app-shell__topbar">
            <div><p class="app-shell__topbar-eyebrow">${escapeHtml(business)}</p><h2>${escapeHtml(this.pack.bookCta)}</h2></div>
            <button type="button" class="app-shell__btn app-shell__btn--ghost" data-action="close-wizard">← Back to site</button>
          </header>
          <div class="app-shell__toast" id="app-shell-toast" hidden></div>
          <main class="app-shell__main" id="app-shell-main"></main>
        </div>`;
    }

    renderDashboard(state) {
      const dash = this.runtime.getDashboard();
      const bookings = this.runtime.listBookings().slice(0, 6);
      const kpis = this.pack.kpis;

      return `
        <section class="app-shell__page">
          <div class="app-shell__kpi-grid">
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.today)}</span><strong>${dash.todayBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.pending)}</span><strong>${dash.pendingBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.customers)}</span><strong>${dash.activeCustomers}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.revenue)}</span><strong>${formatCurrency(dash.monthlyRevenue, state.business.currency)}</strong></article>
          </div>
          <div class="app-shell__grid-2">
            <div class="app-shell__panel">
              <div class="app-shell__panel-head"><h3>Recent ${escapeHtml(this.pack.bookingPlural.toLowerCase())}</h3><button type="button" class="app-shell__link" data-view="bookings">View all</button></div>
              <div class="app-shell__table-wrap">
                <table class="app-shell__table">
                  <thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Status</th></tr></thead>
                  <tbody>${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td><span class="app-shell__badge ${statusBadge(b.status)}">${escapeHtml(b.status)}</span></td></tr>`).join('') || `<tr><td colspan="4">No ${escapeHtml(this.pack.bookingPlural.toLowerCase())} yet.</td></tr>`}</tbody>
                </table>
              </div>
            </div>
            <div class="app-shell__panel">
              <div class="app-shell__panel-head"><h3>Quick actions</h3></div>
              <div class="app-shell__quick-actions">
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-action="book-wizard">+ ${escapeHtml(this.pack.bookCta)}</button>
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="customers">View ${escapeHtml(this.pack.customerSingular || 'customer')}s</button>
                <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="plans">Manage plans</button>
              </div>
            </div>
          </div>
        </section>`;
    }

    renderBookings(state) {
      const bookings = this.runtime.listBookings();
      return `
        <section class="app-shell__page">
          <div class="app-shell__panel">
            <div class="app-shell__panel-head">
              <h3>All ${escapeHtml(this.pack.bookingPlural.toLowerCase())}</h3>
              <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard">+ New</button>
            </div>
            <div class="app-shell__table-wrap">
              <table class="app-shell__table">
                <thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Amount</th><th>Payment</th><th>Status</th></tr></thead>
                <tbody>${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${formatCurrency(b.amount, state.business.currency)}</td><td>${escapeHtml(b.paymentStatus || '—')}</td><td><span class="app-shell__badge ${statusBadge(b.status)}">${escapeHtml(b.status)}</span></td></tr>`).join('') || '<tr><td colspan="6">None scheduled.</td></tr>'}</tbody>
              </table>
            </div>
          </div>
        </section>`;
    }

    renderServices(state) {
      const services = this.runtime.listServices();
      return `
        <section class="app-shell__page">
          <div class="app-shell__service-grid">
            ${services.map((s) => `
              <article class="app-shell__service-card${s.popular ? ' is-popular' : ''}">
                <h4>${escapeHtml(s.name)}</h4>
                <p>${s.durationMin} min · ${formatCurrency(s.price, state.business.currency)}</p>
                <button type="button" class="app-shell__btn app-shell__btn--secondary app-shell__btn--block" style="margin-top:12px" data-action="book-service" data-service-id="${escapeHtml(s.id)}">Book</button>
              </article>`).join('')}
          </div>
        </section>`;
    }

    renderCustomers(state) {
      const customers = state.customers || [];
      return `
        <section class="app-shell__page">
          <div class="app-shell__panel">
            <div class="app-shell__panel-head"><h3>${escapeHtml(this.pack.customerSingular || 'Customer')} directory</h3></div>
            <div class="app-shell__table-wrap">
              <table class="app-shell__table">
                <thead><tr><th>Name</th><th>Phone</th><th>Visits</th><th>Last visit</th></tr></thead>
                <tbody>${customers.map((c) => `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.phone)}</td><td>${c.visits || 0}</td><td>${formatDate(c.lastVisit)}</td></tr>`).join('') || '<tr><td colspan="4">No records.</td></tr>'}</tbody>
              </table>
            </div>
          </div>
        </section>`;
    }

    renderPlans(state) {
      const plans = this.runtime.listPlans();
      return `
        <section class="app-shell__page">
          <p class="app-shell__muted app-shell__page-intro">Subscription plans for your business. UPI payment is simulated in preview.</p>
          <div class="app-shell__plans-grid">
            ${plans.map((plan) => `
              <article class="app-shell__plan-card${plan.popular ? ' is-popular' : ''}${state.subscription?.planId === plan.id ? ' is-current' : ''}">
                ${plan.popular ? '<span class="app-shell__plan-badge">Popular</span>' : ''}
                <h3>${escapeHtml(plan.name)}</h3>
                <p class="app-shell__plan-price">${formatCurrency(plan.price, state.business.currency)}<span>/month</span></p>
                <ul>${plan.features.map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>
                <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="select-plan" data-plan-id="${escapeHtml(plan.id)}">${state.subscription?.planId === plan.id ? 'Current plan' : 'Subscribe'}</button>
              </article>`).join('')}
          </div>
        </section>`;
    }

    renderSettings(state) {
      return `
        <section class="app-shell__page">
          <div class="app-shell__panel app-shell__settings">
            <h3>Business profile</h3>
            <dl>
              <div><dt>Name</dt><dd>${escapeHtml(state.business.name)}</dd></div>
              <div><dt>Category</dt><dd>${escapeHtml(state.business.category)}</dd></div>
              <div><dt>Domain pack</dt><dd>${escapeHtml(state.business.packId || 'business')}</dd></div>
              <div><dt>Timezone</dt><dd>${escapeHtml(state.business.timezone)}</dd></div>
            </dl>
            <p class="app-shell__muted">Settings sync to production after Go Live (SF2).</p>
          </div>
        </section>`;
    }

    renderWizardStep(state) {
      const steps = ['Service', this.pack.staffSingular || 'Staff', 'Schedule', 'Review', 'Payment'];
      const services = this.runtime.listServices();
      const staff = this.runtime.listStaff();
      const draft = this.wizardDraft;
      const selectedService = services.find((s) => s.id === draft.serviceId);
      const step = this.wizardStep;

      let body = '';
      if (step === 0) {
        body = `<div class="app-shell__service-grid">${services.map((s) => `
          <button type="button" class="app-shell__service-card${draft.serviceId === s.id ? ' is-popular' : ''}" data-action="wizard-pick-service" data-service-id="${escapeHtml(s.id)}">
            <h4>${escapeHtml(s.name)}</h4><p>${s.durationMin} min · ${formatCurrency(s.price, state.business.currency)}</p>
          </button>`).join('')}</div>`;
      } else if (step === 1) {
        body = `<div class="app-shell__staff-grid">${staff.map((s) => `
          <button type="button" class="app-shell__staff-card${draft.staffId === s.id ? ' is-selected' : ''}" data-action="wizard-pick-staff" data-staff-id="${escapeHtml(s.id)}">
            <strong>${escapeHtml(s.name)}</strong><p class="app-shell__muted">${escapeHtml(s.role || this.pack.staffSingular)} · ★ ${s.rating || '4.8'}</p>
          </button>`).join('')}</div>`;
      } else if (step === 2) {
        const defaultStart = new Date(Date.now() + 86400000);
        defaultStart.setMinutes(0, 0, 0);
        const local = new Date(defaultStart.getTime() - defaultStart.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
        body = `<form class="app-shell__form" data-form="wizard-datetime">
          <label><span>Your name</span><input name="customerName" required placeholder="Full name" value="${escapeHtml(draft.customerName || '')}" /></label>
          <label><span>Date & time</span><input type="datetime-local" name="start" value="${draft.startLocal || local}" required /></label>
        </form>`;
      } else if (step === 3) {
        body = `<div class="app-shell__panel">
          <div class="app-shell__summary-row"><span>Service</span><strong>${escapeHtml(selectedService?.name || '—')}</strong></div>
          <div class="app-shell__summary-row"><span>${escapeHtml(this.pack.staffSingular)}</span><strong>${escapeHtml(staff.find((s) => s.id === draft.staffId)?.name || 'Any')}</strong></div>
          <div class="app-shell__summary-row"><span>When</span><strong>${draft.start ? formatDate(draft.start) : '—'}</strong></div>
          <div class="app-shell__summary-row"><span>Total</span><strong>${formatCurrency(selectedService?.price, state.business.currency)}</strong></div>
        </div>`;
      } else if (step === 4) {
        const ref = draft.reference || `BK-${Date.now()}`;
        body = `<div class="app-shell__panel">
          <p class="app-shell__muted">${escapeHtml(this.pack.paymentNote)}</p>
          <p><strong>${formatCurrency(selectedService?.price, state.business.currency)}</strong> · Ref: ${escapeHtml(ref)}</p>
          <div class="app-shell__upi-grid">${UPI_APPS.map((app) => `<button type="button" class="app-shell__upi-btn" data-action="wizard-upi" data-upi-app="${app.id}">${escapeHtml(app.label)}</button>`).join('')}</div>
          <button type="button" class="app-shell__btn app-shell__btn--primary app-shell__btn--block" data-action="wizard-confirm-payment">I've paid — confirm ${escapeHtml(this.pack.bookingSingular.toLowerCase())}</button>
        </div>`;
      }

      return `
        <div class="app-shell__wizard">
          <div class="app-shell__steps">${steps.map((label, i) => `
            <div class="app-shell__step${i === step ? ' is-active' : ''}${i < step ? ' is-done' : ''}">${i + 1}. ${escapeHtml(label)}</div>`).join('')}</div>
          ${body}
          <div class="app-shell__wizard-actions">
            ${step > 0 ? '<button type="button" class="app-shell__btn app-shell__btn--ghost" data-action="wizard-back">Back</button>' : ''}
            ${step < 4 ? `<button type="button" class="app-shell__btn app-shell__btn--primary" data-action="wizard-next">${step === 3 ? 'Proceed to payment' : 'Continue'}</button>` : ''}
          </div>
        </div>`;
    }

    handleChange(event) {
      const form = event.target.closest('[data-form="wizard-datetime"]');
      if (!form) return;
      this.wizardDraft.customerName = form.customerName?.value?.trim();
      if (form.start?.value) {
        this.wizardDraft.startLocal = form.start.value;
        this.wizardDraft.start = new Date(form.start.value).toISOString();
      }
    }

    ensureLoginDefaults() {
      const pass = this.shellEl?.querySelector('[data-form="login"] [name="password"]');
      if (pass && !pass.value) pass.value = 'demo';
    }

    completeLogin(email, password) {
      const normalizedEmail = String(email || '').trim();
      const pwd = String(password ?? '').trim() || 'demo';

      this._suppressRuntimeRefresh = true;
      try {
        if (this.runtime.loginWithDemo) {
          this.runtime.loginWithDemo(normalizedEmail);
        } else {
          this.runtime.login(normalizedEmail, pwd, { silent: true });
        }
      } finally {
        this._suppressRuntimeRefresh = false;
      }

      const user = this.runtime.getSession().user;
      this.loginError = '';
      this.activeView = ['owner', 'admin', 'staff'].includes(user?.role) ? 'dashboard' : 'bookings';
      this.notify('Welcome back.', 'success');
      this.refresh();
      global.dispatchEvent(new CustomEvent('zappora-preview-auth', { detail: { user } }));
      return user;
    }

    readLoginFields(form) {
      const emailEl = form.querySelector('[name="email"], [type="email"]');
      const passEl = form.querySelector('[name="password"], [type="password"]');
      return {
        email: emailEl?.value || '',
        password: passEl?.value || '',
      };
    }

    handleSubmit(event) {
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;

      if (form.dataset.form === 'login') {
        event.preventDefault();
        event.stopPropagation();
        const { email, password } = this.readLoginFields(form);
        try {
          this.completeLogin(email, password);
        } catch (error) {
          this.loginError = error.message || 'Sign in failed.';
          this.notify(this.loginError, 'error');
          this.refresh();
        }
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
        this.notify('Preview mode — password is "demo".', 'info');
        return;
      }
      if (action === 'demo-login' || action === 'login-submit') {
        event.preventDefault();
        event.stopPropagation();
        const form = button.closest('[data-form="login"]') || this.shellEl?.querySelector('[data-form="login"]');
        const email = form?.querySelector('[name="email"], [type="email"]')?.value || defaultAdminEmail(this.runtime.loadState().business?.name);
        try {
          this.completeLogin(email, 'demo');
        } catch (error) {
          this.loginError = error.message || 'Sign in failed.';
          this.notify(this.loginError, 'error');
          this.refresh();
        }
        return;
      }
      if (action === 'notifications') {
        const notes = this.runtime.listNotifications?.() || [];
        this.notify(notes[0]?.title || 'No new notifications.', 'info');
        return;
      }
      if (action === 'select-plan') {
        this.runtime.selectPlan(button.dataset.planId);
        this.runtime.mockPayment({});
        this.notify('Plan activated.', 'success');
        this.refresh();
        return;
      }
      if (action === 'book-wizard' || action === 'book-service') {
        if (action === 'book-service') this.wizardDraft.serviceId = button.dataset.serviceId;
        this.setView('booking-wizard');
        if (this.wizardDraft.serviceId) this.wizardStep = 1;
        this.refresh();
        return;
      }
      if (action === 'close-wizard') {
        global.ZapporaPreviewAppShell.close();
        return;
      }
      if (action === 'wizard-pick-service') {
        this.wizardDraft.serviceId = button.dataset.serviceId;
        this.refresh();
        return;
      }
      if (action === 'wizard-pick-staff') {
        this.wizardDraft.staffId = button.dataset.staffId;
        this.refresh();
        return;
      }
      if (action === 'wizard-back') {
        this.wizardStep = Math.max(0, this.wizardStep - 1);
        this.refresh();
        return;
      }
      if (action === 'wizard-next') {
        if (this.wizardStep === 0 && !this.wizardDraft.serviceId) {
          this.notify('Select a service.', 'error');
          return;
        }
        if (this.wizardStep === 1 && !this.wizardDraft.staffId) {
          this.notify(`Select a ${this.pack.staffSingular?.toLowerCase() || 'staff member'}.`, 'error');
          return;
        }
        if (this.wizardStep === 2) {
          const form = this.shellEl.querySelector('[data-form="wizard-datetime"]');
          if (form) {
            this.wizardDraft.customerName = form.customerName.value.trim();
            this.wizardDraft.start = new Date(form.start.value).toISOString();
          }
          if (!this.wizardDraft.customerName) {
            this.notify('Enter your name.', 'error');
            return;
          }
        }
        if (this.wizardStep === 3) {
          this.wizardDraft.reference = `BK-${Date.now()}`;
        }
        this.wizardStep = Math.min(4, this.wizardStep + 1);
        this.refresh();
        return;
      }
      if (action === 'wizard-upi') {
        this.notify(`Opening ${button.dataset.upiApp}… (simulated)`, 'info');
        return;
      }
      if (action === 'wizard-confirm-payment') {
        try {
          const session = this.runtime.getSession();
          const result = this.runtime.createBookingWithPayment({
            serviceId: this.wizardDraft.serviceId,
            staffId: this.wizardDraft.staffId,
            customerName: this.wizardDraft.customerName || session.user?.name,
            start: this.wizardDraft.start,
            reference: this.wizardDraft.reference,
            method: 'UPI',
          });
          this.notify(`${this.pack.bookingSingular} confirmed · ${result.payment.reference}`, 'success');
          global.dispatchEvent(new CustomEvent('zappora-preview-booking', { detail: result }));
          this.activeView = 'bookings';
          this.wizardStep = 0;
          this.wizardDraft = {};
          this.refresh();
        } catch (error) {
          this.notify(error.message || 'Payment failed.', 'error');
        }
      }
    }
  }

  function ensureOverlay() {
    let overlay = document.getElementById('zp-shell-overlay');
    if (overlay) return overlay;

    overlay = document.createElement('div');
    overlay.id = 'zp-shell-overlay';
    overlay.hidden = true;
    overlay.innerHTML = `
      <div class="zp-shell-backbar">
        <button type="button" data-zp-shell-close>← Back to site</button>
        <span>Powered by Zappora Preview</span>
      </div>
      <div id="zp-shell-mount"></div>`;

    overlay.querySelector('[data-zp-shell-close]')?.addEventListener('click', () => close());

    document.body.appendChild(overlay);
    return overlay;
  }

  function open(options) {
    if (!global.ZapporaPreviewRuntime) return null;
    if (activeInstance) activeInstance.destroy();

    const overlay = ensureOverlay();
    const mount = overlay.querySelector('#zp-shell-mount');
    overlay.hidden = false;
    document.body.style.overflow = 'hidden';

    const instance = new PreviewAppShell(mount, options || {});
    if (options?.initialView) instance.setView(options.initialView);

    global.parent?.postMessage({
      protocol: global.ZapporaPreviewRuntime.PROTOCOL,
      type: 'shell.open',
      view: options?.initialView || 'dashboard',
    }, '*');

    return instance;
  }

  function close() {
    if (activeInstance) activeInstance.destroy();
    const overlay = document.getElementById('zp-shell-overlay');
    if (overlay) {
      overlay.hidden = true;
      const mount = overlay.querySelector('#zp-shell-mount');
      if (mount) mount.innerHTML = '';
    }
    document.body.style.overflow = '';

    global.parent?.postMessage({
      protocol: global.ZapporaPreviewRuntime?.PROTOCOL || 'zappora-preview',
      type: 'shell.close',
    }, '*');
  }

  function mount(selector, options) {
    const root = document.querySelector(selector);
    if (!root) return null;
    return new PreviewAppShell(root, options);
  }

  global.ZapporaPreviewAppShell = {
    VERSION: SHELL_VERSION,
    mount,
    open,
    close,
    getActive: () => activeInstance,
    PreviewAppShell,
  };
})(typeof window !== 'undefined' ? window : globalThis);
