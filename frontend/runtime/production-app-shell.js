/**
 * Zappora Production App Shell — multi-role login, admin/trainer/customer dashboards.
 */
(function (global) {
  'use strict';

  const OVERLAY_ID = 'zp-production-shell-overlay';
  let activeShell = null;

  function RT() { return global.ZapporaProductionRuntime; }
  function escapeHtml(v) {
    return String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function formatCurrency(amount) {
    try { return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(amount || 0); }
    catch { return `₹${amount || 0}`; }
  }
  function formatDate(v) {
    try { return new Date(v).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); }
    catch { return v; }
  }

  function getPack(state) {
    const config = RT()?.getConfig?.() || {};
    const category = config.businessCategory || config.vertical || state.business?.category || '';
    const name = state.business?.name || config.appName || '';
    return global.ZapporaProductionDomainPacks?.resolve(category, name) || {};
  }

  class ProductionAppShell {
    constructor(root, options) {
      this.root = root;
      this.options = options || {};
      this.runtime = RT();
      this.view = options.initialView || 'dashboard';
      this.loginRole = 'admin';
      this.loginError = '';
      this.wizardStep = 0;
      this.wizardDraft = {};
      this.wizardStylists = [];
      this.wizardSlots = [];
      this.state = this.runtime.loadState();
      this.pack = getPack(this.state);
      this.render();
      this.bind();
      activeShell = this;
    }

    destroy() {
      if (activeShell === this) activeShell = null;
      this.root.innerHTML = '';
    }

    toast(msg, type) {
      const el = this.root.querySelector('#zp-shell-toast');
      if (!el) return;
      el.hidden = !msg;
      el.textContent = msg;
      el.className = `app-shell__toast is-${type || 'info'}`;
      if (msg) setTimeout(() => { el.hidden = true; }, 4000);
    }

    async refresh() {
      await this.runtime.refreshCache().catch(() => {});
      this.state = this.runtime.loadState();
      this.pack = getPack(this.state);
      this.session = this.runtime.getSession();
      this.render();
      this.bind();
    }

    render() {
      const session = this.runtime.getSession();
      this.state = this.runtime.loadState();
      this.pack = getPack(this.state);
      if (!session.authenticated) {
        this.root.innerHTML = this.renderLogin();
        return;
      }
      if (this.view === 'booking-wizard') {
        this.root.innerHTML = this.renderWizard();
        return;
      }
      this.root.innerHTML = this.renderLayout();
      const main = this.root.querySelector('#zp-shell-main');
      if (!main) return;
      const role = session.user?.role || 'customer';
      const views = {
        dashboard: () => this.renderDashboard(role),
        members: () => this.renderMembers(role),
        trainers: () => this.renderTrainers(),
        classes: () => this.renderClasses(),
        bookings: () => this.renderBookings(),
        payments: () => this.renderPayments(),
        analytics: () => this.renderAnalytics(),
        settings: () => this.renderSettings(),
        workouts: () => this.renderWorkouts(role),
        attendance: () => this.renderAttendance(),
        membership: () => this.renderMembership(),
        profile: () => this.renderProfile(),
      };
      main.innerHTML = (views[this.view] || views.dashboard)();
    }

    renderLogin() {
      const business = this.state?.business?.name || this.runtime.getConfig().appName || 'Your Gym';
      const pack = this.pack || getPack({ business: { name: business, category: 'Fitness' } });
      const creds = pack.defaultCredentials || {};
      const emails = pack.defaultEmails || {};
      const roles = [
        { id: 'admin', label: creds.admin?.label || 'Business Owner', email: emails.admin, password: creds.admin?.password },
        { id: 'trainer', label: creds.trainer?.label || 'Trainer', email: emails.trainer, password: creds.trainer?.password },
        { id: 'customer', label: creds.customer?.label || 'Member', email: emails.customer, password: creds.customer?.password },
      ];
      const selected = roles.find((r) => r.id === this.loginRole) || roles[0];
      const isProduction = (this.runtime.getConfig().mode || 'production') === 'production';
      const passwordValue = isProduction ? '' : escapeHtml(selected.password);
      const passwordAttrs = isProduction ? 'placeholder="Your password" autocomplete="current-password"' : `value="${passwordValue}" autocomplete="current-password"`;
      return `
        <div class="app-shell__login">
          <div class="app-shell__login-card">
            <h1>${escapeHtml(business)}</h1>
            <p>Sign in to your account</p>
            <div class="app-shell__role-tabs">
              ${roles.map((r) => `<button type="button" class="app-shell__role-tab${r.id === this.loginRole ? ' is-active' : ''}" data-role="${r.id}">${escapeHtml(r.label)}</button>`).join('')}
            </div>
            <div id="zp-shell-toast" class="app-shell__toast" hidden></div>
            ${this.loginError ? `<p class="app-shell__login-error">${escapeHtml(this.loginError)}</p>` : ''}
            <form class="app-shell__login-form" data-form="login">
              <label>Email<input type="email" name="email" value="${escapeHtml(selected.email)}" required autocomplete="username" /></label>
              <label>Password<input type="password" name="password" ${passwordAttrs} required /></label>
              <button type="submit" class="app-shell__btn app-shell__btn--primary app-shell__btn--block">Sign in</button>
            </form>
            <p class="app-shell__login-hint">${isProduction ? 'Use your provisioned business credentials.' : 'Demo credentials shown for preview.'}</p>
          </div>
        </div>`;
    }

    renderLayout() {
      const session = this.runtime.getSession();
      const role = session.user?.role || 'customer';
      const nav = global.ZapporaProductionDomainPacks?.navForRole(this.pack, role) || [];
      const business = this.state.business?.name || 'Dashboard';
      const eyebrow = role === 'admin' ? this.pack.adminEyebrow : role === 'trainer' ? 'Trainer Portal' : 'Member Portal';
      return `
        <div class="app-shell__layout">
          <aside class="app-shell__sidebar">
            <div class="app-shell__sidebar-brand"><strong>${escapeHtml(business)}</strong><small>${escapeHtml(eyebrow)}</small></div>
            <nav class="app-shell__sidebar-nav">
              ${nav.map((item) => `<button type="button" class="app-shell__nav-item${this.view === item.id ? ' is-active' : ''}" data-view="${item.id}">${item.icon} ${escapeHtml(item.label)}</button>`).join('')}
            </nav>
            <button type="button" class="app-shell__btn app-shell__btn--secondary app-shell__btn--block" data-action="book-wizard">${escapeHtml(this.pack.bookCta || 'Book')}</button>
          </aside>
          <div class="app-shell__main-wrap">
            <header class="app-shell__topbar">
              <div><p class="app-shell__topbar-eyebrow">${escapeHtml(eyebrow)}</p><h2>${escapeHtml(nav.find((n) => n.id === this.view)?.label || 'Dashboard')}</h2></div>
              <div class="app-shell__topbar-actions">
                <button type="button" class="app-shell__icon-btn" data-action="toggle-theme" title="Toggle theme">🌓</button>
                <button type="button" class="app-shell__user-btn" data-action="logout">${escapeHtml(session.user?.name || 'User')} · Sign out</button>
              </div>
            </header>
            <main class="app-shell__main" id="zp-shell-main"></main>
          </div>
        </div>`;
    }

    renderDashboard(role) {
      const dash = this.runtime.getDashboard();
      const kpis = this.pack.kpis || {};
      const bookings = this.runtime.listBookings().slice(0, 6);
      if (role === 'customer') {
        return `
          <section class="app-shell__page">
            <div class="app-shell__kpi-grid">
              <article class="app-shell__kpi"><span>Upcoming sessions</span><strong>${dash.pendingBookings}</strong></article>
              <article class="app-shell__kpi"><span>Membership</span><strong>Active</strong></article>
            </div>
            <div class="app-shell__panel">
              <h3>Your upcoming ${escapeHtml((this.pack.bookingPlural || 'sessions').toLowerCase())}</h3>
              <table class="app-shell__table"><tbody>
                ${bookings.map((b) => `<tr><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="3">No upcoming sessions. Book one now!</td></tr>'}
              </tbody></table>
              <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard" style="margin-top:12px">${escapeHtml(this.pack.bookCta)}</button>
            </div>
          </section>`;
      }
      if (role === 'trainer') {
        return `
          <section class="app-shell__page">
            <div class="app-shell__kpi-grid">
              <article class="app-shell__kpi"><span>Today's classes</span><strong>${dash.todayBookings}</strong></article>
              <article class="app-shell__kpi"><span>Assigned members</span><strong>${dash.activeCustomers}</strong></article>
            </div>
            <div class="app-shell__panel"><h3>Today's schedule</h3>
              <table class="app-shell__table"><tbody>
                ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td></tr>`).join('') || '<tr><td colspan="3">No classes scheduled today.</td></tr>'}
              </tbody></table>
            </div>
          </section>`;
      }
      return `
        <section class="app-shell__page">
          <div class="app-shell__kpi-grid">
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.today)}</span><strong>${dash.todayBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.pending)}</span><strong>${dash.pendingBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.customers)}</span><strong>${dash.activeCustomers}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.revenue)}</span><strong>${formatCurrency(dash.monthlyRevenue)}</strong></article>
          </div>
          <div class="app-shell__panel">
            <h3>Recent ${escapeHtml((this.pack.bookingPlural || 'bookings').toLowerCase())}</h3>
            <table class="app-shell__table"><thead><tr><th>Member</th><th>Service</th><th>When</th><th>Status</th></tr></thead><tbody>
              ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="4">No bookings yet.</td></tr>'}
            </tbody></table>
          </div>
        </section>`;
    }

    renderMembers() {
      const customers = this.state.customers || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Members</h3>
        <table class="app-shell__table"><thead><tr><th>Name</th><th>Email</th><th>Phone</th></tr></thead><tbody>
        ${customers.map((c) => `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.email)}</td><td>${escapeHtml(c.phone)}</td></tr>`).join('') || '<tr><td colspan="3">No members yet.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderTrainers() {
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Trainer roster</h3><p>Manage trainer schedules, certifications, and member assignments from here.</p>
        <ul class="app-shell__feature-list"><li>Assign members to trainers</li><li>Track certifications & renewals</li><li>Shift scheduling</li><li>Performance metrics</li></ul></div></section>`;
    }

    renderClasses() {
      const services = this.runtime.listServices();
      return `<section class="app-shell__page"><div class="app-shell__service-grid">
        ${services.map((s) => `<article class="app-shell__service-card"><h4>${escapeHtml(s.name)}</h4><p>${s.durationMin} min · ${formatCurrency(s.price)}</p></article>`).join('') || '<p>No classes configured.</p>'}
      </div></section>`;
    }

    renderBookings() {
      const bookings = this.runtime.listBookings();
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>All bookings</h3>
        <table class="app-shell__table"><thead><tr><th>Customer</th><th>Service</th><th>When</th><th>Amount</th><th>Status</th></tr></thead><tbody>
        ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${formatCurrency(b.amount)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="5">None yet.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderPayments() {
      const plans = this.runtime.listPlans();
      const testMode = (this.runtime.getConfig().razorpayMode || 'test') === 'test';
      const badge = testMode ? '<p class="app-shell__test-badge">Razorpay test mode — no real charges</p>' : '';
      return `<section class="app-shell__page">${badge}<div class="app-shell__plans-grid">
        ${plans.map((p) => `<article class="app-shell__plan-card${p.popular ? ' is-popular' : ''}"><h3>${escapeHtml(p.name)}</h3><p class="app-shell__plan-price">${formatCurrency(p.price)}/mo</p>
          <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="checkout-plan" data-plan-id="${p.id}">${testMode ? 'Subscribe (test)' : 'Subscribe via Razorpay'}</button></article>`).join('')}
      </div></section>`;
    }

    renderAnalytics() {
      const a = this.state.analytics || {};
      const bookings = this.runtime.listBookings();
      const recent = bookings.slice(0, 8);
      return `<section class="app-shell__page">
        <div class="app-shell__panel"><h3>Business intelligence</h3><p>Admin analytics dashboard — bookings, revenue, and conversion metrics.</p></div>
        <div class="app-shell__kpi-grid">
          <article class="app-shell__kpi"><span>Total bookings</span><strong>${a.bookings || 0}</strong></article>
          <article class="app-shell__kpi"><span>Members / customers</span><strong>${a.customers || 0}</strong></article>
          <article class="app-shell__kpi"><span>Revenue (INR)</span><strong>${formatCurrency(a.revenue)}</strong></article>
          <article class="app-shell__kpi"><span>Avg booking value</span><strong>${formatCurrency(a.avgBookingValue || 0)}</strong></article>
          <article class="app-shell__kpi"><span>Conversion rate</span><strong>${a.conversionRate || 0}%</strong></article>
          <article class="app-shell__kpi"><span>Pending bookings</span><strong>${a.pendingBookings || 0}</strong></article>
        </div>
        <div class="app-shell__panel">
          <h3>Recent activity</h3>
          <table class="app-shell__table"><thead><tr><th>Customer</th><th>Service</th><th>Amount</th><th>Status</th></tr></thead><tbody>
          ${recent.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatCurrency(b.amount)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="4">No bookings yet.</td></tr>'}
          </tbody></table>
        </div>
      </section>`;
    }

    renderSettings() {
      const session = this.runtime.getSession();
      const role = session.user?.role || 'customer';
      const config = this.runtime.getConfig();
      const theme = this.runtime.getTheme();
      const isAdmin = role === 'admin' || role === 'owner';
      const branding = this.state.branding || {};
      return `<section class="app-shell__page">
        <div class="app-shell__panel"><h3>Account settings</h3>
          <form data-form="account-settings" class="app-shell__form-grid">
            <label>Display theme
              <select name="theme">
                <option value="dark"${theme === 'dark' ? ' selected' : ''}>Dark</option>
                <option value="light"${theme === 'light' ? ' selected' : ''}>Light</option>
              </select>
            </label>
            <button type="submit" class="app-shell__btn app-shell__btn--primary">Save preferences</button>
          </form>
          <p class="app-shell__muted">Tip: use the 🌓 button in the top bar for quick theme toggle.</p>
        </div>
        ${isAdmin ? `<div class="app-shell__panel"><h3>Business branding (admin)</h3>
          <form data-form="branding-settings" class="app-shell__form-grid">
            <label>App display name<input name="appName" value="${escapeHtml(branding.appName || config.appName || '')}" /></label>
            <label>Logo URL<input name="logoUrl" value="${escapeHtml(branding.logoUrl || '')}" placeholder="https://..." /></label>
            <label>Primary brand color<input name="primaryColor" type="color" value="${escapeHtml(branding.primaryColor || config.brandColor || '#7c3aed')}" /></label>
            <label>Custom domain<input name="customDomain" value="${escapeHtml(branding.customDomain || '')}" placeholder="yourbrand.com" /></label>
            <button type="submit" class="app-shell__btn app-shell__btn--primary">Save branding</button>
          </form>
        </div>` : ''}
        <div class="app-shell__panel"><h3>Integrations</h3>
          <ul class="app-shell__feature-list">
            <li>Payments — ${(config.razorpayMode || 'test') === 'test' ? 'Razorpay test mode (no live charges)' : 'Razorpay live'}</li>
            <li>WhatsApp reminders — ${(config.features || []).includes('whatsapp') ? 'Enabled' : 'Not enabled'}</li>
            <li>Maps / location — ${(config.features || []).includes('maps') ? 'Enabled' : 'Not enabled'}</li>
            <li>Email (SES) — ${(config.features || []).includes('email') ? 'Enabled' : 'Not enabled'}</li>
          </ul>
        </div>
      </section>`;
    }

    renderWorkouts(role) {
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Workout plans</h3>
        <p>${role === 'trainer' ? 'Create and assign workout routines to members.' : 'View your assigned workout and diet plans.'}</p>
        <ul class="app-shell__feature-list"><li>Custom workout routines</li><li>Indian diet plans (veg/non-veg)</li><li>Progress tracking</li><li>Video exercise guides</li></ul></div></section>`;
    }

    renderAttendance() {
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Attendance</h3><p>QR & biometric check-in tracking for members.</p></div></section>`;
    }

    renderMembership() {
      const plans = this.runtime.listPlans();
      return `<section class="app-shell__page"><div class="app-shell__plans-grid">
        ${plans.map((p) => `<article class="app-shell__plan-card"><h3>${escapeHtml(p.name)}</h3><p>${formatCurrency(p.price)}/month</p>
          <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="checkout-plan" data-plan-id="${p.id}">Upgrade</button></article>`).join('')}
      </div></section>`;
    }

    renderProfile() {
      const user = this.runtime.getSession().user || {};
      const avatar = user.avatarUrl || '';
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>My profile</h3>
        <form data-form="profile-edit" class="app-shell__form-grid">
          <label>Profile photo URL<input name="avatarUrl" value="${escapeHtml(avatar)}" placeholder="https://..." /></label>
          ${avatar ? `<img src="${escapeHtml(avatar)}" alt="Profile" class="app-shell__avatar-preview" />` : ''}
          <label>Full name<input name="name" required value="${escapeHtml(user.name || '')}" /></label>
          <label>Email<input type="email" value="${escapeHtml(user.email || '')}" disabled /></label>
          <label>Phone<input name="phone" type="tel" value="${escapeHtml(user.phone || '')}" placeholder="+91" /></label>
          <label>Role<input value="${escapeHtml(user.role || '')}" disabled /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Save profile</button>
        </form>
      </div></section>`;
    }

    renderWizard() {
      const services = this.runtime.listServices();
      const step = this.wizardStep;
      let body = '';
      if (step === 0) {
        body = `<h3>1. Choose a service</h3><div class="app-shell__service-grid">
          ${services.map((s) => `<button type="button" class="app-shell__service-card" data-wizard-service="${s.id}" data-service-name="${escapeHtml(s.name)}" data-service-price="${s.price}"><h4>${escapeHtml(s.name)}</h4><p>${formatCurrency(s.price)} · ${s.durationMin || 30} min</p></button>`).join('') || '<p>No services configured yet.</p>'}
        </div>`;
      } else if (step === 1) {
        body = `<h3>2. Choose your stylist</h3><div class="app-shell__service-grid">
          ${(this.wizardStylists || []).map((s) => `<button type="button" class="app-shell__service-card" data-wizard-stylist="${s.id}" data-stylist-name="${escapeHtml(s.name)}"><h4>${escapeHtml(s.name)}</h4><p>${escapeHtml(s.specialty || 'Stylist')}</p></button>`).join('') || '<p>Loading stylists…</p>'}
        </div>`;
      } else if (step === 2) {
        const day = this.wizardDraft.date || new Date().toISOString().slice(0, 10);
        body = `<h3>3. Pick date & time</h3>
          <label>Date<input type="date" name="date" data-wizard-date value="${escapeHtml(day)}" /></label>
          <div class="app-shell__service-grid" style="margin-top:12px">
          ${(this.wizardSlots || []).map((slot) => `<button type="button" class="app-shell__service-card" data-wizard-slot="${slot.start}"><h4>${formatDate(slot.start)}</h4><p>Available</p></button>`).join('') || '<p>Select a date to see available slots.</p>'}
          </div>`;
      } else {
        const deposit = Math.max(99, Math.round((this.wizardDraft.price || 0) * 0.2));
        const testMode = (this.runtime.getConfig().razorpayMode || 'test') === 'test';
        body = `<h3>4. Confirm & pay deposit</h3>
          <p><strong>${escapeHtml(this.wizardDraft.serviceName)}</strong> with ${escapeHtml(this.wizardDraft.stylistName || 'stylist')}</p>
          <p>${formatDate(this.wizardDraft.start)}</p>
          <form data-form="wizard-details">
            <label>Name<input name="name" required value="${escapeHtml(this.runtime.getSession().user?.name || '')}" /></label>
            <label>Phone<input name="phone" type="tel" placeholder="+91" value="${escapeHtml(this.wizardDraft.phone || '')}" /></label>
            <p>Deposit: <strong>${formatCurrency(deposit)}</strong> (${testMode ? 'Razorpay test mode — no real charge' : 'secure via Razorpay'})</p>
            <button type="submit" class="app-shell__btn app-shell__btn--primary">${testMode ? 'Confirm booking (test payment)' : 'Pay deposit & confirm'}</button>
          </form>`;
      }
      return `<div class="app-shell__main-wrap"><header class="app-shell__topbar"><h2>${escapeHtml(this.pack.bookCta || 'Book')}</h2>
        <button type="button" data-action="close-wizard">← Back</button></header><main class="app-shell__main app-shell__page">${body}</main></div>`;
    }

    async loadWizardStylists() {
      try {
        this.wizardStylists = await this.runtime.getStylists();
      } catch {
        this.wizardStylists = [{ id: 'any', name: 'Any available stylist', specialty: 'general' }];
      }
    }

    async loadWizardSlots() {
      const date = this.wizardDraft.date || new Date().toISOString().slice(0, 10);
      try {
        this.wizardSlots = await this.runtime.getAvailableSlots(date, this.wizardDraft.stylistId, this.wizardDraft.serviceId);
      } catch {
        this.wizardSlots = [];
      }
    }

    bind() {
      this.root.onclick = async (e) => {
        const el = e.target.closest('[data-view],[data-action],[data-role],[data-wizard-service],[data-plan-id]');
        if (!el) return;
        if (el.dataset.view) { this.view = el.dataset.view; this.render(); this.bind(); return; }
        if (el.dataset.role) { this.loginRole = el.dataset.role; this.render(); this.bind(); return; }
        if (el.dataset.action === 'logout') { this.runtime.logout(); this.view = 'dashboard'; this.render(); this.bind(); global.ZapporaProductionSiteBridge?.updateAuthUi?.(); return; }
        if (el.dataset.action === 'toggle-theme') { this.runtime.toggleTheme(); return; }
        if (el.dataset.action === 'book-wizard') { this.view = 'booking-wizard'; this.wizardStep = 0; this.wizardDraft = {}; this.render(); this.bind(); return; }
        if (el.dataset.action === 'close-wizard') { this.view = 'dashboard'; this.render(); this.bind(); return; }
        if (el.dataset.wizardService) {
          this.wizardDraft = { serviceId: el.dataset.wizardService, serviceName: el.dataset.serviceName, price: Number(el.dataset.servicePrice) };
          this.wizardStep = 1;
          await this.loadWizardStylists();
          this.render(); this.bind(); return;
        }
        if (el.dataset.wizardStylist) {
          this.wizardDraft.stylistId = el.dataset.wizardStylist;
          this.wizardDraft.stylistName = el.dataset.stylistName;
          this.wizardDraft.date = new Date().toISOString().slice(0, 10);
          this.wizardStep = 2;
          await this.loadWizardSlots();
          this.render(); this.bind(); return;
        }
        if (el.dataset.wizardSlot) {
          this.wizardDraft.start = el.dataset.wizardSlot;
          this.wizardStep = 3;
          this.render(); this.bind(); return;
        }
        if (el.dataset.action === 'checkout-plan' || el.dataset.planId) {
          const planId = el.dataset.planId || el.dataset.action?.split('-').pop();
          const plan = this.runtime.listPlans().find((p) => p.id === planId);
          try { await this.runtime.checkoutPlan(planId, plan); this.toast('Payment successful!', 'success'); await this.refresh(); }
          catch (err) { this.toast(err.message || 'Payment failed', 'error'); }
          return;
        }
        if (el.dataset.action === 'wizard-pay') {
          try {
            await this.runtime.createBooking({ serviceName: this.wizardDraft.serviceName, customer: this.wizardDraft.name, amount: this.wizardDraft.price, start: this.wizardDraft.date, status: 'confirmed' });
            this.toast('Booking confirmed!', 'success');
            this.view = 'dashboard'; this.render(); this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
        }
      };
      this.root.onchange = async (e) => {
        const dateInput = e.target.closest('[data-wizard-date]');
        if (dateInput) {
          this.wizardDraft.date = dateInput.value;
          await this.loadWizardSlots();
          this.render();
          this.bind();
        }
      };
      this.root.onsubmit = async (e) => {
        const form = e.target;
        if (form.dataset.form === 'login') {
          e.preventDefault();
          const email = form.email.value.trim();
          const password = form.password.value;
          try {
            await this.runtime.signIn(email, password, this.loginRole);
            this.loginError = '';
            this.view = 'dashboard';
            await this.refresh();
            global.ZapporaProductionSiteBridge?.updateAuthUi?.();
          } catch (err) {
            this.loginError = err.message || 'Sign in failed';
            this.render(); this.bind();
          }
          return;
        }
        if (form.dataset.form === 'wizard-details') {
          e.preventDefault();
          this.wizardDraft.name = form.name.value;
          this.wizardDraft.phone = form.phone.value;
          const deposit = Math.max(99, Math.round((this.wizardDraft.price || 0) * 0.2));
          try {
            await this.runtime.checkoutAmount(deposit * 100, {
              type: 'booking_deposit',
              serviceId: this.wizardDraft.serviceId,
              stylistId: this.wizardDraft.stylistId,
              name: this.wizardDraft.name,
              phone: this.wizardDraft.phone,
              description: `${this.wizardDraft.serviceName} deposit`,
            });
            await this.runtime.createBooking({
              serviceId: this.wizardDraft.serviceId,
              serviceName: this.wizardDraft.serviceName,
              stylistId: this.wizardDraft.stylistId,
              stylistName: this.wizardDraft.stylistName,
              customer: this.wizardDraft.name,
              phone: this.wizardDraft.phone,
              amount: deposit,
              start: this.wizardDraft.start,
              status: 'confirmed',
              notes: 'Online booking deposit',
            });
            this.toast('Booking confirmed!', 'success');
            this.view = 'dashboard';
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Booking failed', 'error');
          }
          return;
        }
        if (form.dataset.form === 'profile-edit') {
          e.preventDefault();
          try {
            await this.runtime.updateProfile({
              name: form.name.value.trim(),
              phone: form.phone.value.trim(),
              avatarUrl: form.avatarUrl.value.trim(),
            });
            this.toast('Profile updated', 'success');
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Could not save profile', 'error');
          }
          return;
        }
        if (form.dataset.form === 'account-settings') {
          e.preventDefault();
          this.runtime.setTheme(form.theme.value);
          this.toast('Preferences saved', 'success');
          return;
        }
        if (form.dataset.form === 'branding-settings') {
          e.preventDefault();
          try {
            await this.runtime.updateBranding({
              appName: form.appName.value.trim(),
              logoUrl: form.logoUrl.value.trim(),
              primaryColor: form.primaryColor.value,
              customDomain: form.customDomain.value.trim(),
            });
            this.toast('Branding saved', 'success');
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Could not save branding', 'error');
          }
        }
      };
    }
  }

  function open(options) {
    let overlay = document.getElementById(OVERLAY_ID);
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.id = OVERLAY_ID;
      overlay.innerHTML = `<div class="zp-shell-backbar"><button type="button" data-action="close-shell">← Back to website</button><span>Production App</span><button type="button" data-action="toggle-theme">🌓</button></div><div id="zp-shell-mount"></div>`;
      document.body.appendChild(overlay);
      overlay.querySelector('[data-action="close-shell"]').onclick = close;
      overlay.querySelector('[data-action="toggle-theme"]').onclick = () => RT()?.toggleTheme();
    }
    overlay.hidden = false;
    const mount = overlay.querySelector('#zp-shell-mount');
    if (activeShell) activeShell.destroy();
    activeShell = new ProductionAppShell(mount, options || {});
    return activeShell;
  }

  function close() {
    const overlay = document.getElementById(OVERLAY_ID);
    if (overlay) overlay.hidden = true;
    if (activeShell) { activeShell.destroy(); activeShell = null; }
  }

  global.ZapporaProductionAppShell = { open, close, VERSION: '2.0.0' };
})(typeof window !== 'undefined' ? window : globalThis);
