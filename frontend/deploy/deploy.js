/**
 * Zappora Deploy Page - entry point.
 */
(function () {
  'use strict';

  function getPageParams() {
    return new URLSearchParams(window.location.search);
  }

  function isPreviewCheckoutFlow() {
    const params = getPageParams();
    return params.get('from') === 'preview' && params.get('intent') === 'checkout';
  }

  function setCheckoutFlowMode(active) {
    document.body.classList.toggle('deploy-checkout-flow', active);
  }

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

  function resolveCheckoutPlan() {
    const params = getPageParams();
    const explicitPlanId = params.get('plan');
    if (!explicitPlanId) {
      return { plan: null, platform: params.get('platform') || 'all' };
    }
    const billing = window.ZapporaBilling?.getSelectedPlan?.();
    const platform = params.get('platform') || billing?.platform || 'all';
    return {
      plan: window.ZapporaPricingAPI?.getPlanById?.(explicitPlanId),
      platform,
    };
  }

  function init() {
    const pricingRoot = document.getElementById('pricing-root');
    const mainEl = document.querySelector('main');
    const checkoutFlow = isPreviewCheckoutFlow();

    setCheckoutFlowMode(checkoutFlow);

    if (window.ZapporaDeployment && mainEl && !checkoutFlow) {
      window.ZapporaDeployment.mount(mainEl);
    }

    if (window.ZapporaCheckout) {
      window.ZapporaCheckout.init({ onComplete: handleCheckoutComplete });
    }

    if (window.ZapporaPricing && pricingRoot && !checkoutFlow) {
      window.ZapporaPricing.mount(pricingRoot, {
        defaultPlatform: 'all',
        onPlanSelect: handlePlanSelect,
      });
    } else if (pricingRoot && checkoutFlow) {
      pricingRoot.hidden = true;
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
    const params = getPageParams();
    if (params.get('from') !== 'preview') return;

    const context = window.ZapporaDeployment?.getFreshPreviewContext?.()
      || window.ZapporaDeployment?.getPreviewContext?.();
    if (!context?.previewUrl && !context?.appName) return;

    window.ZapporaDeployment?.persistPreviewContext?.(context);

    const { plan, platform } = resolveCheckoutPlan();

    const tryOpenOnboarding = () => {
      if (!window.ZapporaOnboarding) return false;
      window.ZapporaOnboarding.open(plan || null, platform);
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
