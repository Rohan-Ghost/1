/**
 * Zappora Preview Runtime — shared mock behavior engine.
 * Unique UI stays AI-generated; this layer powers working login, dashboard,
 * bookings, and plans with session-scoped simulated data.
 */
(function (global) {
  'use strict';

  const STORAGE_KEY = 'zappora_preview_runtime_state';
  const PROTOCOL = 'zappora-preview';

  function safeParse(raw) {
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function readStorage(key) {
    try {
      return sessionStorage.getItem(key) || localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function resolveRole(email, state) {
    const normalized = String(email || '').toLowerCase().trim();
    const matched = state.users.find((item) => item.email.toLowerCase() === normalized);
    if (matched) return matched.role;

    if (/^(admin|owner|manager)@/.test(normalized) || normalized.includes('@admin.')) {
      return 'owner';
    }
    if (/^staff@/.test(normalized)) {
      return 'staff';
    }
    return 'customer';
  }

  function buildConfigFromStorage() {
    const inline = global.__ZAPPORA_PREVIEW_CONFIG__ || {};
    const businessConfig = safeParse(readStorage('zappora_business_config')) || inline.businessConfiguration;
    return {
      appName: inline.appName || readStorage('zappora_app_name') || businessConfig?.businessName,
      prompt: inline.prompt || readStorage('zappora_app_prompt') || '',
      color: inline.color || readStorage('zappora_app_color') || '#8a3293',
      jobId: inline.jobId || readStorage('zappora_job_id') || readStorage('zappora_preview_url') || '',
      previewUrl: inline.previewUrl || readStorage('zappora_preview_url') || '',
      businessConfiguration: businessConfig || {
        businessName: inline.appName || readStorage('zappora_app_name') || 'My Business',
        businessCategory: global.ZapporaPreviewMockData?.inferCategory(inline.prompt || readStorage('zappora_app_prompt')),
      },
    };
  }

  function loadState() {
    const saved = safeParse(sessionStorage.getItem(STORAGE_KEY));
    if (saved?.business?.name) return saved;
    const dataset = global.ZapporaPreviewMockData.buildDataset(buildConfigFromStorage());
    persistState(dataset);
    return dataset;
  }

  function persistState(state) {
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    return state;
  }

  function emit(type, detail) {
    const event = new CustomEvent('zappora-preview-runtime', { detail: { type, ...detail } });
    global.dispatchEvent(event);
    if (global.parent && global.parent !== global) {
      global.parent.postMessage({ protocol: PROTOCOL, type, ...detail }, '*');
    }
  }

  function login(email, password) {
    const state = loadState();
    if (String(password || '') !== 'demo') {
      throw new Error('Use password "demo" for preview login.');
    }

    const normalized = String(email || '').toLowerCase().trim();
    const matched = state.users.find((item) => item.email.toLowerCase() === normalized);
    const role = resolveRole(normalized, state);
    const displayName = matched?.name
      || normalized.split('@')[0].replace(/[._-]+/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
      || 'User';

    const user = {
      id: matched?.id || `user-${normalized}`,
      role,
      email: normalized,
      name: displayName,
    };

    state.auth = {
      user,
      token: `mock-${user.id}`,
    };
    persistState(state);
    emit('auth.login', { user: state.auth.user });
    return state.auth;
  }

  function logout() {
    const state = loadState();
    state.auth = { user: null, token: null };
    persistState(state);
    emit('auth.logout', {});
    return state;
  }

  function getSession() {
    const state = loadState();
    return {
      authenticated: Boolean(state.auth?.user),
      user: state.auth?.user || null,
      business: state.business,
      subscription: state.subscription,
    };
  }

  function getDashboard() {
    const state = loadState();
    return {
      ...state.dashboard,
      businessName: state.business.name,
      category: state.business.category,
    };
  }

  function listBookings() {
    return loadState().bookings.slice().sort((a, b) => new Date(a.start) - new Date(b.start));
  }

  function listServices() {
    return loadState().services;
  }

  function listStaff() {
    return loadState().staff;
  }

  function listPlans() {
    return loadState().plans;
  }

  function createBooking({ serviceId, staffId, customerName, start }) {
    const state = loadState();
    const service = state.services.find((item) => item.id === serviceId) || state.services[0];
    if (!service) throw new Error('No services available for booking.');

    const booking = {
      id: `book-${Date.now()}`,
      customer: customerName || 'Walk-in Customer',
      customerId: `cust-new-${Date.now()}`,
      serviceId: service.id,
      serviceName: service.name,
      staffId: staffId || state.staff[0]?.id,
      start: start || new Date(Date.now() + 86400000).toISOString(),
      status: 'confirmed',
      amount: service.price,
    };

    state.bookings.push(booking);
    state.dashboard.todayBookings += 1;
    state.dashboard.recentActivity.unshift({
      id: booking.id,
      label: `${booking.customer} booked ${booking.serviceName}`,
      time: booking.start,
    });
    state.dashboard.recentActivity = state.dashboard.recentActivity.slice(0, 8);
    persistState(state);
    emit('booking.created', { booking });
    return booking;
  }

  function selectPlan(planId) {
    const state = loadState();
    const plan = state.plans.find((item) => item.id === planId);
    if (!plan) throw new Error('Plan not found.');

    state.subscription = {
      planId: plan.id,
      planName: plan.name,
      price: plan.price,
      selectedAt: new Date().toISOString(),
      status: 'active',
      previewOnly: true,
    };
    persistState(state);
    emit('plan.selected', { subscription: state.subscription });
    return state.subscription;
  }

  function mockPayment({ amount, method }) {
    const state = loadState();
    const payment = {
      id: `pay-${Date.now()}`,
      amount: amount || state.subscription?.price || 0,
      method: method || 'UPI',
      status: 'succeeded',
      previewOnly: true,
      createdAt: new Date().toISOString(),
    };
    emit('payment.completed', { payment });
    return payment;
  }

  function reset() {
    sessionStorage.removeItem(STORAGE_KEY);
    return loadState();
  }

  function handleMessage(event) {
    const data = event.data;
    if (!data || data.protocol !== PROTOCOL || !data.action) return null;

    const actions = {
      'session.get': () => getSession(),
      'dashboard.get': () => getDashboard(),
      'bookings.list': () => listBookings(),
      'services.list': () => listServices(),
      'staff.list': () => listStaff(),
      'plans.list': () => listPlans(),
      'auth.login': () => login(data.email, data.password),
      'auth.logout': () => logout(),
      'booking.create': () => createBooking(data),
      'plan.select': () => selectPlan(data.planId),
      'payment.mock': () => mockPayment(data),
      'runtime.reset': () => reset(),
    };

    const handler = actions[data.action];
    if (!handler) return null;

    try {
      const result = handler();
      if (event.source && event.source.postMessage) {
        event.source.postMessage(
          { protocol: PROTOCOL, type: 'response', requestId: data.requestId, ok: true, result },
          event.origin || '*'
        );
      }
      return result;
    } catch (error) {
      if (event.source && event.source.postMessage) {
        event.source.postMessage(
          {
            protocol: PROTOCOL,
            type: 'response',
            requestId: data.requestId,
            ok: false,
            error: error.message || 'Preview runtime error',
          },
          event.origin || '*'
        );
      }
      return null;
    }
  }

  function installMessageBridge() {
    if (global.__zapporaPreviewBridgeInstalled) return;
    global.__zapporaPreviewBridgeInstalled = true;
    global.addEventListener('message', handleMessage);
  }

  installMessageBridge();

  global.ZapporaPreviewRuntime = {
    PROTOCOL,
    loadState,
    reset,
    getSession,
    getDashboard,
    listBookings,
    listServices,
    listStaff,
    listPlans,
    login,
    logout,
    createBooking,
    selectPlan,
    mockPayment,
    handleMessage,
    installMessageBridge,
  };
})(typeof window !== 'undefined' ? window : globalThis);
