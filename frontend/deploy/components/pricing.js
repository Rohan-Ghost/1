/**
 * Zappora Pricing Component — renders plans, platform tabs, trust bar & store fees.
 */
(function (global) {
  'use strict';

  const ICONS = {
    web: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2"/><line x1="8" y1="21" x2="16" y2="21"/><line x1="12" y1="17" x2="12" y2="21"/></svg>',
    android: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M17.6 9.48l1.84-3.18c.16-.31-.04-.67-.38-.67-.14 0-.27.07-.35.18l-1.87 3.24a8.9 8.9 0 00-4.48 0L10.4 5.81a.42.42 0 00-.35-.18c-.34 0-.54.36-.38.67l1.84 3.18a7.04 7.04 0 00-3.17 5.88h12.22a7.04 7.04 0 00-3.17-5.88zM8.5 14.5a1 1 0 110-2 1 1 0 010 2zm7 0a1 1 0 110-2 1 1 0 010 2z"/></svg>',
    ios: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.8-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M13 3.5c.73-.83 1.94-1.46 2.94-1.5.13 1.17-.34 2.35-1.04 3.19-.69.85-1.83 1.51-2.95 1.42-.15-1.15.41-2.35 1.05-3.11z"/></svg>',
    all: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z"/></svg>',
    rocket: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 00-2.91-.09z"/><path d="M12 15l-3-3a22 22 0 012-3.95A12.88 12.88 0 0122 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 01-4 2z"/><path d="M9 12H4s.55-3.03 2-4c1.62-1.08 5 0 5 0"/><path d="M12 15v5s3.03-.55 4-2c1.08-1.62 0-5 0-5"/></svg>',
    star: '<svg viewBox="0 0 24 24" fill="currentColor"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>',
    chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/></svg>',
    crown: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 4l3 12h14l3-12-6 7-4-7-4 7-6-7z"/><path d="M3 20h18"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    devices: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2" ry="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>',
    google: '<svg viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92a5.06 5.06 0 01-2.21 3.32v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.1z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18A10.96 10.96 0 001 12c0 1.77.42 3.45 1.18 4.93l3.66-2.84z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/></svg>',
    apple: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M18.71 19.5c-.83 1.24-1.71 2.45-3.05 2.47-1.34.03-1.77-.79-3.29-.79-1.53 0-2 .77-3.27.82-1.31.05-2.3-1.32-3.14-2.53C4.25 17 2.94 12.45 4.7 9.39c.87-1.52 2.43-2.48 4.12-2.51 1.28-.02 2.5.87 3.29.87.78 0 2.26-1.07 3.8-.91.65.03 2.47.26 3.64 1.98-.09.06-2.17 1.28-2.15 3.81.03 3.02 2.65 4.03 2.68 4.04-.03.07-.42 1.44-1.38 2.83M13 3.5c.73-.83 1.94-1.46 2.94-1.5.13 1.17-.34 2.35-1.04 3.19-.69.85-1.83 1.51-2.95 1.42-.15-1.15.41-2.35 1.05-3.11z"/></svg>',
    bulb: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18h6"/><path d="M10 22h4"/><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0018 8 6 6 0 006 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 018.91 14"/></svg>',
    'shield-check': '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><polyline points="9 12 11 14 15 10"/></svg>',
    trending: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
    badge: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="6"/><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11"/></svg>',
    users: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 00-3-3.87"/><path d="M16 3.13a4 4 0 010 7.75"/></svg>',
    lock: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0110 0v4"/></svg>',
  };

  let activePlatform = 'all';
  let onPlanSelect = null;

  function icon(name, className) {
    const svg = ICONS[name] || '';
    return className ? `<span class="${className}" aria-hidden="true">${svg}</span>` : svg;
  }

  function renderPlatformTabs(platforms) {
    return platforms
      .map(
        (p) => `
      <button
        type="button"
        class="platform-tab${p.id === activePlatform ? ' is-active' : ''}"
        data-platform="${p.id}"
        aria-pressed="${p.id === activePlatform}"
      >
        ${icon(p.icon)}
        ${p.label}
      </button>`
      )
      .join('');
  }

  function renderPlanCard(plan) {
    const popularClass = plan.popular ? ' plan-card--popular' : '';
    const badge = plan.popular ? '<span class="plan-card__badge">Most Popular</span>' : '';
    const ctaClass = plan.ctaVariant === 'outline' ? 'btn btn--outline' : 'btn btn--primary';

    const featuresIntro = plan.featuresIntro
      ? `<li class="plan-card__features-intro">${plan.featuresIntro}</li>`
      : '';

    const features = plan.features
      .map(
        (f) => `
      <li class="plan-card__feature">
        ${icon('check')}
        <span>${f}</span>
      </li>`
      )
      .join('');

    return `
      <article class="plan-card${popularClass}" data-plan-id="${plan.id}" aria-label="${plan.name} plan">
        ${badge}
        <div class="plan-card__header">
          ${icon(plan.icon, 'plan-card__icon')}
          <h3 class="plan-card__name">${plan.name}</h3>
        </div>
        <p class="plan-card__tagline">${plan.tagline}</p>
        <div class="plan-card__price-row">
          <span class="plan-card__price">${plan.priceLabel}</span>
          ${plan.period ? `<span class="plan-card__period">${plan.period}</span>` : ''}
        </div>
        <ul class="plan-card__features">
          ${featuresIntro}
          ${features}
        </ul>
        <button type="button" class="plan-card__cta ${ctaClass}" data-plan-cta="${plan.id}">
          ${plan.cta}
        </button>
      </article>`;
  }

  function renderPlatformCharges(data) {
    const stores = data.stores
      .map(
        (s) => `
      <div class="store-card">
        ${icon(s.id === 'google' ? 'google' : 'apple', 'store-card__icon')}
        <div>
          <p class="store-card__name">${s.name}</p>
          <p class="store-card__fee">${s.fee}</p>
          <p class="store-card__note">${s.note}</p>
        </div>
      </div>`
      )
      .join('');

    const notes = data.notes.map((n) => `<li>${n}</li>`).join('');

    return `
      <section class="platform-charges" aria-labelledby="platform-charges-title">
        <div class="container">
          <div class="platform-charges__grid">
            <div class="platform-charges__intro">
              ${icon('devices', 'platform-charges__intro-icon')}
              <div>
                <h2 class="platform-charges__title" id="platform-charges-title">${data.title}</h2>
                <p class="platform-charges__desc">${data.description}</p>
              </div>
            </div>
            <div class="platform-charges__stores">${stores}</div>
            <div class="platform-charges__notes">
              ${icon('bulb', 'platform-charges__notes-icon')}
              <div>
                <h3 class="platform-charges__notes-title">Important to Know</h3>
                <ul class="platform-charges__notes-list">${notes}</ul>
              </div>
            </div>
          </div>
        </div>
      </section>`;
  }

  function renderTrustBar(items) {
    const cards = items
      .map(
        (item) => `
      <div class="trust-item">
        ${icon(item.icon, 'trust-item__icon')}
        <p class="trust-item__title">${item.title}</p>
        <p class="trust-item__subtitle">${item.subtitle}</p>
      </div>`
      )
      .join('');

    return `
      <section class="trust-bar" aria-label="Trust and guarantees">
        <div class="container">
          <div class="trust-bar__grid">${cards}</div>
          <p class="trust-bar__footnote">*Publishing Android &amp; iOS apps requires developer accounts with Google &amp; Apple.</p>
        </div>
      </section>`;
  }

  function renderHero() {
    const platforms = global.ZapporaPricingAPI.getPlatforms();
    return `
      <section class="pricing-hero" aria-labelledby="pricing-title">
        <div class="container">
          <span class="pricing-hero__badge">Pricing</span>
          <h1 class="pricing-hero__title" id="pricing-title">
            Simple pricing.<br>
            <span class="pricing-hero__title-accent">Powerful outcomes.</span>
          </h1>
          <p class="pricing-hero__subtitle">
            One subscription. Everything you need to build, run &amp; grow your business.
          </p>
          <div class="platform-tabs" role="group" aria-label="Select platform">
            ${renderPlatformTabs(platforms)}
          </div>
        </div>
      </section>`;
  }

  function renderPlansGrid() {
    const plans = global.ZapporaPricingAPI.getPlans(activePlatform);
    return `
      <section class="pricing-grid-section" aria-label="Pricing plans">
        <div class="container">
          <div class="pricing-grid" id="pricing-grid">
            ${plans.map(renderPlanCard).join('')}
          </div>
        </div>
      </section>`;
  }

  function bindEvents(root) {
    root.querySelectorAll('.platform-tab').forEach((tab) => {
      tab.addEventListener('click', () => {
        activePlatform = tab.dataset.platform;
        refreshPlans(root);
        root.querySelectorAll('.platform-tab').forEach((t) => {
          const isActive = t.dataset.platform === activePlatform;
          t.classList.toggle('is-active', isActive);
          t.setAttribute('aria-pressed', String(isActive));
        });
      });
    });

    root.querySelectorAll('[data-plan-cta]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const planId = btn.dataset.planCta;
        const plan = global.ZapporaPricingAPI.getPlanById(planId);
        if (plan && typeof onPlanSelect === 'function') {
          onPlanSelect(plan, activePlatform);
        }
      });
    });
  }

  function refreshPlans(root) {
    const grid = root.querySelector('#pricing-grid');
    if (!grid) return;
    const plans = global.ZapporaPricingAPI.getPlans(activePlatform);
    grid.innerHTML = plans.map(renderPlanCard).join('');
    grid.querySelectorAll('[data-plan-cta]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const planId = btn.dataset.planCta;
        const plan = global.ZapporaPricingAPI.getPlanById(planId);
        if (plan && typeof onPlanSelect === 'function') {
          onPlanSelect(plan, activePlatform);
        }
      });
    });
  }

  function mount(container, options) {
    if (!container || !global.ZapporaPricingAPI) return;

    onPlanSelect = options?.onPlanSelect || null;
    activePlatform = options?.defaultPlatform || 'all';

    const charges = global.ZapporaPricingAPI.getPlatformCharges();
    const trust = global.ZapporaPricingAPI.getTrustItems();

    container.innerHTML = `
      <div class="pricing-page">
        ${renderHero()}
        ${renderPlansGrid()}
        ${renderPlatformCharges(charges)}
        ${renderTrustBar(trust)}
      </div>`;

    bindEvents(container);
  }

  global.ZapporaPricing = {
    mount,
    getActivePlatform: () => activePlatform,
    ICONS,
  };
})(typeof window !== 'undefined' ? window : globalThis);
