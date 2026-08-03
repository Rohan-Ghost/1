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

  function setSelectedPlan(planOrId, platform) {
    const snapshot = global.ZapporaPricingAPI?.toBillingSnapshot(planOrId, platform);
    if (!snapshot) return null;
    write(snapshot);
    return snapshot;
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
      displayPrice: `${billing.priceLabel || ''}${billing.period || ''}`,
      monthlyPrice: billing.price,
      amountPaise: billing.amountPaise,
    };
  }

  global.ZapporaBilling = {
    setSelectedPlan,
    getSelectedPlan,
    clear,
    formatBillingSummary,
  };
})(typeof window !== 'undefined' ? window : globalThis);
