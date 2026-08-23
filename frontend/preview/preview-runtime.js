/**
 * Zappora Preview Runtime SDK — Layer 2 behavior engine.
 * Unique UI stays AI-generated (Layer 1); this supplies mock API contracts,
 * session state, and events. Like Stripe Elements for preview apps.
 *
 * @module ZapporaPreviewRuntime
 */
(function (global) {
  'use strict';

  const PROTOCOL = 'zappora-preview';
  const SDK_VERSION = '4.3.0';
  const DEFAULT_PASSWORD = 'demo';

  let sessionCache = null;
  let sessionCacheKey = '';

  /** @typedef {'owner'|'admin'|'staff'|'customer'} UserRole */
  /** @typedef {{ id: string, role: UserRole, email: string, name: string }} PreviewUser */
  /** @typedef {{ authenticated: boolean, user: PreviewUser|null, business: object, subscription: object|null }} Session */
  /** @typedef {{ id: string, customer: string, serviceName: string, start: string, status: string, amount: number }} Booking */
  /** @typedef {{ id: string, name: string, price: number, durationMin?: number }} Service */
  /** @typedef {{ id: string, name: string, price: number, period: string, features: string[] }} Plan */

  class PreviewRuntimeError extends Error {
  /**
   * @param {string} code
   * @param {string} message
   */
    constructor(code, message) {
      super(message);
      this.name = 'PreviewRuntimeError';
      this.code = code;
    }
  }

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

  function resolveSessionKey(config) {
    const appName = config.appName || config.businessConfiguration?.businessName || 'default';
    const jobId = config.jobId || config.previewUrl || '';
    const seed = global.ZapporaPreviewMockData?.hashString(`${appName}|${jobId}`) || 0;
    return `zappora_preview_runtime_state_${seed}`;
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

  let storageKey = 'zappora_preview_runtime_state';
  let memoryState = null;

  function refreshStorageKey() {
    storageKey = resolveSessionKey(buildConfigFromStorage());
    return storageKey;
  }

  function loadState() {
    refreshStorageKey();
    if (sessionCache && sessionCacheKey === storageKey && sessionCache.business?.name) {
      return sessionCache;
    }
    try {
      const saved = safeParse(sessionStorage.getItem(storageKey));
      if (saved?.business?.name) {
        sessionCache = saved;
        sessionCacheKey = storageKey;
        memoryState = saved;
        return saved;
      }
    } catch {
      /* sessionStorage may be blocked in embedded preview iframes */
    }
    if (memoryState?.business?.name && sessionCacheKey === storageKey) return memoryState;

    const dataset = global.ZapporaPreviewMockData.buildDataset(buildConfigFromStorage());
    persistState(dataset);
    return dataset;
  }

  function persistState(state) {
    memoryState = state;
    sessionCache = state;
    sessionCacheKey = storageKey;
    try {
      sessionStorage.setItem(storageKey, JSON.stringify(state));
    } catch {
      /* in-memory fallback for sandboxed / cross-origin preview iframes */
    }
    return state;
  }

  function emit(type, detail) {
    const payload = { type, ...detail };
    global.dispatchEvent(new CustomEvent('zappora-preview-runtime', { detail: payload }));
    if (global.parent && global.parent !== global) {
      global.parent.postMessage({ protocol: PROTOCOL, ...payload }, '*');
    }
  }

  function resolveRole(email, state) {
    const normalized = String(email || '').toLowerCase().trim();
    const matched = state.users.find((item) => item.email.toLowerCase() === normalized);
    if (matched) return matched.role;
    if (/^(admin|owner|manager)@/.test(normalized) || normalized.includes('@admin.')) return 'owner';
    if (/^staff@/.test(normalized)) return 'staff';
    return 'customer';
  }

  function requireAuth() {
    const session = getSession();
    if (!session.authenticated) {
      throw new PreviewRuntimeError('AUTH_REQUIRED', 'Sign in required.');
    }
    return session.user;
  }

  /** @returns {Session} */
  function getSession() {
    const state = loadState();
    const user = state.auth?.user || null;
    return {
      authenticated: Boolean(user),
      user,
      business: state.business,
      subscription: state.subscription,
    };
  }

  function login(email, password, options) {
    const opts = options || {};
    const state = loadState();
    const normalized = String(email || '').toLowerCase().trim();
    if (!normalized.includes('@')) {
      throw new PreviewRuntimeError('INVALID_EMAIL', 'Enter a valid email address.');
    }

    const pwd = String(password ?? '').trim();
    if (!pwd && !opts.allowEmptyPassword) {
      throw new PreviewRuntimeError('INVALID_CREDENTIALS', 'Password is required. Use "demo" or click Continue with demo account.');
    }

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

    state.auth = { user, token: `mock-${user.id}` };
    persistState(state);
    if (!opts.silent) emit('auth.login', { user });
    return state.auth;
  }

  function loginWithDemo(email) {
    const state = loadState();
    const normalized = String(email || defaultAdminEmail(state.business?.name)).toLowerCase().trim();
    return login(normalized, DEFAULT_PASSWORD, { silent: true });
  }

  function defaultAdminEmail(businessName) {
    const slug = String(businessName || 'business').toLowerCase().replace(/[^a-z0-9]+/g, '').slice(0, 16) || 'business';
    return `admin@${slug}.in`;
  }

  function logout() {
    const state = loadState();
    state.auth = { user: null, token: null };
    persistState(state);
    sessionCache = state;
    emit('auth.logout', {});
    return state;
  }

  /** @returns {object} */
  function getDashboard() {
    const state = loadState();
    return {
      ...state.dashboard,
      businessName: state.business.name,
      category: state.business.category,
    };
  }

  function getStats() {
    const dash = getDashboard();
    return {
      todayBookings: dash.todayBookings,
      pendingBookings: dash.pendingBookings,
      activeCustomers: dash.activeCustomers,
      monthlyRevenue: dash.monthlyRevenue,
    };
  }

  function getRecentBookings(limit = 6) {
    return listBookings().slice(0, limit);
  }

  /** @returns {Booking[]} */
  function listBookings() {
    return loadState().bookings.slice().sort((a, b) => new Date(a.start) - new Date(b.start));
  }

  /** @param {string} bookingId @returns {Booking|undefined} */
  function getBooking(bookingId) {
    return loadState().bookings.find((item) => item.id === bookingId);
  }

  /** @returns {Service[]} */
  function listServices() {
    return loadState().services;
  }

  function listStaff() {
    return loadState().staff;
  }

  function listCustomers() {
    return loadState().customers || [];
  }

  function listNotifications() {
    return loadState().notifications || [];
  }

  function getDomainPack() {
    const state = loadState();
    const name = state.business?.name || '';
    return global.ZapporaPreviewDomainPacks?.resolve(state.business?.category, name) || null;
  }

  function submitContactInquiry(input = {}) {
    const state = loadState();
    const inquiry = {
      id: `inq-${Date.now()}`,
      name: String(input.name || 'Visitor').trim().slice(0, 80),
      email: String(input.email || '').trim().slice(0, 120),
      phone: String(input.phone || '').trim().slice(0, 20),
      message: String(input.message || '').trim().slice(0, 2000),
      createdAt: new Date().toISOString(),
    };
    if (!inquiry.message && !inquiry.email) {
      throw new PreviewRuntimeError('CONTACT_INVALID', 'Please enter a message or email.');
    }
    state.contactInquiries = state.contactInquiries || [];
    state.contactInquiries.unshift(inquiry);
    state.notifications = state.notifications || [];
    state.notifications.unshift({
      id: `note-${Date.now()}`,
      title: `New inquiry from ${inquiry.name}`,
      body: inquiry.message.slice(0, 140) || inquiry.email,
      time: inquiry.createdAt,
      type: 'contact',
    });
    state.notifications = state.notifications.slice(0, 12);
    persistState(state);
    emit('contact.submitted', { inquiry });
    return inquiry;
  }

  function listFaqs() {
    const pack = getDomainPack();
    return pack?.marketing?.faqs || [];
  }

  function getContactInfo() {
    const pack = getDomainPack();
    return pack?.marketing?.contact || { phone: '+91 98765 43210', email: 'hello@business.in', address: 'India', hours: 'Mon–Sat · 9 AM – 6 PM' };
  }

  /** @returns {Plan[]} */
  function listPlans() {
    return loadState().plans;
  }

  /**
   * @param {{ serviceId?: string, staffId?: string, customerName?: string, start?: string }} input
   * @returns {Booking}
   */
  function createBooking(input = {}) {
    const state = loadState();
    const service = state.services.find((item) => item.id === input.serviceId) || state.services[0];
    if (!service) throw new PreviewRuntimeError('NO_SERVICES', 'No services available for booking.');

    const booking = {
      id: `book-${Date.now()}`,
      customer: input.customerName || 'Walk-in Customer',
      customerId: `cust-new-${Date.now()}`,
      serviceId: service.id,
      serviceName: service.name,
      staffId: input.staffId || state.staff[0]?.id,
      staffName: state.staff.find((s) => s.id === (input.staffId || state.staff[0]?.id))?.name || '',
      start: input.start || new Date(Date.now() + 86400000).toISOString(),
      status: input.status || 'confirmed',
      amount: service.price,
      paymentStatus: input.paymentStatus || (input.skipPayment ? 'pending' : 'paid'),
      reference: input.reference || `BK-${Date.now()}`,
    };

    state.bookings.push(booking);
    if (booking.status === 'confirmed') {
      state.dashboard.todayBookings += 1;
    } else if (booking.status === 'pending') {
      state.dashboard.pendingBookings += 1;
    }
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

  /** @param {string} bookingId @returns {Booking} */
  function cancelBooking(bookingId) {
    const state = loadState();
    const booking = state.bookings.find((item) => item.id === bookingId);
    if (!booking) throw new PreviewRuntimeError('BOOKING_NOT_FOUND', 'Booking not found.');
    const wasConfirmed = booking.status === 'confirmed';
    booking.status = 'cancelled';
    if (wasConfirmed) {
      state.dashboard.todayBookings = Math.max(0, state.dashboard.todayBookings - 1);
    }
    persistState(state);
    emit('booking.cancelled', { booking });
    return booking;
  }

  /** @param {string} planId */
  function selectPlan(planId) {
    const state = loadState();
    const plan = state.plans.find((item) => item.id === planId);
    if (!plan) throw new PreviewRuntimeError('PLAN_NOT_FOUND', 'Plan not found.');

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

  function mockPayment({ amount, method, reference, bookingId } = {}) {
    const state = loadState();
    const payment = {
      id: `pay-${Date.now()}`,
      amount: amount || state.subscription?.price || 0,
      method: method || 'UPI',
      status: 'succeeded',
      reference: reference || `PAY-${Date.now()}`,
      bookingId: bookingId || null,
      previewOnly: true,
      createdAt: new Date().toISOString(),
    };

    if (bookingId) {
      const booking = state.bookings.find((item) => item.id === bookingId);
      if (booking) {
        const wasPending = booking.status === 'pending';
        booking.paymentStatus = 'paid';
        booking.status = 'confirmed';
        if (wasPending) {
          state.dashboard.todayBookings += 1;
          state.dashboard.pendingBookings = Math.max(0, state.dashboard.pendingBookings - 1);
        }
      }
    }

    persistState(state);
    emit('payment.completed', { payment });
    return payment;
  }

  function createBookingWithPayment(input = {}) {
    const reference = input.reference || `BK-${Date.now()}`;
    const booking = createBooking({ ...input, reference, skipPayment: true, status: 'pending', paymentStatus: 'pending' });
    const payment = mockPayment({ amount: booking.amount, reference, bookingId: booking.id, method: input.method || 'UPI' });
    return { booking, payment };
  }

  function reset() {
    sessionStorage.removeItem(storageKey);
    return loadState();
  }

  function handleMessage(event) {
    const data = event.data;
    if (!data || data.protocol !== PROTOCOL || !data.action) return null;

    const actions = {
      'session.get': () => getSession(),
      'dashboard.get': () => getDashboard(),
      'dashboard.stats': () => getStats(),
      'dashboard.recentBookings': () => getRecentBookings(data.limit),
      'bookings.list': () => listBookings(),
      'bookings.get': () => getBooking(data.bookingId),
      'services.list': () => listServices(),
      'staff.list': () => listStaff(),
      'customers.list': () => listCustomers(),
      'notifications.list': () => listNotifications(),
      'domainPack.get': () => getDomainPack(),
      'plans.list': () => listPlans(),
      'auth.login': () => login(data.email, data.password),
      'auth.logout': () => logout(),
      'booking.create': () => createBooking(data),
      'booking.createWithPayment': () => createBookingWithPayment(data),
      'booking.cancel': () => cancelBooking(data.bookingId),
      'plan.select': () => selectPlan(data.planId),
      'payment.mock': () => mockPayment(data),
      'runtime.reset': () => reset(),
    };

    const handler = actions[data.action];
    if (!handler) return null;

    try {
      const result = handler();
      if (event.source?.postMessage) {
        event.source.postMessage(
          { protocol: PROTOCOL, type: 'response', requestId: data.requestId, ok: true, result },
          event.origin || '*'
        );
      }
      return result;
    } catch (error) {
      if (event.source?.postMessage) {
        event.source.postMessage(
          {
            protocol: PROTOCOL,
            type: 'response',
            requestId: data.requestId,
            ok: false,
            error: error.message || 'Preview runtime error',
            code: error.code || 'RUNTIME_ERROR',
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

  const auth = { login, logout, getSession, requireAuth, loginWithDemo };
  const bookings = { list: listBookings, get: getBooking, create: createBooking, cancel: cancelBooking };
  const plans = { list: listPlans, select: selectPlan };
  const dashboard = { get: getDashboard, getStats, getRecentBookings };
  const services = { list: listServices };
  const staff = { list: listStaff };
  const customers = { list: listCustomers };
  const notifications = { list: listNotifications };
  const domainPack = { get: getDomainPack };
  const payments = { mock: mockPayment };
  const contact = { submit: submitContactInquiry, getInfo: getContactInfo, listFaqs: listFaqs };

  global.ZapporaPreviewRuntime = {
    PROTOCOL,
    VERSION: SDK_VERSION,
    PreviewRuntimeError,
    loadState,
    reset,
    auth,
    bookings,
    plans,
    dashboard,
    services,
    staff,
    customers,
    notifications,
    domainPack,
    payments,
    contact,
    createBookingWithPayment,
    // Backward-compatible flat API
    getSession,
    login,
    loginWithDemo,
    logout,
    getDashboard,
    listBookings,
    getBooking,
    listServices,
    listStaff,
    listPlans,
    createBooking,
    cancelBooking,
    selectPlan,
    mockPayment,
    listCustomers,
    listNotifications,
    getDomainPack,
    submitContactInquiry,
    listFaqs,
    getContactInfo,
    handleMessage,
    installMessageBridge,
  };
})(typeof window !== 'undefined' ? window : globalThis);
