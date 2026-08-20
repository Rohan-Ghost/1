/**
 * Interactive preview console — working app functions with mock data.
 */
(function (global) {
  'use strict';

  const VIEWS = ['dashboard', 'bookings', 'plans', 'login'];

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function formatCurrency(amount, currency) {
    const code = currency || 'INR';
    try {
      return new Intl.NumberFormat('en-IN', { style: 'currency', currency: code, maximumFractionDigits: 0 }).format(amount || 0);
    } catch {
      return `₹${amount || 0}`;
    }
  }

  function formatDate(value) {
    try {
      return new Date(value).toLocaleString('en-IN', {
        day: 'numeric',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return value;
    }
  }

  class PreviewConsole {
    constructor(root) {
      this.root = root;
      this.runtime = global.ZapporaPreviewRuntime;
      this.activeView = 'dashboard';
      this.message = '';
      this.messageType = 'info';
      this.collapsed = false;
      this.renderShell();
      this.bindEvents();
      this.refresh();
    }

    renderShell() {
      this.root.innerHTML = `
        <aside class="preview-console" id="preview-console-panel" aria-label="Interactive app preview">
          <header class="preview-console__header">
            <div>
              <p class="preview-console__eyebrow">Interactive Demo</p>
              <h2 class="preview-console__title" id="preview-console-title">App Functions</h2>
            </div>
            <button type="button" class="preview-console__toggle" id="preview-console-toggle" aria-expanded="true" title="Collapse panel">⟩</button>
          </header>
          <p class="preview-console__banner">Simulated data — unique to your business. AI design stays in the main preview.</p>
          <nav class="preview-console__nav" id="preview-console-nav"></nav>
          <div class="preview-console__alert" id="preview-console-alert" hidden></div>
          <div class="preview-console__body" id="preview-console-body"></div>
        </aside>`;
      this.navEl = this.root.querySelector('#preview-console-nav');
      this.bodyEl = this.root.querySelector('#preview-console-body');
      this.alertEl = this.root.querySelector('#preview-console-alert');
      this.titleEl = this.root.querySelector('#preview-console-title');
      this.panelEl = this.root.querySelector('#preview-console-panel');
    }

    bindEvents() {
      this.root.querySelector('#preview-console-toggle')?.addEventListener('click', () => this.toggleCollapsed());
      this.navEl?.addEventListener('click', (event) => {
        const button = event.target.closest('[data-view]');
        if (!button) return;
        this.setView(button.dataset.view);
      });
      this.bodyEl?.addEventListener('submit', (event) => this.handleSubmit(event));
      this.bodyEl?.addEventListener('click', (event) => this.handleClick(event));
      global.addEventListener('zappora-preview-runtime', () => this.refresh());
    }

    toggleCollapsed() {
      this.collapsed = !this.collapsed;
      this.panelEl.classList.toggle('is-collapsed', this.collapsed);
      const toggle = this.root.querySelector('#preview-console-toggle');
      if (toggle) {
        toggle.setAttribute('aria-expanded', String(!this.collapsed));
        toggle.textContent = this.collapsed ? '⟨' : '⟩';
      }
      document.getElementById('preview-workspace')?.classList.toggle('console-collapsed', this.collapsed);
    }

    notify(message, type) {
      this.message = message;
      this.messageType = type || 'info';
      if (!this.alertEl) return;
      this.alertEl.hidden = !message;
      this.alertEl.textContent = message;
      this.alertEl.className = `preview-console__alert is-${this.messageType}`;
    }

    setView(view) {
      if (!VIEWS.includes(view)) return;
      this.activeView = view;
      this.refresh();
    }

    refresh() {
      const session = this.runtime.getSession();
      const state = this.runtime.loadState();
      if (this.titleEl) this.titleEl.textContent = state.business?.name || 'App Functions';
      this.renderNav(session);
      this.renderBody(session, state);
      this.applyBrandColor(state.business?.color);
    }

    applyBrandColor(color) {
      if (!color || !this.panelEl) return;
      this.panelEl.style.setProperty('--preview-accent', color);
    }

    renderNav(session) {
      const items = [
        { id: 'dashboard', label: 'Dashboard' },
        { id: 'bookings', label: 'Bookings' },
        { id: 'plans', label: 'Plans' },
        { id: 'login', label: session.authenticated ? 'Account' : 'Login' },
      ];
      this.navEl.innerHTML = items
        .map(
          (item) => `
          <button type="button" class="preview-console__tab${this.activeView === item.id ? ' is-active' : ''}" data-view="${item.id}">
            ${escapeHtml(item.label)}
          </button>`
        )
        .join('');
    }

    renderBody(session, state) {
      if (this.activeView === 'dashboard') this.bodyEl.innerHTML = this.renderDashboard(session, state);
      else if (this.activeView === 'bookings') this.bodyEl.innerHTML = this.renderBookings(state);
      else if (this.activeView === 'plans') this.bodyEl.innerHTML = this.renderPlans(state);
      else this.bodyEl.innerHTML = this.renderLogin(session);
    }

    renderDashboard(session, state) {
      const dash = this.runtime.getDashboard();
      return `
        <section class="preview-console__section">
          <div class="preview-console__stats">
            <article class="preview-console__stat"><span>Today</span><strong>${dash.todayBookings}</strong><small>Bookings</small></article>
            <article class="preview-console__stat"><span>Pending</span><strong>${dash.pendingBookings}</strong><small>Awaiting</small></article>
            <article class="preview-console__stat"><span>Customers</span><strong>${dash.activeCustomers}</strong><small>Active</small></article>
            <article class="preview-console__stat"><span>Revenue</span><strong>${formatCurrency(dash.monthlyRevenue, state.business.currency)}</strong><small>This month</small></article>
          </div>
          <div class="preview-console__card">
            <h3>Recent activity</h3>
            <ul class="preview-console__list">
              ${dash.recentActivity.map((item) => `<li><span>${escapeHtml(item.label)}</span><time>${formatDate(item.time)}</time></li>`).join('') || '<li>No activity yet.</li>'}
            </ul>
          </div>
          <div class="preview-console__card">
            <h3>Session</h3>
            <p class="preview-console__copy">${session.authenticated ? `Signed in as <strong>${escapeHtml(session.user.name)}</strong> (${escapeHtml(session.user.role)})` : 'Sign in from the Login tab to simulate owner access.'}</p>
            ${state.subscription ? `<p class="preview-console__copy">Plan: <strong>${escapeHtml(state.subscription.planName)}</strong> (${formatCurrency(state.subscription.price, state.business.currency)}/mo)</p>` : ''}
          </div>
        </section>`;
    }

    renderBookings(state) {
      const bookings = this.runtime.listBookings();
      const services = this.runtime.listServices();
      const staff = this.runtime.listStaff();
      return `
        <section class="preview-console__section">
          <div class="preview-console__card">
            <h3>Schedule booking</h3>
            <form class="preview-console__form" data-form="booking">
              <label>Customer name<input name="customerName" required placeholder="Customer name" /></label>
              <label>Service
                <select name="serviceId" required>
                  ${services.map((service) => `<option value="${escapeHtml(service.id)}">${escapeHtml(service.name)} — ${formatCurrency(service.price, state.business.currency)}</option>`).join('')}
                </select>
              </label>
              <label>Staff
                <select name="staffId">
                  ${staff.map((member) => `<option value="${escapeHtml(member.id)}">${escapeHtml(member.name)}</option>`).join('')}
                </select>
              </label>
              <label>Date & time<input type="datetime-local" name="start" required /></label>
              <button type="submit" class="preview-console__btn">Confirm booking</button>
            </form>
          </div>
          <div class="preview-console__card">
            <h3>Upcoming bookings</h3>
            <ul class="preview-console__list">
              ${bookings.map((booking) => `
                <li>
                  <div>
                    <strong>${escapeHtml(booking.customer)}</strong>
                    <span>${escapeHtml(booking.serviceName)} · ${escapeHtml(booking.status)}</span>
                  </div>
                  <time>${formatDate(booking.start)}</time>
                </li>`).join('') || '<li>No bookings yet.</li>'}
            </ul>
          </div>
        </section>`;
    }

    renderPlans(state) {
      const plans = this.runtime.listPlans();
      return `
        <section class="preview-console__section">
          <div class="preview-console__plans">
            ${plans
              .map(
                (plan) => `
              <article class="preview-console__plan${plan.popular ? ' is-popular' : ''}">
                ${plan.popular ? '<span class="preview-console__badge">Popular</span>' : ''}
                <h3>${escapeHtml(plan.name)}</h3>
                <p class="preview-console__price">${formatCurrency(plan.price, state.business.currency)}<span>/mo</span></p>
                <ul>${plan.features.map((feature) => `<li>${escapeHtml(feature)}</li>`).join('')}</ul>
                <button type="button" class="preview-console__btn" data-action="select-plan" data-plan-id="${escapeHtml(plan.id)}">
                  ${state.subscription?.planId === plan.id ? 'Current plan' : 'Select plan'}
                </button>
              </article>`
              )
              .join('')}
          </div>
        </section>`;
    }

    renderLogin(session) {
      if (session.authenticated) {
        return `
          <section class="preview-console__section">
            <div class="preview-console__card">
              <h3>Account</h3>
              <p class="preview-console__copy">Logged in as <strong>${escapeHtml(session.user.name)}</strong></p>
              <p class="preview-console__copy">${escapeHtml(session.user.email)} · ${escapeHtml(session.user.role)}</p>
              <button type="button" class="preview-console__btn preview-console__btn--ghost" data-action="logout">Log out</button>
            </div>
          </section>`;
      }

      return `
        <section class="preview-console__section">
          <div class="preview-console__card">
            <h3>Demo login</h3>
            <p class="preview-console__copy">Use <code>owner@demo.app</code> / <code>demo</code> or any email with password <code>demo</code>.</p>
            <form class="preview-console__form" data-form="login">
              <label>Email<input type="email" name="email" value="owner@demo.app" required /></label>
              <label>Password<input type="password" name="password" value="demo" required /></label>
              <button type="submit" class="preview-console__btn">Sign in</button>
            </form>
          </div>
        </section>`;
    }

    handleSubmit(event) {
      event.preventDefault();
      const form = event.target;
      if (!(form instanceof HTMLFormElement)) return;

      if (form.dataset.form === 'login') {
        const email = form.email.value.trim();
        const password = form.password.value;
        try {
          this.runtime.login(email, password);
          this.notify('Signed in with demo credentials.', 'success');
          this.setView('dashboard');
        } catch (error) {
          this.notify(error.message || 'Login failed.', 'error');
        }
        return;
      }

      if (form.dataset.form === 'booking') {
        const startLocal = form.start.value;
        const start = startLocal ? new Date(startLocal).toISOString() : undefined;
        this.runtime.createBooking({
          customerName: form.customerName.value.trim(),
          serviceId: form.serviceId.value,
          staffId: form.staffId.value,
          start,
        });
        this.notify('Booking confirmed (preview data).', 'success');
        this.refresh();
      }
    }

    handleClick(event) {
      const button = event.target.closest('[data-action]');
      if (!button) return;

      const action = button.dataset.action;
      if (action === 'logout') {
        this.runtime.logout();
        this.notify('Logged out of demo session.', 'info');
        this.setView('login');
        return;
      }

      if (action === 'select-plan') {
        const planId = button.dataset.planId;
        this.runtime.selectPlan(planId);
        this.runtime.mockPayment({});
        this.notify('Plan selected with demo payment.', 'success');
        this.refresh();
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
    return new PreviewConsole(root);
  }

  global.ZapporaPreviewConsole = { mount, PreviewConsole };
})(typeof window !== 'undefined' ? window : globalThis);
