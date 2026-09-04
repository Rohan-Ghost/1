/**
 * Zappora Payment API — Razorpay order creation and checkout.
 */
(function (global) {
  'use strict';

  const DEFAULT_API_URL = 'https://umb7hbo965.execute-api.us-east-1.amazonaws.com';
  const FALLBACK_RAZORPAY_KEY_ID = 'rzp_test_TJLXeQ9lhCbg0O';

  function getApiUrl() {
    if (global.ZapporaAPIConfig) {
      return global.ZapporaAPIConfig.getApiUrl();
    }
    return global.ZAPPORA_API_URL || DEFAULT_API_URL;
  }

  function getPaymentsUrl() {
    if (global.ZapporaAPIConfig) {
      return global.ZapporaAPIConfig.getPaymentsUrl();
    }
    return `${getApiUrl()}/payments/create-order`;
  }

  function assertPlanSnapshot(plan) {
    if (!plan?.planId) {
      throw new Error('No subscription plan selected.');
    }
    if (!plan.amountPaise || plan.amountPaise <= 0) {
      throw new Error('Selected plan has an invalid price.');
    }
    return plan;
  }

  function normalizeOrderResponse(body) {
    if (!body || typeof body !== 'object') return {};
    if (typeof body.body === 'string') {
      try {
        return JSON.parse(body.body);
      } catch {
        return body;
      }
    }
    if (body.body && typeof body.body === 'object') {
      return body.body;
    }
    return body;
  }

  function resolveRazorpayKey(order) {
    const fromOrder = order?.key || order?.razorpayKey || order?.razorpay_key_id;
    if (fromOrder) return fromOrder;
    if (global.ZapporaAWSConfig?.razorpay?.keyId) {
      return global.ZapporaAWSConfig.razorpay.keyId;
    }
    if (global.ZAPPORA_RAZORPAY_KEY_ID) {
      return global.ZAPPORA_RAZORPAY_KEY_ID;
    }
    return FALLBACK_RAZORPAY_KEY_ID;
  }

  function resolveOrderId(order) {
    return order?.id || order?.order_id || order?.razorpay_order_id || '';
  }

  function resolveOrderAmount(order, plan) {
    const amount = Number(order?.amount ?? order?.plan?.amount ?? plan?.amountPaise);
    return Number.isFinite(amount) ? amount : 0;
  }

  function assertCheckoutReady(order, plan) {
    const key = resolveRazorpayKey(order);
    const orderId = resolveOrderId(order);
    const amount = resolveOrderAmount(order, plan);

    if (!key) {
      throw new Error('Razorpay is not configured. Payment key is missing from the server response.');
    }
    if (!orderId) {
      throw new Error('Payment order could not be created. Please try again.');
    }
    if (!amount) {
      throw new Error('Payment amount is invalid. Please reselect your plan.');
    }

    return { key, orderId, amount };
  }

  function verifyOrderMatchesPlan(order, plan) {
    const expected = assertPlanSnapshot(plan);
    const orderPlan = order?.plan || {};
    const orderAmount = Number(order.amount ?? orderPlan.amount);
    const orderPlanId = orderPlan.planId || order.planId;

    if (orderPlanId && orderPlanId !== expected.planId) {
      throw new Error('Payment order does not match the selected plan.');
    }
    if (orderAmount && orderAmount !== expected.amountPaise) {
      throw new Error('Payment amount does not match the selected plan price.');
    }
    return true;
  }

  async function createOrder(plan, token) {
    const snapshot = assertPlanSnapshot(plan);
    if (!token) {
      throw new Error('Authentication required to start checkout.');
    }

    const response = await fetch(getPaymentsUrl(), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ planId: snapshot.planId }),
    });

    let body = {};
    try {
      body = await response.json();
    } catch {
      body = {};
    }

    if (!response.ok) {
      const message = body.error || body.message || `Payment request failed (HTTP ${response.status})`;
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }

    const order = normalizeOrderResponse(body);
    verifyOrderMatchesPlan(order, snapshot);
    return order;
  }

  let razorpayLoadPromise = null;

  function loadRazorpaySdk() {
    if (typeof global.Razorpay === 'function') return Promise.resolve();
    if (razorpayLoadPromise) return razorpayLoadPromise;

    razorpayLoadPromise = new Promise((resolve, reject) => {
      const existing = document.querySelector('script[data-zappora-razorpay]');
      if (existing) {
        existing.addEventListener('load', () => resolve(), { once: true });
        existing.addEventListener('error', () => reject(new Error('Razorpay checkout failed to load.')), { once: true });
        if (typeof global.Razorpay === 'function') resolve();
        return;
      }
      const script = document.createElement('script');
      script.src = 'https://checkout.razorpay.com/v1/checkout.js';
      script.async = true;
      script.dataset.zapporaRazorpay = 'true';
      script.onload = () => resolve();
      script.onerror = () => reject(new Error('Razorpay checkout failed to load.'));
      document.head.appendChild(script);
    }).catch((error) => {
      razorpayLoadPromise = null;
      throw error;
    });

    return razorpayLoadPromise;
  }

  function openCheckout(order, options) {
    if (typeof global.Razorpay !== 'function') {
      throw new Error('Razorpay checkout is not available.');
    }

    const plan = options?.plan || {};
    const checkoutReady = assertCheckoutReady(order, plan);
    const description = plan.planName
      ? `${plan.planName} Plan — ${plan.priceLabel || ''}${plan.period || '/month'}`
      : 'Zappora Subscription';

    const checkout = new global.Razorpay({
      key: checkoutReady.key,
      amount: checkoutReady.amount,
      currency: order.currency || plan.currency || 'INR',
      order_id: checkoutReady.orderId,
      name: 'Zappora',
      description,
      image: options?.logoUrl || undefined,
      prefill: {
        name: options?.prefill?.name || '',
        email: options?.prefill?.email || '',
        contact: options?.prefill?.contact || '',
      },
      notes: {
        plan_id: plan.planId || order?.plan?.planId || '',
        catalog_plan_id: plan.catalogPlanId || '',
        workspace: options?.notes?.workspace || '',
      },
      theme: { color: '#6C47FF' },
      handler(response) {
        if (typeof options?.onSuccess === 'function') {
          options.onSuccess({
            ...response,
            order,
            plan,
          });
        }
      },
      modal: {
        ondismiss() {
          if (typeof options?.onDismiss === 'function') {
            options.onDismiss();
          }
        },
      },
    });

    checkout.on('payment.failed', (response) => {
      if (typeof options?.onFailure === 'function') {
        options.onFailure(response?.error || response);
      }
    });

    checkout.open();
    return checkout;
  }

  async function startCheckout({ plan, token, prefill, notes, onSuccess, onFailure, onDismiss }) {
    await loadRazorpaySdk();
    const order = await createOrder(plan, token);
    openCheckout(order, { plan, prefill, notes, onSuccess, onFailure, onDismiss });
    return order;
  }

  global.ZapporaPaymentAPI = {
    createOrder,
    openCheckout,
    startCheckout,
    loadRazorpaySdk,
    verifyOrderMatchesPlan,
  };
})(typeof window !== 'undefined' ? window : globalThis);
