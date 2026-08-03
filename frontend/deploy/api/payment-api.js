/**
 * Zappora Payment API — Razorpay order creation and checkout.
 */
(function (global) {
  'use strict';

  const DEFAULT_API_URL = 'https://jwhezs3ubc.execute-api.us-east-1.amazonaws.com/prod';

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

    verifyOrderMatchesPlan(body, snapshot);
    return body;
  }

  function openCheckout(order, options) {
    if (typeof global.Razorpay !== 'function') {
      throw new Error('Razorpay checkout is not available.');
    }

    const plan = options?.plan || {};
    const description = plan.planName
      ? `${plan.planName} Plan — ${plan.priceLabel || ''}${plan.period || '/month'}`
      : 'Zappora Subscription';

    const checkout = new global.Razorpay({
      key: order.key,
      amount: order.amount,
      currency: order.currency || 'INR',
      order_id: order.id || order.order_id,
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
    const order = await createOrder(plan, token);
    openCheckout(order, { plan, prefill, notes, onSuccess, onFailure, onDismiss });
    return order;
  }

  global.ZapporaPaymentAPI = {
    createOrder,
    openCheckout,
    startCheckout,
    verifyOrderMatchesPlan,
  };
})(typeof window !== 'undefined' ? window : globalThis);
