/**
 * Zappora Billing — session billing state helpers.
 */
(function (global) {
  'use strict';

  const STORAGE_KEY = 'zappora_billing';

  function read() {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function write(data) {
    try {
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(data));
    } catch { /* quota exceeded */ }
  }

  function setSelectedPlan(planId, platform) {
    const plan = global.ZapporaPricingAPI?.getPlanById(planId);
    if (!plan) return null;

    const billing = {
      planId: plan.id,
      planName: plan.name,
      price: plan.price,
      priceLabel: plan.priceLabel,
      period: plan.period,
      platform: platform || 'all',
      selectedAt: new Date().toISOString(),
    };

    write(billing);
    return billing;
  }

  function getSelectedPlan() {
    return read();
  }

  function clear() {
    sessionStorage.removeItem(STORAGE_KEY);
  }

  function formatBillingSummary() {
    const billing = read();
    if (!billing) return null;

    const platformLabel =
      billing.platform === 'all'
        ? 'All Platforms'
        : billing.platform.charAt(0).toUpperCase() + billing.platform.slice(1);

    return {
      ...billing,
      platformLabel,
      displayPrice: billing.priceLabel + (billing.period || ''),
    };
  }

  global.ZapporaBilling = {
    setSelectedPlan,
    getSelectedPlan,
    clear,
    formatBillingSummary,
  };
})(typeof window !== 'undefined' ? window : globalThis);
