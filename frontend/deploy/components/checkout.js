/**
 * Zappora Checkout — trial signup & enterprise contact modals.
 */
(function (global) {
  'use strict';

  let overlay = null;
  let onComplete = null;

  function createModal() {
    if (overlay) return overlay;

    overlay = document.createElement('div');
    overlay.className = 'modal-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.innerHTML = `
      <div class="modal" role="document">
        <div class="modal__header">
          <h2 class="modal__title" id="checkout-modal-title">Start Free Trial</h2>
          <button type="button" class="modal__close" aria-label="Close dialog">&times;</button>
        </div>
        <div class="modal__body" id="checkout-modal-body"></div>
        <div class="modal__footer" id="checkout-modal-footer"></div>
      </div>`;

    document.body.appendChild(overlay);

    overlay.querySelector('.modal__close').addEventListener('click', close);
    overlay.addEventListener('click', (e) => {
      if (e.target === overlay) close();
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && overlay.classList.contains('is-open')) close();
    });

    return overlay;
  }

  function close() {
    if (!overlay) return;
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  function openTrial(plan, platform) {
    const modal = createModal();
    const title = modal.querySelector('#checkout-modal-title');
    const body = modal.querySelector('#checkout-modal-body');
    const footer = modal.querySelector('#checkout-modal-footer');

    title.textContent = 'Start 14-Day Free Trial';

    const priceDisplay = plan.priceLabel + (plan.period || '');
    const platformLabel = platform === 'all' ? 'All Platforms' : platform.charAt(0).toUpperCase() + platform.slice(1);

    body.innerHTML = `
      <div class="checkout-summary">
        <p class="checkout-summary__plan">${plan.name} Plan</p>
        <p class="checkout-summary__price">${priceDisplay}</p>
        <p class="checkout-summary__note">Platform: ${platformLabel} · No credit card required</p>
      </div>
      <form id="checkout-form" novalidate>
        <div class="form-group">
          <label class="form-label" for="checkout-name">Full Name</label>
          <input class="form-input" type="text" id="checkout-name" name="name" placeholder="Your name" required autocomplete="name">
        </div>
        <div class="form-group">
          <label class="form-label" for="checkout-email">Work Email</label>
          <input class="form-input" type="email" id="checkout-email" name="email" placeholder="you@business.com" required autocomplete="email">
        </div>
        <div class="form-group">
          <label class="form-label" for="checkout-business">Business Name</label>
          <input class="form-input" type="text" id="checkout-business" name="business" placeholder="Your business name" required>
        </div>
        <div id="checkout-error" class="form-error" role="alert" hidden></div>
      </form>`;

    footer.innerHTML = `
      <button type="button" class="btn btn--ghost" data-action="cancel">Cancel</button>
      <button type="submit" form="checkout-form" class="btn btn--primary">Start Free Trial</button>`;

    footer.querySelector('[data-action="cancel"]').addEventListener('click', close);

    const form = body.querySelector('#checkout-form');
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const errorEl = body.querySelector('#checkout-error');
      const name = form.name.value.trim();
      const email = form.email.value.trim();
      const business = form.business.value.trim();

      if (!name || !email || !business) {
        errorEl.textContent = 'Please fill in all fields.';
        errorEl.hidden = false;
        return;
      }

      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        errorEl.textContent = 'Please enter a valid email address.';
        errorEl.hidden = false;
        return;
      }

      errorEl.hidden = true;

      const payload = {
        planId: plan.billingPlanId || plan.id,
        catalogPlanId: plan.id,
        planName: plan.name,
        platform,
        name,
        email,
        business,
        price: plan.price,
        amountPaise: plan.amountPaise,
        currency: plan.currency || 'INR',
        trialDays: plan.trialDays || 14,
      };

      if (global.ZapporaDeployAPI) {
        global.ZapporaDeployAPI.startTrial(payload).catch((error) => {
          console.error('[ZapporaCheckout] Trial signup failed:', error);
        });
      }

      close();

      if (typeof onComplete === 'function') {
        onComplete(payload);
      } else {
        showSuccess(plan.name);
      }
    });

    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    body.querySelector('#checkout-name').focus();
  }

  function openContactSales(plan) {
    const modal = createModal();
    const title = modal.querySelector('#checkout-modal-title');
    const body = modal.querySelector('#checkout-modal-body');
    const footer = modal.querySelector('#checkout-modal-footer');

    title.textContent = 'Contact Sales';

    body.innerHTML = `
      <p style="font-size:0.9375rem;color:var(--text-secondary);margin:0 0 1.25rem;line-height:1.55;">
        Tell us about your business needs and our team will craft a custom ${plan.name} plan for you.
      </p>
      <form id="contact-form" novalidate>
        <div class="form-group">
          <label class="form-label" for="contact-name">Full Name</label>
          <input class="form-input" type="text" id="contact-name" name="name" required autocomplete="name">
        </div>
        <div class="form-group">
          <label class="form-label" for="contact-email">Work Email</label>
          <input class="form-input" type="email" id="contact-email" name="email" required autocomplete="email">
        </div>
        <div class="form-group">
          <label class="form-label" for="contact-company">Company</label>
          <input class="form-input" type="text" id="contact-company" name="company" required>
        </div>
        <div class="form-group">
          <label class="form-label" for="contact-message">Message (optional)</label>
          <textarea class="form-input" id="contact-message" name="message" rows="3" placeholder="Tell us about your requirements"></textarea>
        </div>
        <div id="contact-error" class="form-error" role="alert" hidden></div>
      </form>`;

    footer.innerHTML = `
      <button type="button" class="btn btn--ghost" data-action="cancel">Cancel</button>
      <button type="submit" form="contact-form" class="btn btn--primary">Send Request</button>`;

    footer.querySelector('[data-action="cancel"]').addEventListener('click', close);

    const form = body.querySelector('#contact-form');
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const errorEl = body.querySelector('#contact-error');
      const name = form.name.value.trim();
      const email = form.email.value.trim();
      const company = form.company.value.trim();

      if (!name || !email || !company) {
        errorEl.textContent = 'Please fill in all required fields.';
        errorEl.hidden = false;
        return;
      }

      if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
        errorEl.textContent = 'Please enter a valid email address.';
        errorEl.hidden = false;
        return;
      }

      errorEl.hidden = true;

      if (global.ZapporaDeployAPI) {
        global.ZapporaDeployAPI.contactSales({
          planId: plan.id,
          name,
          email,
          company,
          message: form.message.value.trim(),
        }).catch((error) => {
          console.error('[ZapporaCheckout] Contact sales failed:', error);
        });
      }

      close();
      showSuccess('Enterprise inquiry sent');
    });

    modal.classList.add('is-open');
    modal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
    body.querySelector('#contact-name').focus();
  }

  function showSuccess(message) {
    const toast = document.createElement('div');
    toast.setAttribute('role', 'status');
    toast.style.cssText = `
      position:fixed;bottom:1.5rem;left:50%;transform:translateX(-50%);
      background:linear-gradient(160deg,#8a3293 70%,#473091 100%);
      color:#fff;padding:0.875rem 1.5rem;border-radius:9999px;
      font-size:0.875rem;font-weight:600;z-index:300;
      box-shadow:0 8px 32px rgba(138,50,147,0.35);
      animation:slideUp 0.3s ease;
    `;
    toast.textContent = `✓ ${message} — we'll be in touch soon!`;
    document.body.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transition = 'opacity 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, 4000);
  }

  function handlePlanSelect(plan, platform) {
    if (plan.id === 'enterprise') {
      openContactSales(plan);
    } else {
      openTrial(plan, platform);
    }
  }

  function init(options) {
    onComplete = options?.onComplete || null;
  }

  global.ZapporaCheckout = {
    init,
    openTrial,
    openContactSales,
    handlePlanSelect,
    close,
  };
})(typeof window !== 'undefined' ? window : globalThis);
