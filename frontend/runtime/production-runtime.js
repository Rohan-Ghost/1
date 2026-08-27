/**
 * Zappora Production Runtime — connects generated apps to live tenant API.
 * Replaces preview mock data after payment / SF2 deployment.
 */
(function (global) {
  'use strict';

  const SDK_VERSION = '1.0.0';

  function readConfig() {
    return global.__ZAPPORA_PRODUCTION_CONFIG__ || global.__ZAPPORA_PREVIEW_CONFIG__ || {};
  }

  function apiBase(config) {
    const base = (config.apiUrl || '').replace(/\/$/, '');
    if (base) return base;
    const tenantId = config.tenantId || '';
    if (tenantId && config.platformApiBase) {
      return `${config.platformApiBase.replace(/\/$/, '')}/${tenantId}`;
    }
    return '';
  }

  function headers(config) {
    const h = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (config.apiKey) h['X-Tenant-Api-Key'] = config.apiKey;
    let token = config.accessToken;
    if (!token) {
      for (const source of [sessionStorage, localStorage]) {
        try {
          const raw = source.getItem('zappora.auth.tokens');
          if (!raw) continue;
          const stored = JSON.parse(raw);
          if (stored.expiresAt > Date.now()) {
            token = stored.accessToken || stored.idToken;
            break;
          }
        } catch {
          /* ignore */
        }
      }
    }
    if (!token) token = localStorage.getItem('zappora_access_token');
    if (token) h.Authorization = `Bearer ${token}`;
    return h;
  }

  async function request(config, path, options) {
    const base = apiBase(config);
    if (!base) throw new Error('Production API URL is not configured.');
    const url = `${base}${path.startsWith('/') ? path : `/${path}`}`;
    const res = await fetch(url, {
      ...options,
      headers: { ...headers(config), ...(options?.headers || {}) },
    });
    let body = {};
    try { body = await res.json(); } catch { body = {}; }
    if (!res.ok) throw new Error(body.error || `API error ${res.status}`);
    return body;
  }

  const ProductionRuntime = {
    version: SDK_VERSION,
    mode: 'production',

    getConfig() {
      return readConfig();
    },

    async health() {
      return request(readConfig(), '/health', { method: 'GET' });
    },

    async getServices() {
      const data = await request(readConfig(), '/services', { method: 'GET' });
      return data.services || [];
    },

    async getBookings() {
      const data = await request(readConfig(), '/bookings', { method: 'GET' });
      return data.bookings || [];
    },

    async createBooking(booking) {
      return request(readConfig(), '/bookings', {
        method: 'POST',
        body: JSON.stringify(booking),
      });
    },

    async getCustomers() {
      const data = await request(readConfig(), '/customers', { method: 'GET' });
      return data.customers || [];
    },

    async createCustomer(customer) {
      return request(readConfig(), '/customers', {
        method: 'POST',
        body: JSON.stringify(customer),
      });
    },

    async getAnalytics() {
      return request(readConfig(), '/analytics/summary', { method: 'GET' });
    },

    async signIn(email, password) {
      const result = await request(readConfig(), '/auth/signin', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      });
      if (result.accessToken) {
        localStorage.setItem('zappora_access_token', result.accessToken);
        readConfig().accessToken = result.accessToken;
      }
      return result;
    },

    async signUp(email, password, name) {
      return request(readConfig(), '/auth/signup', {
        method: 'POST',
        body: JSON.stringify({ email, password, name }),
      });
    },

    /** Drop-in compatibility with preview runtime session shape */
    async loadSession() {
      const config = readConfig();
      const [services, bookings, analytics] = await Promise.all([
        this.getServices().catch(() => []),
        this.getBookings().catch(() => []),
        this.getAnalytics().catch(() => ({})),
      ]);
      return {
        authenticated: Boolean(localStorage.getItem('zappora_access_token')),
        business: {
          name: config.appName || 'Business',
          category: config.businessConfiguration?.businessCategory || config.vertical,
        },
        services,
        bookings,
        analytics,
        subscription: { status: 'active', plan: config.planId || 'launch' },
      };
    },
  };

  global.ZapporaProductionRuntime = ProductionRuntime;

  if (global.ZapporaPreviewRuntime && readConfig().apiUrl) {
    global.ZapporaPreviewRuntime.loadSession = () => ProductionRuntime.loadSession();
    global.ZapporaPreviewRuntime.createBooking = (b) => ProductionRuntime.createBooking(b);
    global.ZapporaPreviewRuntime.listBookings = () => ProductionRuntime.getBookings();
    global.ZapporaPreviewRuntime.listServices = () => ProductionRuntime.getServices();
  }
})(typeof window !== 'undefined' ? window : globalThis);
