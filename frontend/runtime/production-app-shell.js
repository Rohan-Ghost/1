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

  function portalEyebrow(pack, role) {
    if (role === 'admin') return pack.adminEyebrow || 'Admin';
    if (role === 'trainer') return pack.staffPortalEyebrow || `${pack.staffSingular || 'Staff'} Portal`;
    return pack.customerPortalEyebrow || `${pack.customerSingular || 'Customer'} Portal`;
  }

  function tenantModules() {
    const cfg = RT()?.getConfig?.() || {};
    const mods = cfg.modules || {};
    const features = new Set((cfg.features || []).map((f) => String(f).toLowerCase()));
    const enabled = new Set(['core']);
    Object.keys(mods).forEach((k) => {
      if (mods[k]) enabled.add(String(k).toLowerCase());
    });
    features.forEach((f) => enabled.add(f));
    if (features.has('inventory') || mods.inventory) enabled.add('inventory');
    return enabled;
  }

  function navItemAllowed(item) {
    const id = String(item.id || '').toLowerCase();
    const mods = tenantModules();
    if (id === 'inventory') return mods.has('inventory');
    if (id === 'analytics') return mods.has('analytics');
    if (id === 'payments') return mods.has('payments');
    if (id === 'crm') return mods.has('crm');
    if (id === 'maps') return mods.has('maps');
    if (id === 'push') return mods.has('push');
    if (id === 'settings' && mods.has('white_label')) return true;
    return true;
  }

  function filterNavByPlan(nav) {
    return (nav || []).filter((item) => navItemAllowed(item));
  }

  function renderAdminQuickActions(pack) {
    const packId = (pack.id || '').toLowerCase();
    const serviceBtn =
      packId === 'food'
        ? 'Edit menu & pricing'
        : packId === 'retail'
          ? 'Edit catalog & pricing'
          : packId === 'real_estate'
            ? 'Edit listings & pricing'
            : 'Edit services & pricing';
    const plansBtn =
      packId === 'education'
        ? 'Course plans'
        : packId === 'retail'
          ? 'Loyalty plans'
          : 'Plans & packages';
    const teamBtn = `${pack.staffPlural || 'Team'} roster`;
    const bookCta = pack.bookCta || 'New booking';
    const extras = [];
    if (packId === 'food') {
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="orders">Orders (POS)</button>');
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="kitchen">Kitchen (KOT)</button>');
    }
    if (packId === 'retail' && tenantModules().has('inventory')) {
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="inventory">Inventory</button>');
    }
    if (packId === 'education') {
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="enrollments">Enrollments</button>');
    }
    if (packId === 'field') {
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="jobs">Jobs & dispatch</button>');
    }
    if (packId === 'real_estate' || packId === 'business') {
      extras.push('<button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="crm">CRM leads</button>');
    }
    const heading = pack.adminEyebrow ? `${pack.adminEyebrow} — quick actions` : 'Operations';
    return `
          <div class="app-shell__panel app-shell__quick-actions">
            <h3>${escapeHtml(heading)}</h3>
            <div class="app-shell__btn-row">
              <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="classes">${escapeHtml(serviceBtn)}</button>
              <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="membership">${escapeHtml(plansBtn)}</button>
              <button type="button" class="app-shell__btn app-shell__btn--secondary" data-view="trainers">${escapeHtml(teamBtn)}</button>
              ${extras.join('\n              ')}
              <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard">${escapeHtml(bookCta)}</button>
            </div>
          </div>`;
  }

  class ProductionAppShell {
    constructor(root, options) {
      this.root = root;
      this.options = options || {};
      this.runtime = RT();
      this.view = options.initialView || 'feed';
      this._feedItems = [];
      this.authMode = options.initialView === 'signup' ? 'signup' : 'login';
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
      const session = this.runtime.getSession();
      if (session.authenticated) {
        try {
          const profile = await this.runtime.getProfile();
          if (profile) this.runtime.syncSessionProfile(profile);
        } catch { /* profile optional until first save */ }
      }
      this.state = this.runtime.loadState();
      this.pack = getPack(this.state);
      this.session = this.runtime.getSession();
      const role = this.runtime.getSession()?.user?.role || '';
      if (role === 'admin' || role === 'owner') {
        try {
          this._provisionedAccess = await this.runtime.getProvisionedAccess();
        } catch {
          this._provisionedAccess = null;
        }
      }
      await this.loadVerticalData();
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
        feed: () => this.renderFeed(role),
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
        orders: () => this.renderOrders(),
        kitchen: () => this.renderKitchen(),
        cart: () => this.renderCart(),
        inventory: () => this.renderInventory(),
        enrollments: () => this.renderEnrollments(),
        jobs: () => this.renderJobs(),
        consent: () => this.renderConsent(),
        crm: () => this.renderCrm(),
        maps: () => this.renderMaps(),
      };
      main.innerHTML = (views[this.view] || views.feed)();
    }

    renderFeedCard(item) {
      const cta = item.cta || {};
      const action = cta.action === 'book' ? 'book-wizard' : 'feed-open-view';
      const viewAttr = cta.view ? ` data-feed-view="${escapeHtml(cta.view)}"` : '';
      const ctaBtn = cta.label
        ? `<button type="button" class="app-shell__btn app-shell__btn--secondary app-shell__feed-cta" data-action="${action}"${viewAttr}>${escapeHtml(cta.label)}</button>`
        : '';
      const badge = escapeHtml(String(item.type || 'update').replace(/_/g, ' '));
      return `<article class="app-shell__feed-card" data-feed-type="${escapeHtml(item.type || '')}">
        <header class="app-shell__feed-card-head"><span class="app-shell__feed-badge">${badge}</span><time>${formatDate(item.timestamp)}</time></header>
        <h4>${escapeHtml(item.title || '')}</h4>
        ${item.subtitle ? `<p class="app-shell__feed-sub">${escapeHtml(item.subtitle)}</p>` : ''}
        ${item.body ? `<p class="app-shell__feed-body">${escapeHtml(item.body)}</p>` : ''}
        ${ctaBtn}
      </article>`;
    }

    renderFeed(role) {
      const items = this._feedItems || [];
      const lede =
        role === 'customer'
          ? 'Personalized updates — bookings, catalog, and plans in one stream.'
          : 'Operations feed — same data powers Android (Kotlin), iOS (Swift), and Expo mobile.';
      return `<section class="app-shell__page app-shell__page--feed">
        <div class="app-shell__feed-header">
          <h3>Feed</h3>
          <p class="app-shell__muted">${escapeHtml(lede)}</p>
        </div>
        <div class="app-shell__feed-list">
          ${items.map((item) => this.renderFeedCard(item)).join('') || '<p class="app-shell__muted">Loading feed…</p>'}
        </div>
        <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard" style="margin-top:16px">${escapeHtml(this.pack.bookCta || 'Book')}</button>
      </section>`;
    }

    renderOAuthButtons() {
      if (!this.runtime.supportsOAuth?.()) return '';
      const providers = this.runtime.getConfig().oauthProviders || [];
      const buttons = [];
      if (providers.includes('google')) {
        buttons.push('<button type="button" class="app-shell__oauth-btn app-shell__oauth-btn--google" data-oauth="google"><span>G</span> Continue with Google</button>');
      }
      if (providers.includes('apple')) {
        buttons.push('<button type="button" class="app-shell__oauth-btn app-shell__oauth-btn--apple" data-oauth="apple"><span></span> Continue with Apple</button>');
      }
      if (!buttons.length) return '';
      return `
        <div class="app-shell__oauth">
          ${buttons.join('')}
        </div>
        <p class="app-shell__oauth-divider"><span>or use email</span></p>`;
    }

    renderAdminOnboardingCard(compact) {
      const onboarding = this.runtime.getAdminOnboarding?.() || this._provisionedAccess?.admin || null;
      if (!onboarding || !onboarding.email) return '';
      const email = onboarding.email || onboarding.username;
      const password = onboarding.defaultPassword || onboarding.password || 'Admin@123';
      const roleLabel = onboarding.roleLabel || 'App owner / admin';
      if (compact) {
        return `<div class="app-shell__panel app-shell__onboarding">
          <h3>Owner sign-in</h3>
          <p class="app-shell__muted">${escapeHtml(onboarding.instructions || 'Use your provisioned admin credentials to sign in, then update your password in settings.')}</p>
          <dl class="app-shell__credential-list">
            <div><dt>Role</dt><dd>${escapeHtml(roleLabel)}</dd></div>
            <div><dt>Email</dt><dd><code>${escapeHtml(email)}</code></dd></div>
            <div><dt>Default password</dt><dd><code>${escapeHtml(password)}</code></dd></div>
          </dl>
        </div>`;
      }
      return `<div class="app-shell__login-owner">
        <p><strong>App owner?</strong> Sign in with your provisioned admin account:</p>
        <p><span class="app-shell__muted">Email</span> <code>${escapeHtml(email)}</code></p>
        <p><span class="app-shell__muted">Password</span> <code>${escapeHtml(password)}</code></p>
        <p class="app-shell__muted">Change your password after first login in Account settings.</p>
      </div>`;
    }

    renderLogin() {
      const business = this.state?.business?.name || this.runtime.getConfig().appName || 'Your Business';
      const isProduction = (this.runtime.getConfig().mode || 'production') === 'production';
      const isSignup = this.authMode === 'signup';
      const subtitle = isSignup
        ? 'Create your account to book, pay, and manage your profile.'
        : 'Sign in to access your portal — customers, staff, and owners use the same secure login.';
      const ownerHint = !isSignup ? this.renderAdminOnboardingCard(false) : '';
      return `
        <div class="app-shell__login">
          <div class="app-shell__login-card">
            <h1>${escapeHtml(business)}</h1>
            <p>${escapeHtml(subtitle)}</p>
            <div class="app-shell__auth-tabs">
              <button type="button" class="app-shell__auth-tab${!isSignup ? ' is-active' : ''}" data-auth-mode="login">Log in</button>
              <button type="button" class="app-shell__auth-tab${isSignup ? ' is-active' : ''}" data-auth-mode="signup">Sign up</button>
            </div>
            <div id="zp-shell-toast" class="app-shell__toast" hidden></div>
            ${this.loginError ? `<p class="app-shell__login-error">${escapeHtml(this.loginError)}</p>` : ''}
            ${this.renderOAuthButtons()}
            ${isSignup ? `
            <form class="app-shell__login-form" data-form="signup">
              <label>Full name<input type="text" name="name" required autocomplete="name" placeholder="Your name" /></label>
              <label>Email<input type="email" name="email" required autocomplete="username" placeholder="you@example.com" /></label>
              <label>Password<input type="password" name="password" required autocomplete="new-password" minlength="8" placeholder="At least 8 characters" /></label>
              <button type="submit" class="app-shell__btn app-shell__btn--primary app-shell__btn--block">Create account</button>
            </form>
            <p class="app-shell__login-hint">By signing up you agree to our Terms &amp; Privacy Policy. Staff accounts are provisioned by your business.</p>
            ` : `
            <form class="app-shell__login-form" data-form="login">
              <label>Email<input type="email" name="email" required autocomplete="username" placeholder="you@example.com" /></label>
              <label>Password<input type="password" name="password" required autocomplete="current-password" placeholder="Your password" /></label>
              <button type="submit" class="app-shell__btn app-shell__btn--primary app-shell__btn--block">Log in</button>
            </form>
            ${ownerHint}
            <p class="app-shell__login-hint">${isProduction ? 'Owners and staff: use your provisioned email. You will be routed to the correct dashboard for your role.' : 'Demo mode — use any provisioned test account.'}</p>
            `}
          </div>
        </div>`;
    }

    renderLayout() {
      const session = this.runtime.getSession();
      const role = session.user?.role || 'customer';
      const nav = filterNavByPlan(global.ZapporaProductionDomainPacks?.navForRole(this.pack, role) || []);
      const business = this.state.business?.name || 'Dashboard';
      const eyebrow = portalEyebrow(this.pack, role);
      const mobileNav = nav.slice(0, 5);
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
                <button type="button" class="app-shell__user-btn" data-action="logout">${escapeHtml(session.user?.name || 'User')} · Sign out</button>
              </div>
            </header>
            <main class="app-shell__main" id="zp-shell-main"></main>
          </div>
          <nav class="app-shell__mobile-nav" aria-label="Primary">
            ${mobileNav.map((item) => `<button type="button" class="app-shell__mobile-nav-item${this.view === item.id ? ' is-active' : ''}" data-view="${item.id}"><span>${item.icon}</span><small>${escapeHtml(item.label)}</small></button>`).join('')}
          </nav>
        </div>`;
    }

    renderDashboard(role) {
      const dash = this.runtime.getDashboard();
      const kpis = this.pack.kpis || {};
      const bookings = this.runtime.listBookings().slice(0, 6);
      if (role === 'customer') {
        const packId = (this.pack.id || '').toLowerCase();
        const copy = this.pack.customerDashboard || {};
        const kpi1 = copy.kpi1 || `Upcoming ${(this.pack.bookingPlural || 'sessions').toLowerCase()}`;
        const kpi2 = copy.kpi2 || 'Membership';
        const kpi2Val = packId === 'retail' ? String((this._verticalCart?.items || []).length) : 'Active';
        const empty = copy.empty || `No upcoming ${(this.pack.bookingPlural || 'sessions').toLowerCase()}. Book one now!`;
        return `
          <section class="app-shell__page">
            <div class="app-shell__kpi-grid">
              <article class="app-shell__kpi"><span>${escapeHtml(kpi1)}</span><strong>${dash.pendingBookings}</strong></article>
              <article class="app-shell__kpi"><span>${escapeHtml(kpi2)}</span><strong>${kpi2Val}</strong></article>
            </div>
            <div class="app-shell__panel">
              <h3>Your upcoming ${escapeHtml((this.pack.bookingPlural || 'sessions').toLowerCase())}</h3>
              <table class="app-shell__table"><tbody>
                ${bookings.map((b) => `<tr><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || `<tr><td colspan="3">${escapeHtml(empty)}</td></tr>`}
              </tbody></table>
              <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard" style="margin-top:12px">${escapeHtml(this.pack.bookCta)}</button>
            </div>
          </section>`;
      }
      if (role === 'trainer') {
        const packId = (this.pack.id || '').toLowerCase();
        const scheduleTitle =
          packId === 'field' ? "Today's jobs" : packId === 'education' ? "Today's classes" : "Today's schedule";
        const memberLabel = packId === 'field' ? 'Assigned customers' : 'Assigned members';
        return `
          <section class="app-shell__page">
            <div class="app-shell__kpi-grid">
              <article class="app-shell__kpi"><span>${escapeHtml(scheduleTitle)}</span><strong>${dash.todayBookings}</strong></article>
              <article class="app-shell__kpi"><span>${escapeHtml(memberLabel)}</span><strong>${dash.activeCustomers}</strong></article>
            </div>
            <div class="app-shell__panel"><h3>${escapeHtml(scheduleTitle)}</h3>
              <table class="app-shell__table"><tbody>
                ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td></tr>`).join('') || '<tr><td colspan="3">No classes scheduled today.</td></tr>'}
              </tbody></table>
            </div>
          </section>`;
      }
      const memberCol = this.pack.customerSingular || 'Customer';
      const quickActions = renderAdminQuickActions(this.pack);
      return `
        <section class="app-shell__page">
          ${this.renderAdminOnboardingCard(true)}
          <div class="app-shell__kpi-grid">
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.today)}</span><strong>${dash.todayBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.pending)}</span><strong>${dash.pendingBookings}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.customers)}</span><strong>${dash.activeCustomers}</strong></article>
            <article class="app-shell__kpi"><span>${escapeHtml(kpis.revenue)}</span><strong>${formatCurrency(dash.monthlyRevenue)}</strong></article>
          </div>
          ${quickActions}
          <div class="app-shell__panel">
            <h3>Recent ${escapeHtml((this.pack.bookingPlural || 'bookings').toLowerCase())}</h3>
            <table class="app-shell__table"><thead><tr><th>${escapeHtml(memberCol)}</th><th>Service</th><th>When</th><th>Status</th></tr></thead><tbody>
              ${bookings.map((b) => `<tr><td>${escapeHtml(b.customer)}</td><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="4">No bookings yet.</td></tr>'}
            </tbody></table>
          </div>
        </section>`;
    }

    renderMembers() {
      const customers = this.state.customers || [];
      const title = this.pack.customerPlural || 'Members';
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(title)}</h3>
        <table class="app-shell__table"><thead><tr><th>Name</th><th>Email</th><th>Phone</th></tr></thead><tbody>
        ${customers.map((c) => `<tr><td>${escapeHtml(c.name)}</td><td>${escapeHtml(c.email)}</td><td>${escapeHtml(c.phone)}</td></tr>`).join('') || '<tr><td colspan="3">No members yet.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderTrainers() {
      const packId = (this.pack.id || 'business').toLowerCase();
      const staffLabel = this.pack.staffPlural || 'Team';
      const stylists = this._verticalStylists || [];
      if ((packId === 'beauty' || packId === 'fitness') && stylists.length) {
        const rosterHint =
          packId === 'beauty'
            ? 'Staff shown on the booking wizard. Multi-location roster changes are available on Scale.'
            : 'Trainers shown on the booking wizard. Assignments sync from your tenant API.';
        return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(staffLabel)}</h3>
          <p class="app-shell__muted">${escapeHtml(rosterHint)}</p>
          <table class="app-shell__table"><thead><tr><th>Name</th><th>Specialty</th><th>Status</th></tr></thead><tbody>
          ${stylists.map((s) => `<tr><td>${escapeHtml(s.name)}</td><td>${escapeHtml(s.specialty || '—')}</td><td>${s.active === false ? 'Inactive' : 'Active'}</td></tr>`).join('')}
          </tbody></table></div></section>`;
      }
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(staffLabel)} roster</h3><p>Manage schedules, certifications, and assignments from here.</p>
        <ul class="app-shell__feature-list"><li>Assign clients to staff</li><li>Track certifications & renewals</li><li>Shift scheduling</li><li>Performance metrics</li></ul></div></section>`;
    }

    renderClasses() {
      const services = this.runtime.listServices();
      const role = this.runtime.getSession().user?.role || 'customer';
      const packId = (this.pack.id || 'business').toLowerCase();
      const isRetailShopper = packId === 'retail' && role === 'customer';
      const canEdit = this.runtime.isAdminRole(role) || role === 'owner' || this.runtime.isTrainerRole(role);
      const title = packId === 'food' ? 'Menu' : packId === 'retail' ? 'Catalog' : 'Classes & services';
      const lede = canEdit
        ? '<p class="app-shell__lede">Prices and names sync to your public website automatically after you save.</p>'
        : '';
      return `<section class="app-shell__page"><h3 style="margin-bottom:12px">${escapeHtml(title)}</h3>${lede}<div class="app-shell__service-grid">
        ${services.map((s) => {
          if (canEdit) {
            return `<article class="app-shell__service-card app-shell__service-card--edit">
              <form data-form="edit-service" data-service-id="${escapeHtml(s.id)}">
                <label class="app-shell__field"><span>Service name</span><input name="name" required value="${escapeHtml(s.name)}" /></label>
                <label class="app-shell__field"><span>Price (INR)</span><input name="price" type="number" min="0" step="1" required value="${Number(s.price || 0)}" /></label>
                <label class="app-shell__field"><span>Duration (minutes)</span><input name="durationMin" type="number" min="5" step="5" value="${Number(s.durationMin || 30)}" /></label>
                <label class="app-shell__field app-shell__field--checkbox"><span>Show on website</span><input name="active" type="checkbox" ${s.active !== false ? 'checked' : ''} /></label>
                <button type="submit" class="app-shell__btn app-shell__btn--primary">Save service</button>
              </form>
            </article>`;
          }
          return `<article class="app-shell__service-card"><h4>${escapeHtml(s.name)}</h4><p>${s.durationMin || 0} min · ${formatCurrency(s.price)}</p>
          ${isRetailShopper ? `<button type="button" class="app-shell__btn app-shell__btn--secondary" data-action="add-catalog-item" data-item-name="${escapeHtml(s.name)}" data-item-price="${s.price}" data-item-sku="${escapeHtml(s.id || s.name)}">Add to cart</button>` : ''}
        </article>`;
        }).join('') || '<p>No items configured.</p>'}
      </div></section>`;
    }

    renderBookings() {
      const role = this.runtime.getSession().user?.role || 'customer';
      const isStaff = this.runtime.isAdminRole(role) || this.runtime.isTrainerRole(role);
      const bookings = this.runtime.listBookings();
      const title = isStaff ? 'All appointments' : 'My appointments';
      if (!isStaff) {
        return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(title)}</h3>
          <table class="app-shell__table"><thead><tr><th>Service</th><th>When</th><th>Amount</th><th>Status</th></tr></thead><tbody>
          ${bookings.map((b) => `<tr><td>${escapeHtml(b.serviceName)}</td><td>${formatDate(b.start)}</td><td>${formatCurrency(b.amount)}</td><td>${escapeHtml(b.status)}</td></tr>`).join('') || '<tr><td colspan="4">No appointments yet. Book one from the homepage.</td></tr>'}
          </tbody></table>
          <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="book-wizard" style="margin-top:16px">Book appointment</button>
          </div></section>`;
      }
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(title)}</h3>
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
      const testMode = (config.razorpayMode || 'test') === 'test';
      if (!isAdmin && !this.runtime.isTrainerRole(role)) {
        return `<section class="app-shell__page app-shell__page--settings">
          <div class="app-shell__panel">
            <h3>Preferences</h3>
            <form data-form="account-settings" class="app-shell__form-grid app-shell__form-grid--compact">
              <label class="app-shell__field app-shell__field--full"><span>Display theme</span>
                <select name="theme">
                  <option value="dark"${theme === 'dark' ? ' selected' : ''}>Dark</option>
                  <option value="light"${theme === 'light' ? ' selected' : ''}>Light</option>
                </select>
              </label>
              <div class="app-shell__form-actions app-shell__field--full">
                <button type="submit" class="app-shell__btn app-shell__btn--primary">Save preferences</button>
              </div>
            </form>
          </div>
          <div class="app-shell__panel">
            <h3>Payments</h3>
            <p class="app-shell__muted">${testMode ? 'Checkout runs in Razorpay test mode when you book or subscribe to a package.' : 'Live Razorpay checkout is enabled for bookings and memberships.'}</p>
          </div>
          <div class="app-shell__panel">
            <h3>Support</h3>
            <p class="app-shell__muted">Need help? Use Book appointment from the menu or contact the business from the website.</p>
            ${config.privacyPolicyUrl ? `<p class="app-shell__muted app-shell__legal"><a href="${escapeHtml(config.privacyPolicyUrl)}" target="_blank" rel="noopener">Privacy policy</a>${config.termsUrl ? ` · <a href="${escapeHtml(config.termsUrl)}" target="_blank" rel="noopener">Terms</a>` : ''}</p>` : ''}
          </div>
        </section>`;
      }
      const branding = this.state.branding || {};
      const services = this.state.services || [];
      const serviceImageRows = services.map((svc) => {
        const img = (branding.serviceImages && branding.serviceImages[svc.id]) || svc.imageUrl || '';
        return `<div class="app-shell__service-media" data-service-id="${escapeHtml(svc.id)}">
          <strong>${escapeHtml(svc.name || svc.id)}</strong>
          ${img ? `<img src="${escapeHtml(img)}" alt="" class="app-shell__media-preview" />` : ''}
          <input type="file" accept="image/*" data-media-target="service" data-service-id="${escapeHtml(svc.id)}" />
          <input type="url" name="imageUrl" value="${escapeHtml(img)}" placeholder="Or paste image URL" />
          <button type="button" class="app-shell__btn app-shell__btn--secondary" data-action="save-service-image" data-service-id="${escapeHtml(svc.id)}">Save service photo</button>
        </div>`;
      }).join('');
      return `<section class="app-shell__page">
        ${isAdmin ? this.renderAdminOnboardingCard(true) : ''}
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
        </div>
        ${isAdmin ? `<div class="app-shell__panel"><h3>Business branding &amp; photos (admin)</h3>
          <form data-form="branding-settings" class="app-shell__form-grid">
            <label>App display name<input name="appName" value="${escapeHtml(branding.appName || config.appName || '')}" /></label>
            <label>Logo URL<input name="logoUrl" value="${escapeHtml(branding.logoUrl || '')}" placeholder="https://..." /></label>
            <label>Upload logo<input type="file" accept="image/*" data-media-target="logo" /></label>
            <label>Hero / cover image URL<input name="heroImageUrl" value="${escapeHtml(branding.heroImageUrl || '')}" placeholder="https://..." /></label>
            <label>Upload hero image<input type="file" accept="image/*" data-media-target="hero" /></label>
            <label>Business profile photo URL<input name="profileImageUrl" value="${escapeHtml(branding.profileImageUrl || '')}" placeholder="https://..." /></label>
            <label>Upload profile photo<input type="file" accept="image/*" data-media-target="profile" /></label>
            <label>Primary brand color<input name="primaryColor" type="color" value="${escapeHtml(branding.primaryColor || config.brandColor || '#7c3aed')}" /></label>
            <label>Custom domain<input name="customDomain" value="${escapeHtml(branding.customDomain || '')}" placeholder="yourbrand.com" /></label>
            <button type="submit" class="app-shell__btn app-shell__btn--primary">Save branding</button>
          </form>
          <div class="app-shell__panel-sub"><h4>Service photos</h4>${serviceImageRows || '<p class="app-shell__muted">No services yet.</p>'}</div>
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
      const config = this.runtime.getConfig();
      const role = this.runtime.getSession().user?.role || 'customer';
      const isOwner = this.runtime.isAdminRole(role) || role === 'owner';
      const testMode = (config.razorpayMode || 'test') === 'test';
      const payLabel = testMode ? 'Subscribe (test checkout)' : 'Subscribe with Razorpay';
      const adminEdit = isOwner
        ? `<div class="app-shell__panel"><h3>Edit membership plans</h3><p class="app-shell__muted">Checkout and your website pricing section use these amounts.</p>
        <div class="app-shell__plans-grid app-shell__plans-grid--edit">
        ${plans.map((p) => `<article class="app-shell__plan-card app-shell__plan-card--edit">
          <form data-form="edit-package" data-package-id="${escapeHtml(p.entityId || p.id)}">
            <label class="app-shell__field"><span>Plan name</span><input name="name" required value="${escapeHtml(p.name)}" /></label>
            <label class="app-shell__field"><span>Price (INR)</span><input name="price" type="number" min="0" required value="${Number(p.price || 0)}" /></label>
            <label class="app-shell__field"><span>Period label</span><input name="periodLabel" value="${escapeHtml(p.periodLabel || '/month')}" placeholder="/month" /></label>
            <label class="app-shell__field app-shell__field--checkbox"><span>Highlight as popular</span><input name="popular" type="checkbox" ${p.popular ? 'checked' : ''} /></label>
            <label class="app-shell__field app-shell__field--full"><span>Features (one per line)</span><textarea name="features" rows="3">${escapeHtml((p.features || []).join('\n'))}</textarea></label>
            <button type="submit" class="app-shell__btn app-shell__btn--primary">Save plan</button>
          </form>
        </article>`).join('')}
        </div></div>`
        : '';
      return `<section class="app-shell__page app-shell__page--packages">
        ${adminEdit}
        <p class="app-shell__lede">Membership plans for ${escapeHtml(config.appName || 'your business')}. ${testMode ? 'Razorpay test mode — no real charges.' : 'Secure UPI, cards & netbanking via Razorpay.'}</p>
        <div class="app-shell__plans-grid">
        ${plans.map((p) => `<article class="app-shell__plan-card${p.popular ? ' is-popular' : ''}">
          ${p.popular ? '<span class="app-shell__plan-badge">Most popular</span>' : ''}
          <h3>${escapeHtml(p.name)}</h3>
          <p class="app-shell__plan-price">${formatCurrency(p.price)}<small>${escapeHtml(p.periodLabel || '/month')}</small></p>
          <ul class="app-shell__plan-features">${(p.features || []).map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>
          <button type="button" class="app-shell__btn app-shell__btn--primary app-shell__btn--block" data-action="checkout-plan" data-plan-id="${escapeHtml(p.id)}">${payLabel}</button>
        </article>`).join('')}
      </div></section>`;
    }

    renderProfile() {
      const user = this.runtime.getSession().user || {};
      const avatar = user.avatarUrl || '';
      const config = this.runtime.getConfig();
      const legal = config.privacyPolicyUrl ? `<p class="app-shell__muted app-shell__legal"><a href="${escapeHtml(config.privacyPolicyUrl)}" target="_blank" rel="noopener">Privacy</a> · <a href="${escapeHtml(config.termsUrl || '#')}" target="_blank" rel="noopener">Terms</a></p>` : '';
      const initials = (user.name || user.email || 'U').replace(/[^a-zA-Z0-9]/g, '').slice(0, 2).toUpperCase();
      return `<section class="app-shell__page app-shell__page--profile">
        <div class="app-shell__panel app-shell__profile-card">
          <div class="app-shell__profile-header">
            <button type="button" class="app-shell__profile-avatar app-shell__profile-avatar--editable" data-action="pick-profile-photo" title="Change photo">
              ${avatar ? `<img src="${escapeHtml(avatar)}" alt="" />` : escapeHtml(initials)}
            </button>
            <input type="file" accept="image/jpeg,image/png,image/webp" data-profile-photo-input hidden />
            <div>
              <h3>${escapeHtml(user.name || 'Your profile')}</h3>
              <p class="app-shell__muted">Tap your photo to upload a new picture (JPG, PNG, WebP).</p>
            </div>
          </div>
          <form data-form="profile-edit" class="app-shell__form-grid app-shell__form-grid--profile">
            <label class="app-shell__field"><span>Full name</span><input name="name" required value="${escapeHtml(user.name || '')}" autocomplete="name" /></label>
            <label class="app-shell__field"><span>Phone</span><input name="phone" type="tel" value="${escapeHtml(user.phone || '')}" placeholder="+91" autocomplete="tel" /></label>
            <label class="app-shell__field app-shell__field--full"><span>Email</span><input name="email" type="email" required value="${escapeHtml(user.email || '')}" autocomplete="email" /></label>
            <label class="app-shell__field"><span>Account type</span><input value="${escapeHtml(user.role || 'customer')}" disabled /></label>
            <div class="app-shell__form-actions app-shell__field--full">
              <button type="submit" class="app-shell__btn app-shell__btn--primary">Save changes</button>
              <button type="button" class="app-shell__btn app-shell__btn--secondary" data-action="delete-account">Delete account</button>
            </div>
          </form>
          ${legal}
        </div>
      </section>`;
    }

    renderOrders() {
      const role = this.runtime.getSession().user?.role || 'customer';
      const isCustomer = role === 'customer';
      const orders = this._verticalOrders || [];
      const packId = (this.pack.id || '').toLowerCase();
      if (isCustomer) {
        const title = packId === 'retail' ? 'My orders' : 'My orders & takeaway';
        return `<section class="app-shell__page"><div class="app-shell__panel"><h3>${escapeHtml(title)}</h3>
          <table class="app-shell__table"><thead><tr><th>Order</th><th>Items</th><th>Total</th><th>Status</th></tr></thead><tbody>
          ${orders.map((o) => `<tr><td>${escapeHtml(o.orderId || o.id)}</td><td>${(o.items || []).map((i) => escapeHtml(i.name || i.sku || 'Item')).join(', ') || escapeHtml(o.table || '—')}</td><td>${formatCurrency(o.total)}</td><td>${escapeHtml(o.status || o.kitchenStatus || 'pending')}</td></tr>`).join('') || '<tr><td colspan="4">No orders yet.</td></tr>'}
          </tbody></table></div></section>`;
      }
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Orders (POS)</h3>
        <form data-form="new-order" class="app-shell__form-grid">
          <label>Table<input name="table" placeholder="T1" /></label>
          <label>Item<input name="item" placeholder="Menu item" required /></label>
          <label>Price (INR)<input name="price" type="number" value="299" /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Create order</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>Order</th><th>Table</th><th>Total</th><th>Kitchen</th></tr></thead><tbody>
        ${orders.map((o) => `<tr><td>${escapeHtml(o.orderId || o.id)}</td><td>${escapeHtml(o.table || '')}</td><td>${formatCurrency(o.total)}</td><td>${escapeHtml(o.kitchenStatus || o.status)}</td></tr>`).join('') || '<tr><td colspan="4">No orders yet.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderKitchen() {
      const orders = (this._verticalOrders || []).filter((o) => o.type === 'food' || o.kitchenStatus);
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Kitchen (KOT)</h3>
        <table class="app-shell__table"><thead><tr><th>Order</th><th>Items</th><th>Status</th><th>Action</th></tr></thead><tbody>
        ${orders.map((o) => `<tr><td>${escapeHtml(o.orderId || o.id)}</td><td>${(o.items || []).map((i) => escapeHtml(i.name)).join(', ') || '—'}</td>
          <td>${escapeHtml(o.kitchenStatus || 'queued')}</td>
          <td><button type="button" class="app-shell__btn app-shell__btn--secondary" data-kitchen-advance="${escapeHtml(o.orderId || o.id)}">Mark preparing</button></td></tr>`).join('') || '<tr><td colspan="4">No kitchen tickets.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderCart() {
      const cart = this._verticalCart || { items: [], total: 0 };
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Cart & Checkout</h3>
        <form data-form="add-cart" class="app-shell__form-grid">
          <label>Product<input name="name" required placeholder="Product name" /></label>
          <label>SKU<input name="sku" placeholder="SKU-001" /></label>
          <label>Price<input name="price" type="number" value="499" /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Add to cart</button>
        </form>
        <p style="margin-top:12px">Total: <strong>${formatCurrency(cart.total)}</strong></p>
        <button type="button" class="app-shell__btn app-shell__btn--primary" data-action="checkout-cart">Checkout</button>
        <ul>${(cart.items || []).map((i) => `<li>${escapeHtml(i.name)} × ${i.qty || 1} — ${formatCurrency(i.price)}</li>`).join('') || '<li>Cart empty</li>'}</ul>
      </div></section>`;
    }

    renderInventory() {
      const items = this._verticalInventory || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Inventory</h3>
        <form data-form="upsert-inventory" class="app-shell__form-grid">
          <label>SKU<input name="sku" required /></label><label>Name<input name="name" required /></label>
          <label>Qty<input name="quantity" type="number" value="10" /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Save SKU</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>SKU</th><th>Name</th><th>Qty</th></tr></thead><tbody>
        ${items.map((i) => `<tr><td>${escapeHtml(i.sku)}</td><td>${escapeHtml(i.name)}</td><td>${escapeHtml(i.quantity)}</td></tr>`).join('') || '<tr><td colspan="3">No inventory.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderEnrollments() {
      const rows = this._verticalEnrollments || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Enrollments</h3>
        <form data-form="new-enrollment" class="app-shell__form-grid">
          <label>Student name<input name="studentName" required /></label>
          <label>Email<input name="email" type="email" required /></label>
          <label>Course ID<input name="courseId" placeholder="svc-batch" /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Enroll</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>Student</th><th>Batch</th><th>Status</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td>${escapeHtml(r.studentName)}</td><td>${escapeHtml(r.batch)}</td><td>${escapeHtml(r.status)}</td></tr>`).join('') || '<tr><td colspan="3">No enrollments.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderJobs() {
      const jobs = this._verticalJobs || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Dispatch board</h3>
        <form data-form="new-job" class="app-shell__form-grid">
          <label>Service<input name="serviceType" required /></label>
          <label>Address<input name="address" required /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Create job</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>Job</th><th>Address</th><th>Status</th><th></th></tr></thead><tbody>
        ${jobs.map((j) => `<tr><td>${escapeHtml(j.jobId || j.id)}</td><td>${escapeHtml(j.address)}</td><td>${escapeHtml(j.status)}</td>
          <td>${j.status === 'open' ? `<button type="button" data-dispatch-job="${escapeHtml(j.jobId || j.id)}" class="app-shell__btn app-shell__btn--secondary">Dispatch</button>` : '—'}</td></tr>`).join('') || '<tr><td colspan="4">No jobs.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderConsent() {
      const rows = this._verticalConsents || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Patient consent (HIPAA-ready)</h3>
        <form data-form="record-consent" class="app-shell__form-grid">
          <label>Patient name<input name="patientName" required /></label>
          <label><input type="checkbox" name="consentGiven" checked /> I consent to treatment data processing</label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Record consent</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>Patient</th><th>Purpose</th><th>Recorded</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td>${escapeHtml(r.patientName)}</td><td>${escapeHtml(r.purpose)}</td><td>${escapeHtml(r.recordedAt || r.createdAt)}</td></tr>`).join('') || '<tr><td colspan="3">No consents recorded.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderCrm() {
      const leads = this._verticalLeads || [];
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Leads (CRM)</h3>
        <form data-form="new-lead" class="app-shell__form-grid">
          <label>Name<input name="name" required /></label>
          <label>Email<input name="email" type="email" /></label>
          <label>Phone<input name="phone" /></label>
          <button type="submit" class="app-shell__btn app-shell__btn--primary">Add lead</button>
        </form>
        <table class="app-shell__table" style="margin-top:16px"><thead><tr><th>Name</th><th>Email</th><th>Source</th></tr></thead><tbody>
        ${leads.map((l) => `<tr><td>${escapeHtml(l.name)}</td><td>${escapeHtml(l.email)}</td><td>${escapeHtml(l.source || 'web')}</td></tr>`).join('') || '<tr><td colspan="3">No leads.</td></tr>'}
        </tbody></table></div></section>`;
    }

    renderMaps() {
      return `<section class="app-shell__page"><div class="app-shell__panel"><h3>Live map</h3>
        <p>Field operations map integrates with Amazon Location when Maps feature is enabled on your plan.</p>
        <p class="app-shell__muted">Technician GPS tracking requires Scale plan + mobile app location permissions.</p></div></section>`;
    }

    async loadVerticalData() {
      const packId = (this.pack.id || 'business').toLowerCase();
      try {
        this._feedItems = await this.runtime.getFeed();
      } catch {
        this._feedItems = [];
      }
      try {
        if (packId === 'food' || packId === 'retail') {
          this._verticalOrders = await this.runtime.getOrders();
        }
        if (packId === 'retail') {
          this._verticalCart = await this.runtime.getCart();
          this._verticalInventory = await this.runtime.getInventory();
        }
        if (packId === 'education') this._verticalEnrollments = await this.runtime.getEnrollments();
        if (packId === 'field') this._verticalJobs = await this.runtime.getJobs();
        if (packId === 'healthcare') this._verticalConsents = await this.runtime.getConsents();
        if (packId === 'real_estate' || packId === 'business') this._verticalLeads = await this.runtime.getCrmLeads();
        if (packId === 'beauty' || packId === 'fitness') this._verticalStylists = await this.runtime.getStylists();
      } catch { /* vertical APIs optional until tenant provisioned */ }
    }

    renderWizard() {
      const services = this.runtime.listServices();
      const step = this.wizardStep;
      const flow = this.pack.bookFlow || 'appointment';
      const staffLabel = (this.pack.staffSingular || 'Stylist').toLowerCase();
      const serviceLabel = flow === 'reservation' ? 'dining option' : (this.pack.serviceSingular || 'service').toLowerCase();
      let body = '';
      if (step === 0) {
        body = `<h3>1. Choose a ${escapeHtml(serviceLabel)}</h3><div class="app-shell__service-grid">
          ${services.map((s) => `<button type="button" class="app-shell__service-card" data-wizard-service="${s.id}" data-service-name="${escapeHtml(s.name)}" data-service-price="${s.price}"><h4>${escapeHtml(s.name)}</h4><p>${formatCurrency(s.price)} · ${s.durationMin || 30} min</p></button>`).join('') || '<p>No services configured yet.</p>'}
        </div>`;
      } else if (step === 1) {
        body = `<h3>2. Choose your ${escapeHtml(staffLabel)}</h3><div class="app-shell__service-grid">
          ${(this.wizardStylists || []).map((s) => `<button type="button" class="app-shell__service-card" data-wizard-stylist="${s.id}" data-stylist-name="${escapeHtml(s.name)}"><h4>${escapeHtml(s.name)}</h4><p>${escapeHtml(s.specialty || this.pack.staffSingular || 'Staff')}</p></button>`).join('') || `<p>Loading ${escapeHtml(staffLabel)}…</p>`}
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
        const withLabel = flow === 'reservation' ? 'hosted by' : 'with';
        body = `<h3>4. Confirm & pay deposit</h3>
          <p><strong>${escapeHtml(this.wizardDraft.serviceName)}</strong> ${withLabel} ${escapeHtml(this.wizardDraft.stylistName || staffLabel)}</p>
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
      const fallback = [{ id: 'any', name: `Any available ${(this.pack.staffSingular || 'staff').toLowerCase()}`, specialty: 'general' }];
      try {
        this.wizardStylists = await this.runtime.getStylists();
      } catch {
        this.wizardStylists = fallback;
      }
      if (!this.wizardStylists || !this.wizardStylists.length) {
        this.wizardStylists = fallback;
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
        const el = e.target.closest(
          '[data-view],[data-action],[data-role],[data-wizard-service],[data-wizard-stylist],[data-wizard-slot],[data-plan-id],[data-kitchen-advance],[data-dispatch-job],[data-oauth],[data-auth-mode]',
        );
        if (!el) return;
        if (el.dataset.view) {
          this.view = el.dataset.view;
          await this.loadVerticalData();
          this.render();
          this.bind();
          return;
        }
        if (el.dataset.oauth) {
          try {
            if (this.view === 'booking-wizard') {
              global.ZapporaProductionSiteBridge?.setPendingView?.('booking-wizard');
            }
            await this.runtime.signInWithProvider(el.dataset.oauth);
          } catch (err) {
            this.loginError = err.message || 'Social sign-in failed';
            this.render(); this.bind();
          }
          return;
        }
        if (el.dataset.authMode) { this.authMode = el.dataset.authMode; this.loginError = ''; this.render(); this.bind(); return; }
        if (el.dataset.action === 'logout') {
          this.runtime.logout();
          global.ZapporaProductionAppShell?.close?.();
          global.ZapporaProductionSiteBridge?.updateAuthUi?.();
          return;
        }
        if (el.dataset.action === 'pick-profile-photo') {
          const input = this.root.querySelector('[data-profile-photo-input]');
          input?.click();
          return;
        }
        if (el.dataset.action === 'feed-open-view' && el.dataset.feedView) {
          this.view = el.dataset.feedView;
          this.render();
          this.bind();
          return;
        }
        if (el.dataset.action === 'book-wizard') {
          if ((this.pack.bookFlow || 'appointment') === 'shop') {
            this.view = 'classes';
            this.render();
            this.bind();
            return;
          }
          this.view = 'booking-wizard';
          this.wizardStep = 0;
          this.wizardDraft = {};
          this.render();
          this.bind();
          return;
        }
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
          if (!plan) {
            this.toast('Plan not found', 'error');
            return;
          }
          this.toast('Opening secure checkout…', 'info');
          try {
            await this.runtime.checkoutPlan(planId, plan);
            this.toast(`Subscribed to ${plan.name}!`, 'success');
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Payment failed', 'error');
          }
          return;
        }
        if (el.dataset.kitchenAdvance) {
          try {
            await this.runtime.updateKitchen(el.dataset.kitchenAdvance, 'preparing');
            this.toast('Kitchen status updated', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (el.dataset.dispatchJob) {
          try {
            await this.runtime.dispatchJob(el.dataset.dispatchJob, { technicianId: 'tech-1' });
            this.toast('Job dispatched', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (el.dataset.action === 'checkout-cart') {
          try {
            const session = this.runtime.getSession();
            await this.runtime.checkoutCart(session.user?.email || session.user?.id);
            this.toast('Checkout complete', 'success');
            await this.loadVerticalData();
            this.view = 'orders';
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (el.dataset.action === 'add-catalog-item') {
          try {
            await this.runtime.addToCart({
              name: el.dataset.itemName,
              price: Number(el.dataset.itemPrice || 0),
              sku: el.dataset.itemSku,
              qty: 1,
            });
            this.toast('Added to cart', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (el.dataset.action === 'delete-account') {
          if (!global.confirm('Delete your account and data? This cannot be undone.')) return;
          try {
            await this.runtime.deleteAccount();
            this.runtime.logout();
            this.toast('Account deleted', 'success');
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
      };
      this.root.onchange = async (e) => {
        const photoInput = e.target.closest('[data-profile-photo-input]');
        if (photoInput?.files?.[0]) {
          const file = photoInput.files[0];
          try {
            this.toast('Uploading photo…', 'info');
            const url = await this.runtime.uploadMediaFile(file, 'avatar');
            await this.runtime.updateProfile({ avatarUrl: url });
            this.toast('Profile photo updated', 'success');
            photoInput.value = '';
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Photo upload failed', 'error');
          }
          return;
        }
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
          const email = (form.querySelector('[name="email"]')?.value || '').trim();
          const password = form.querySelector('[name="password"]')?.value || '';
          const submitBtn = form.querySelector('button[type="submit"]');
          if (submitBtn) submitBtn.disabled = true;
          try {
            await this.runtime.signIn(email, password);
            this.loginError = '';
            const role = this.runtime.getSession().user?.role || 'customer';
            const bridge = global.ZapporaProductionSiteBridge;
            if (this.runtime.isAdminRole(role) || this.runtime.isTrainerRole(role)) {
              this.view = 'dashboard';
              this.render();
              this.bind();
              await this.refresh();
              bridge?.afterAuthSuccess?.(true);
            } else {
              global.ZapporaProductionAppShell?.close?.();
              bridge?.afterAuthSuccess?.(false);
            }
          } catch (err) {
            this.loginError = err.message || 'Log in failed';
            this.render(); this.bind();
          } finally {
            if (submitBtn) submitBtn.disabled = false;
          }
          return;
        }
        if (form.dataset.form === 'signup') {
          e.preventDefault();
          const name = (form.querySelector('[name="name"]')?.value || '').trim();
          const email = (form.querySelector('[name="email"]')?.value || '').trim();
          const password = form.querySelector('[name="password"]')?.value || '';
          const submitBtn = form.querySelector('button[type="submit"]');
          if (submitBtn) submitBtn.disabled = true;
          try {
            await this.runtime.signUp(email, password, name, 'customer');
            if (!this.runtime.getSession().authenticated) {
              await this.runtime.signIn(email, password);
            }
            if (!this.runtime.getSession().authenticated) {
              throw new Error('Account created. Please sign in with your email and password.');
            }
            this.loginError = '';
            this.authMode = 'login';
            const role = this.runtime.getSession().user?.role || 'customer';
            const bridge = global.ZapporaProductionSiteBridge;
            if (this.runtime.isAdminRole(role) || this.runtime.isTrainerRole(role)) {
              this.view = 'dashboard';
              this.render();
              this.bind();
              await this.refresh();
              bridge?.afterAuthSuccess?.(true);
            } else {
              global.ZapporaProductionAppShell?.close?.();
              bridge?.afterAuthSuccess?.(false);
            }
          } catch (err) {
            this.loginError = err.message || 'Sign up failed';
            this.render(); this.bind();
          } finally {
            if (submitBtn) submitBtn.disabled = false;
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
            const session = this.runtime.getSession();
            await this.runtime.createBooking({
              serviceId: this.wizardDraft.serviceId,
              serviceName: this.wizardDraft.serviceName,
              stylistId: this.wizardDraft.stylistId,
              stylistName: this.wizardDraft.stylistName,
              customer: this.wizardDraft.name,
              customerEmail: session.user?.email || '',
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
          const nameInput = form.querySelector('[name="name"]');
          const phoneInput = form.querySelector('[name="phone"]');
          const emailInput = form.querySelector('[name="email"]');
          try {
            await this.runtime.updateProfile({
              name: (nameInput?.value || '').trim(),
              phone: (phoneInput?.value || '').trim(),
              email: (emailInput?.value || '').trim(),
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
        if (form.dataset.form === 'new-order') {
          e.preventDefault();
          try {
            await this.runtime.createOrder({
              table: form.table.value,
              items: [{ name: form.item.value, price: Number(form.price.value), qty: 1 }],
            });
            this.toast('Order created', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'add-cart') {
          e.preventDefault();
          try {
            await this.runtime.addToCart({ name: form.name.value, sku: form.sku.value, price: Number(form.price.value), qty: 1 });
            this.toast('Added to cart', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'upsert-inventory') {
          e.preventDefault();
          try {
            await this.runtime.upsertInventory({ sku: form.sku.value, name: form.name.value, quantity: Number(form.quantity.value) });
            this.toast('Inventory saved', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'new-enrollment') {
          e.preventDefault();
          try {
            await this.runtime.createEnrollment({
              studentName: form.studentName.value,
              email: form.email.value,
              courseId: form.courseId.value,
            });
            this.toast('Enrolled', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'new-job') {
          e.preventDefault();
          try {
            await this.runtime.createJob({ serviceType: form.serviceType.value, address: form.address.value });
            this.toast('Job created', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'record-consent') {
          e.preventDefault();
          try {
            await this.runtime.recordConsent({
              patientName: form.patientName.value,
              consentGiven: form.consentGiven.checked,
              purpose: 'treatment',
            });
            this.toast('Consent recorded', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'new-lead') {
          e.preventDefault();
          try {
            await this.runtime.createCrmLead({
              name: form.name.value,
              email: form.email.value,
              phone: form.phone.value,
              source: 'dashboard',
            });
            this.toast('Lead added', 'success');
            await this.loadVerticalData();
            this.render();
            this.bind();
          } catch (err) { this.toast(err.message, 'error'); }
          return;
        }
        if (form.dataset.form === 'edit-service') {
          e.preventDefault();
          const serviceId = form.dataset.serviceId;
          try {
            await this.runtime.updateService(serviceId, {
              name: form.name.value.trim(),
              price: Number(form.price.value),
              durationMin: Number(form.durationMin.value) || 30,
              active: Boolean(form.active?.checked),
            });
            this.toast('Service saved — website updated', 'success');
            global.ZapporaProductionSiteBridge?.hydrateMarketingCatalog?.();
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Could not save service', 'error');
          }
          return;
        }
        if (form.dataset.form === 'edit-package') {
          e.preventDefault();
          const packageId = form.dataset.packageId;
          const features = (form.features?.value || '').split('\n').map((l) => l.trim()).filter(Boolean);
          try {
            await this.runtime.updatePackage(packageId, {
              name: form.name.value.trim(),
              price: Number(form.price.value),
              periodLabel: form.periodLabel.value.trim() || '/month',
              popular: Boolean(form.popular?.checked),
              features,
            });
            this.toast('Plan saved — website updated', 'success');
            global.ZapporaProductionSiteBridge?.hydrateMarketingCatalog?.();
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Could not save plan', 'error');
          }
          return;
        }
        if (form.dataset.form === 'branding-settings') {
          e.preventDefault();
          try {
            await this.runtime.updateBranding({
              appName: form.appName.value.trim(),
              logoUrl: form.logoUrl.value.trim(),
              heroImageUrl: form.heroImageUrl.value.trim(),
              profileImageUrl: form.profileImageUrl.value.trim(),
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

      this.root.querySelectorAll('input[data-media-target]').forEach((input) => {
        input.onchange = async () => {
          const file = input.files && input.files[0];
          if (!file) return;
          const target = input.dataset.mediaTarget;
          try {
            this.toast('Uploading image…', 'info');
            const purpose = target === 'avatar' ? 'profile' : target;
            const url = await this.runtime.uploadMediaFile(file, purpose);
            if (target === 'avatar') {
              await this.runtime.updateProfile({ avatarUrl: url });
            } else if (target === 'service') {
              const serviceId = input.dataset.serviceId;
              const row = input.closest('[data-service-id]');
              const urlInput = row?.querySelector('input[name="imageUrl"]');
              if (urlInput) urlInput.value = url;
              await this.runtime.updateService(serviceId, { imageUrl: url });
              const branding = await this.runtime.getBranding();
              const serviceImages = { ...(branding.serviceImages || {}), [serviceId]: url };
              await this.runtime.updateBranding({ serviceImages });
            } else {
              const form = input.closest('form');
              const fieldMap = { logo: 'logoUrl', hero: 'heroImageUrl', profile: 'profileImageUrl' };
              const field = fieldMap[target];
              if (form && field && form.elements[field]) form.elements[field].value = url;
            }
            this.toast('Image uploaded', 'success');
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Upload failed', 'error');
          }
        };
      });

      this.root.querySelectorAll('[data-action="save-service-image"]').forEach((btn) => {
        btn.onclick = async () => {
          const serviceId = btn.dataset.serviceId;
          const row = btn.closest('[data-service-id]');
          const url = row?.querySelector('input[name="imageUrl"]')?.value?.trim();
          if (!url) return this.toast('Enter or upload an image first', 'error');
          try {
            await this.runtime.updateService(serviceId, { imageUrl: url });
            const branding = await this.runtime.getBranding();
            const serviceImages = { ...(branding.serviceImages || {}), [serviceId]: url };
            await this.runtime.updateBranding({ serviceImages });
            this.toast('Service photo saved', 'success');
            await this.refresh();
          } catch (err) {
            this.toast(err.message || 'Could not save service photo', 'error');
          }
        };
      });
    }
  }

  function open(options) {
    document.body.classList.add('zp-shell-open');
    let overlay = document.getElementById(OVERLAY_ID);
    if (!overlay) {
      overlay = document.createElement('div');
      overlay.id = OVERLAY_ID;
      overlay.innerHTML = `<div class="zp-shell-backbar"><button type="button" data-action="close-shell">← Back to website</button><span>Production App</span></div><div id="zp-shell-mount"></div>`;
      document.body.appendChild(overlay);
      overlay.querySelector('[data-action="close-shell"]').onclick = close;
    }
    overlay.hidden = false;
    const mount = overlay.querySelector('#zp-shell-mount');
    if (activeShell) activeShell.destroy();
    activeShell = new ProductionAppShell(mount, options || {});
    return activeShell;
  }

  function close() {
    document.body.classList.remove('zp-shell-open');
    const overlay = document.getElementById(OVERLAY_ID);
    if (overlay) overlay.hidden = true;
    if (activeShell) { activeShell.destroy(); activeShell = null; }
  }

  global.ZapporaProductionAppShell = { open, close, VERSION: '2.0.0' };
})(typeof window !== 'undefined' ? window : globalThis);
