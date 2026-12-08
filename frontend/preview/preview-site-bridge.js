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
  const BRIDGE_VERSION = '4.4.0';
  const MARKETING_PANEL_ID = 'zp-marketing-panel';

  const SECTION_ALIASES = {
    faq: ['faq', 'faqs', 'questions', 'help'],
    contact: ['contact', 'contact-us', 'get-in-touch', 'reach-us', 'support'],
    about: ['about', 'about-us', 'story', 'who-we-are'],
    services: ['services', 'offerings', 'what-we-offer', 'features'],
    pricing: ['pricing', 'plans', 'membership', 'packages', 'rates'],
    community: ['community', 'testimonials', 'reviews', 'voices'],
  };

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
      .zp-form textarea { border: 1px solid #d1d5db; border-radius: 10px; padding: 11px 12px; font-size: 14px; min-height: 96px; resize: vertical; font-family: inherit; }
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
      .zp-accordion { display: grid; gap: 8px; }
      .zp-accordion details { border: 1px solid #e5e7eb; border-radius: 12px; padding: 0 14px; background: #fafafa; }
      .zp-accordion summary { cursor: pointer; font-weight: 600; padding: 14px 0; list-style: none; }
      .zp-accordion summary::-webkit-details-marker { display: none; }
      .zp-accordion details[open] summary { color: ${accent}; }
      .zp-accordion p { margin: 0 0 14px; color: #4b5563; font-size: 14px; line-height: 1.5; }
      .zp-contact-meta { display: grid; gap: 10px; margin-bottom: 16px; font-size: 14px; color: #374151; }
      .zp-contact-meta strong { color: #111827; }
      .zp-success { background: #ecfdf5; border: 1px solid #a7f3d0; color: #047857; border-radius: 12px; padding: 14px; font-size: 14px; }
      [data-zp-bound="1"] { transition: opacity .2s; }
      [data-zp-region="dashboard"],
      .zp-public-dashboard-hidden {
        display: none !important;
        visibility: hidden !important;
        height: 0 !important;
        overflow: hidden !important;
        pointer-events: none !important;
      }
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
    const shell = Shell();
    // Check if shell is already open to avoid duplicate windows
    const activeInstance = shell?.getActive?.();
    const overlay = document.getElementById("zp-shell-overlay");
    const isShellOpen = activeInstance || (overlay && !overlay.hidden);
    
    if (!isShellOpen) {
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
    } else if (onSuccess) {
      // Shell is already open, just fire the success callback if user is logged in
      const session = RT()?.auth?.getSession();
      if (session?.authenticated) onSuccess(session.user);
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

  function hidePublicDashboardRegions(root = document) {
    const skip = '#zp-shell-overlay, #zp-shell-mount, #zp-app-shell-root, #zp-marketing-panel, .app-shell, #zp-auth-fallback';
    const hidden = new Set();

    const hideEl = (el) => {
      if (!el || hidden.has(el)) return;
      if (el.closest(skip)) return;
      if (el.classList.contains('zp-public-dashboard-hidden')) return;
      hidden.add(el);
      el.hidden = true;
      el.setAttribute('aria-hidden', 'true');
      el.classList.add('zp-public-dashboard-hidden');
    };

    const scope = root === document ? document : root;
    scope.querySelectorAll?.('[data-zp-region="dashboard"]').forEach(hideEl);

    scope.querySelectorAll?.('[data-zp-bind^="dashboard."], [data-zp-bind="bookings.list"]').forEach((el) => {
      const section = el.closest('section, article, aside, [class*="dashboard" i], main > div');
      if (section) hideEl(section);
      else hideEl(el.closest('div'));
    });

    if (root === document) {
      document.querySelectorAll('h1, h2, h3, h4, label, span, small').forEach((el) => {
        if (el.classList.contains('zp-public-dashboard-hidden')) return;
        const text = (el.textContent || '').trim().toLowerCase();
        if (text === 'live dashboard' || /at a glance/.test(text)) {
          const section = el.closest('section, article, aside, [class*="dashboard" i], main > div');
          if (section && section.querySelector('[data-zp-bind^="dashboard."], [data-zp-bind="bookings.list"]')) {
            hideEl(section);
          }
        }
      });
    }
  }

  function showDashboardPanel(user) {
    openAppShell(['owner', 'admin', 'staff'].includes(user.role) ? 'dashboard' : 'bookings');
  }

  function openDashboard(user) {
    showDashboardPanel(user);
  }

  function handleAction(action, el) {
    const runtime = RT();
    if (!runtime) return;

    if (action === 'login' || action === 'signin') {
      const session = runtime.auth.getSession();
      if (session.authenticated) {
        openAppShell('dashboard');
        return;
      }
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
      return;
    }

    if (action === 'faq') {
      showMarketingPanel('faq');
      return;
    }

    if (action === 'contact' || action === 'contact-submit') {
      if (action === 'contact-submit' && el) {
        submitContactFromForm(el.closest('form') || el);
        return;
      }
      const target = findSectionTarget('contact');
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return;
      }
      showMarketingPanel('contact');
    }
  }

  function normalizeSectionSlug(raw) {
    return String(raw || '').toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '');
  }

  function canonicalSectionSlug(slug) {
    const normalized = normalizeSectionSlug(slug);
    for (const [canonical, aliases] of Object.entries(SECTION_ALIASES)) {
      if (canonical === normalized || aliases.includes(normalized)) return canonical;
    }
    return normalized;
  }

  function ensureSectionAnchors() {
    const patterns = [
      { id: 'faq', re: /faq|frequently asked|questions/i },
      { id: 'contact', re: /^contact|get in touch|reach us|support us/i },
      { id: 'about', re: /^about|who we are|our story/i },
      { id: 'services', re: /^services|what we offer|our offerings|everything you need/i },
      { id: 'pricing', re: /^pricing|plans|membership|choose your/i },
      { id: 'community', re: /^community|testimonials|voices|trusted by/i },
    ];

    document.querySelectorAll('section, main > article, main > div, body > div').forEach((section) => {
      if (section.id && !section.id.startsWith('zp-')) return;
      if (section.closest(`#${FALLBACK_ID}, #${MARKETING_PANEL_ID}, .zp-overlay`)) return;
      const heading = section.querySelector(':scope > h1, :scope > h2, :scope > h3, h2, h3');
      if (!heading) return;
      const text = (heading.textContent || '').trim();
      if (!text) return;
      for (const def of patterns) {
        if (document.getElementById(def.id)) continue;
        if (def.re.test(text)) {
          section.id = def.id;
          if (!heading.id) heading.id = `${def.id}-heading`;
          break;
        }
      }
    });
  }

  function findSectionTarget(slug) {
    const canonical = canonicalSectionSlug(slug);
    const aliases = SECTION_ALIASES[canonical] || [canonical];

    for (const candidate of aliases) {
      const byId = document.getElementById(candidate)
        || document.querySelector(`[id="${candidate}" i]`)
        || document.querySelector(`[name="${candidate}"]`);
      if (byId) return byId;
    }

    for (const el of document.querySelectorAll('section[id], [data-section], [id*="faq" i], [id*="contact" i]')) {
      const id = normalizeSectionSlug(el.id || el.getAttribute('data-section') || '');
      if (aliases.includes(id) || id.includes(canonical)) return el;
    }

    for (const heading of document.querySelectorAll('h1, h2, h3')) {
      const text = normalizeSectionSlug(heading.textContent || '');
      if (aliases.some((a) => text.includes(a.replace(/-/g, '')) || text === a)) {
        return heading.closest('section, article, main, div') || heading;
      }
    }
    return null;
  }

  function scrollToSection(slug) {
    const canonical = canonicalSectionSlug(slug);
    if (canonical === 'login' || canonical === 'signin') {
      handleAction('login');
      return true;
    }
    if (canonical === 'faq') {
      const target = findSectionTarget('faq');
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return true;
      }
      showMarketingPanel('faq');
      return true;
    }
    if (canonical === 'contact') {
      const target = findSectionTarget('contact');
      if (target) {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
        return true;
      }
      showMarketingPanel('contact');
      return true;
    }
    const target = findSectionTarget(canonical);
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      return true;
    }
    return false;
  }

  function closeMarketingPanel() {
    document.getElementById(MARKETING_PANEL_ID)?.remove();
    global.removeEventListener('keydown', onMarketingPanelKeydown);
  }

  function onMarketingPanelKeydown(e) {
    if (e.key === 'Escape') closeMarketingPanel();
  }

  function showMarketingPanel(type) {
    const runtime = RT();
    if (!runtime) return;
    closeMarketingPanel();

    const config = getConfig();
    const state = runtime.loadState();
    const pack = global.ZapporaPreviewDomainPacks?.resolve(
      state.business?.category,
      state.business?.name || config.appName
    );
    const marketing = pack?.marketing || { faqs: runtime.listFaqs?.() || [], contact: runtime.getContactInfo?.() || {} };
    const business = state.business?.name || config.appName;

    let body = '';
    if (type === 'faq') {
      const faqs = marketing.faqs?.length ? marketing.faqs : (runtime.listFaqs?.() || []);
      body = `
        <div class="zp-accordion">
          ${faqs.map((item) => `
            <details>
              <summary>${escapeHtml(item.q)}</summary>
              <p>${escapeHtml(item.a)}</p>
            </details>`).join('')}
        </div>`;
    } else {
      const info = marketing.contact || runtime.getContactInfo?.() || {};
      body = `
        <div class="zp-contact-meta">
          <div><strong>Phone</strong><br>${escapeHtml(info.phone || '+91 98765 43210')}</div>
          <div><strong>Email</strong><br>${escapeHtml(info.email || `hello@${slugify(business)}.in`)}</div>
          <div><strong>Address</strong><br>${escapeHtml(info.address || 'India')}</div>
          <div><strong>Hours</strong><br>${escapeHtml(info.hours || 'Mon–Sat · 9 AM – 6 PM')}</div>
        </div>
        <form class="zp-form" data-zp-form="contact">
          <label>Your name<input type="text" name="name" required placeholder="Full name" /></label>
          <label>Email<input type="email" name="email" required placeholder="you@email.com" /></label>
          <label>Phone (optional)<input type="tel" name="phone" placeholder="+91" /></label>
          <label>Message<textarea name="message" rows="4" required placeholder="How can we help?"></textarea></label>
          <div class="zp-error" data-zp-contact-error></div>
          <button type="submit" class="zp-btn zp-btn--primary">Send message</button>
        </form>`;
    }

    const overlay = document.createElement('div');
    overlay.id = MARKETING_PANEL_ID;
    overlay.className = 'zp-overlay';
    overlay.innerHTML = `
      <div class="zp-panel" role="dialog" aria-modal="true" aria-label="${type === 'faq' ? 'FAQ' : 'Contact'}">
        <div class="zp-panel__head">
          <div>
            <h2>${type === 'faq' ? 'Frequently asked questions' : `Contact ${escapeHtml(business)}`}</h2>
            <p>${type === 'faq' ? 'Quick answers before you book.' : 'We typically reply within one business day.'}</p>
          </div>
          <button type="button" class="zp-close" data-zp-action="close-panel" aria-label="Close">×</button>
        </div>
        <div class="zp-panel__body">${body}</div>
      </div>`;
    document.body.appendChild(overlay);
    global.addEventListener('keydown', onMarketingPanelKeydown);

    overlay.addEventListener('click', (e) => {
      if (e.target === overlay || e.target.closest('[data-zp-action="close-panel"]')) {
        e.preventDefault();
        closeMarketingPanel();
      }
    }, true);

    const form = overlay.querySelector('[data-zp-form="contact"]');
    if (form) {
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        submitContactFromForm(form);
      });
    }
  }

  function collectFormContactData(form) {
    const data = new FormData(form);
    return {
      name: data.get('name') || form.querySelector('[name="name"]')?.value || '',
      email: data.get('email') || form.querySelector('[name="email"], [type="email"]')?.value || '',
      phone: data.get('phone') || form.querySelector('[name="phone"], [type="tel"]')?.value || '',
      message: data.get('message') || form.querySelector('[name="message"], textarea')?.value || '',
    };
  }

  function submitContactFromForm(form) {
    const runtime = RT();
    if (!runtime || !form) return;
    const payload = collectFormContactData(form);
    const errorEl = form.querySelector('[data-zp-contact-error]') || form.querySelector('.zp-error');
    try {
      runtime.submitContactInquiry(payload);
      const success = document.createElement('div');
      success.className = 'zp-success';
      success.textContent = 'Thanks! Your message was received. Our team will get back to you shortly.';
      form.replaceWith(success);
      global.parent?.postMessage({
        protocol: runtime.PROTOCOL,
        type: 'contact.submitted',
        name: payload.name,
      }, '*');
    } catch (error) {
      if (errorEl) errorEl.textContent = error.message || 'Could not send message.';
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

  function parseHashFromHref(href) {
    const match = String(href || '').match(/#([^/?#]+)/);
    return match ? decodeURIComponent(match[1]) : '';
  }

  function isMarketingNavText(text) {
    return /\b(faq|faqs|contact|about|services|pricing|plans|community|testimonials)\b/i.test(text);
  }

  function wireHashNavigation() {
    document.querySelectorAll('a[href*="#"]').forEach((el) => {
      if (el.dataset.zpBound === '1') return;
      const href = el.getAttribute('href') || '';
      const hash = parseHashFromHref(href);
      if (!hash || hash === '!' ) {
        if (href === '#' || href.endsWith('#')) {
          el.dataset.zpBound = '1';
          el.addEventListener('click', (e) => {
            e.preventDefault();
            global.scrollTo({ top: 0, behavior: 'smooth' });
          }, true);
        }
        return;
      }
      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        if (!scrollToSection(hash)) {
          console.warn('[ZapporaPreview] Section not found:', hash);
        }
      }, true);
    });
  }

  function wireMarketingNav() {
    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      if (el.closest(`#${FALLBACK_ID}, #${MARKETING_PANEL_ID}`)) return;
      const href = el.getAttribute('href') || '';
      if (href && href.includes('#')) return;

      const text = `${el.textContent || ''} ${el.getAttribute('aria-label') || ''}`.trim();
      if (!isMarketingNavText(text)) return;

      const lower = text.toLowerCase();
      let section = null;
      if (/\bfaq/.test(lower)) section = 'faq';
      else if (/\bcontact/.test(lower)) section = 'contact';
      else if (/\babout/.test(lower)) section = 'about';
      else if (/\bservices|offerings|features/.test(lower)) section = 'services';
      else if (/\bpricing|plans|membership/.test(lower)) section = 'pricing';
      else if (/\bcommunity|testimonials|reviews/.test(lower)) section = 'community';
      if (!section) return;

      el.dataset.zpBound = '1';
      el.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        scrollToSection(section);
      }, true);
    });
  }

  function wireAuthForms() {
    document.querySelectorAll('form').forEach((form) => {
      if (form.dataset.zpBound === '1') return;
      if (form.closest('#zp-shell-overlay, #zp-marketing-panel, #zp-auth-fallback')) return;
      if (form.dataset.zpForm === 'contact') return;

      const hasPassword = form.querySelector('[type="password"], [name="password"]');
      const hasEmail = form.querySelector('[type="email"], [name="email"]');
      const looksLikeLogin = form.dataset.zpForm === 'login'
        || (hasPassword && hasEmail)
        || /sign[\s-]?in|log[\s-]?in/i.test(form.getAttribute('aria-label') || '')
        || /sign[\s-]?in|log[\s-]?in/i.test(form.closest('section, dialog, div')?.querySelector('h1,h2,h3')?.textContent || '');

      if (!looksLikeLogin) return;

      form.dataset.zpBound = '1';
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const email = form.querySelector('[name="email"], [type="email"]')?.value || '';
        const password = form.querySelector('[name="password"], [type="password"]')?.value || 'demo';
        try {
          RT().loginWithDemo?.(email.trim()) || RT().login(email.trim(), 'demo', { silent: true });
          openAppShell('dashboard');
        } catch (error) {
          showLoginModal();
          console.warn('[ZapporaPreview] Login failed:', error.message);
        }
      }, true);
    });
  }

  function wireContactForms() {
    document.querySelectorAll('form').forEach((form) => {
      if (form.dataset.zpBound === '1') return;
      if (form.closest(`#${MARKETING_PANEL_ID}`)) return;
      const isContact = form.dataset.zpForm === 'contact'
        || form.closest('#contact, [id*="contact" i]')
        || /contact|get in touch|send (a )?message/i.test(form.closest('section')?.querySelector('h2,h3')?.textContent || '');
      if (!isContact) return;
      form.dataset.zpBound = '1';
      form.addEventListener('submit', (e) => {
        e.preventDefault();
        e.stopPropagation();
        submitContactFromForm(form);
      }, true);
    });
  }

  function wireHeuristicCtas() {
    const ctaPattern = /join now|free trial|book now|book appointment|get started|sign up|register|start trial/i;
    const authPattern = /login|sign[\s-]?in|dashboard|account|portal|admin/i;

    document.querySelectorAll('a, button, [role="button"]').forEach((el) => {
      if (el.dataset.zpBound === '1' || el.hasAttribute('data-zp-action')) return;
      if (el.closest(`#${FALLBACK_ID}`)) return;

      const href = el.getAttribute('href') || '';
      if (href.includes('#') || isMarketingNavText(`${el.textContent || ''} ${href}`)) return;

      const text = `${el.textContent || ''} ${href}`.toLowerCase();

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

  let observerFrame = 0;
  let observerConfig = null;

  function runObserverWork() {
    const config = observerConfig;
    if (!config) return;
    injectFallbackAuth(config);
    hidePublicDashboardRegions();
    ensureSectionAnchors();
    wireDataZpActions();
    wireHashNavigation();
    wireMarketingNav();
    wireAuthForms();
    wireContactForms();
    wireHeuristicCtas();
    bindDataTargets();
  }

  function scheduleObserverWork(config) {
    observerConfig = config;
    cancelAnimationFrame(observerFrame);
    observerFrame = requestAnimationFrame(runObserverWork);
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
    hidePublicDashboardRegions();
    ensureSectionAnchors();
    wireDataZpActions();
    wireHashNavigation();
    wireMarketingNav();
    wireAuthForms();
    wireContactForms();
    wireHeuristicCtas();
    bindDataTargets();

    const observer = new MutationObserver((mutations) => {
      const roots = [];
      for (const mutation of mutations) {
        for (const node of mutation.addedNodes) {
          if (node.nodeType === Node.ELEMENT_NODE) roots.push(node);
        }
      }
      if (roots.length) {
        roots.forEach((root) => hidePublicDashboardRegions(root));
      }
      scheduleObserverWork(config);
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
