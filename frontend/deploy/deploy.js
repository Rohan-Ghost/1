/**
 * Zappora Deploy Page - entry point.
 */
(function () {
  'use strict';

  function toggleMobileNav() {
    const nav = document.getElementById('mobile-nav');
    const btn = document.getElementById('mobile-menu-btn');
    if (!nav || !btn) return;

    const isOpen = nav.classList.toggle('is-open');
    btn.setAttribute('aria-expanded', String(isOpen));
  }

  function handlePlanSelect(plan, platform) {
    if (window.ZapporaBilling) {
      window.ZapporaBilling.setSelectedPlan(plan.id, platform);
    }

    if (plan.id === 'enterprise' && window.ZapporaCheckout) {
      window.ZapporaCheckout.handlePlanSelect(plan, platform);
      return;
    }

    if (window.ZapporaOnboarding) {
      window.ZapporaOnboarding.open(plan, platform);
    }
  }

  function handleCheckoutComplete(payload) {
    if (window.ZapporaBilling) {
      window.ZapporaBilling.setSelectedPlan(payload.catalogPlanId || payload.planId, payload.platform);
    }

    const previewUrl = window.ZapporaDeployment?.getPreviewUrl();
    if (previewUrl && window.ZapporaDeployAPI) {
      window.ZapporaDeployAPI.createDeployment({
        previewUrl,
        planId: payload.planId,
        email: payload.email,
        business: payload.business,
      }).catch((error) => {
        console.error('[ZapporaDeploy] Background deployment failed:', error);
      });
    }
  }

  function init() {
    const pricingRoot = document.getElementById('pricing-root');
    const mainEl = document.querySelector('main');

    if (window.ZapporaDeployment && mainEl) {
      window.ZapporaDeployment.mount(mainEl);
    }

    if (window.ZapporaCheckout) {
      window.ZapporaCheckout.init({ onComplete: handleCheckoutComplete });
    }

    if (window.ZapporaPricing && pricingRoot) {
      window.ZapporaPricing.mount(pricingRoot, {
        defaultPlatform: 'all',
        onPlanSelect: handlePlanSelect,
      });
    }

    const menuBtn = document.getElementById('mobile-menu-btn');
    if (menuBtn) {
      menuBtn.addEventListener('click', toggleMobileNav);
    }

    document.querySelectorAll('.mobile-nav a').forEach((link) => {
      link.addEventListener('click', () => {
        document.getElementById('mobile-nav')?.classList.remove('is-open');
        document.getElementById('mobile-menu-btn')?.setAttribute('aria-expanded', 'false');
      });
    });

    handlePreviewDeepLink();
  }

  function handlePreviewDeepLink() {
    const params = new URLSearchParams(window.location.search);
    if (params.get('from') !== 'preview') return;

    const context = window.ZapporaDeployment?.getPreviewContext?.();
    if (!context?.previewUrl) return;

    const planId = params.get('plan') || 'launch_monthly';
    const platform = params.get('platform') || 'web';
    const plan = window.ZapporaPricingAPI?.getPlanById?.(planId);

    if (params.get('intent') === 'checkout') {
      const pricingRoot = document.getElementById('pricing-root');
      if (pricingRoot) {
        pricingRoot.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    }

    const tryOpenOnboarding = () => {
      if (!window.ZapporaOnboarding || !plan) return false;
      window.ZapporaOnboarding.open(plan, platform);
      return true;
    };

    if (!tryOpenOnboarding()) {
      window.setTimeout(tryOpenOnboarding, 400);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
