/**
 * Zappora Production Runtime — live tenant API, multi-role auth, Razorpay, dark mode.
 */
(function (global) {
  'use strict';

  const SDK_VERSION = '2.0.0';
  const PROTOCOL = 'zappora-production';
  const AUTH_KEY = 'zappora.production.session';
  const THEME_KEY = 'zappora.theme';

  const PUBLIC_GET = /^\/(health|config|feed|services|stylists|slots(\/|$)?|auth\/oauth\/config)/;
  const PUBLIC_POST = /^\/(auth\/(signup|signin|oauth\/callback|oauth\/authorize)|bookings)$/;

  function readConfig() {
    return global.__ZAPPORA_PRODUCTION_CONFIG__ || global.__ZAPPORA_PREVIEW_CONFIG__ || {};
  }

  function isPublicRequest(path, method) {
    const normalized = path.startsWith('/') ? path : `/${path}`;
    const verb = (method || 'GET').toUpperCase();
    if (verb === 'GET' && PUBLIC_GET.test(normalized)) return true;
    if (verb === 'POST' && PUBLIC_POST.test(normalized)) return true;
    return false;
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

  function getSession() {
    try {
      const raw = localStorage.getItem(AUTH_KEY);
      if (!raw) return { authenticated: false, user: null };
      const session = JSON.parse(raw);
      if (session.expiresAt && session.expiresAt < Date.now()) {
        localStorage.removeItem(AUTH_KEY);
        return { authenticated: false, user: null };
      }
      return { authenticated: true, user: session.user || null, token: session.token };
    } catch {
      return { authenticated: false, user: null };
    }
  }

  function saveSession(user, token, expiresIn) {
    const session = {
      user,
      token,
      expiresAt: Date.now() + (expiresIn || 3600) * 1000,
    };
    localStorage.setItem(AUTH_KEY, JSON.stringify(session));
    if (token) localStorage.setItem('zappora_access_token', token);
    emit('auth.login', { user });
  }

  function clearSession() {
    localStorage.removeItem(AUTH_KEY);
    localStorage.removeItem('zappora_access_token');
    emit('auth.logout', {});
  }

  function headers(config, path, method) {
    const h = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (!isPublicRequest(path, method) && config.apiKey) {
      h['X-Tenant-Api-Key'] = config.apiKey;
    }
    const session = getSession();
    const token = session.token || config.accessToken || localStorage.getItem('zappora_access_token');
    if (token) h.Authorization = `Bearer ${token}`;
    return h;
  }

  async function request(config, path, options) {
    const base = apiBase(config);
    if (!base) throw new Error('Production API URL is not configured.');
    const method = options?.method || 'GET';
    const url = `${base}${path.startsWith('/') ? path : `/${path}`}`;
    const res = await fetch(url, {
      ...options,
      headers: { ...headers(config, path, method), ...(options?.headers || {}) },
    });
    let body = {};
    try { body = await res.json(); } catch { body = {}; }
    if (!res.ok) throw new Error(body.error || `API error ${res.status}`);
    return body;
  }

  function emit(type, detail) {
    global.dispatchEvent(new CustomEvent('zappora-production-runtime', { detail: { type, ...detail } }));
    global.parent?.postMessage({ protocol: PROTOCOL, type, ...detail }, '*');
  }

  function inferRole(email) {
    const e = String(email || '').toLowerCase();
    if (/admin|owner|manager/.test(e)) return 'admin';
    if (/stylist|salon|beauty/.test(e)) return 'trainer';
    if (/trainer|coach|staff|employee/.test(e)) return 'trainer';
    return 'customer';
  }

  function isAdminRole(role) {
    return role === 'admin' || role === 'owner';
  }

  function isTrainerRole(role) {
    return role === 'trainer' || role === 'staff' || role === 'employee';
  }

  const ProductionRuntime = {
    version: SDK_VERSION,
    mode: 'production',
    PROTOCOL,

    getConfig() { return readConfig(); },
    getSession,
    clearSession,
    isAdminRole,
    isTrainerRole,

    async health() {
      return request(readConfig(), '/health', { method: 'GET' });
    },

    async getFeed() {
      const data = await request(readConfig(), '/feed', { method: 'GET' });
      return data.items || [];
    },

    async getServices() {
      const data = await request(readConfig(), '/services', { method: 'GET' });
      return (data.services || []).map((s) => ({
        id: s.id || s.entity_id,
        name: s.name,
        price: s.price || 0,
        durationMin: s.durationMin || 60,
        category: s.category || 'general',
        popular: Boolean(s.featured || s.popular),
        active: s.active !== false,
        imageUrl: s.imageUrl || '',
        description: s.description || '',
      }));
    },

    async getPackages() {
      const data = await request(readConfig(), '/packages', { method: 'GET' });
      return (data.packages || []).map((p) => ({
        id: p.planId || p.id,
        planId: p.planId || p.id,
        entityId: p.id || p.entity_id || p.planId,
        name: p.name,
        price: p.price || 0,
        periodLabel: p.periodLabel || '/month',
        features: p.features || [],
        popular: Boolean(p.popular),
        active: p.active !== false,
      }));
    },

    async getStylists() {
      const data = await request(readConfig(), '/stylists', { method: 'GET' });
      return (data.stylists || []).map((s) => ({
        id: s.id || s.entity_id,
        name: s.name,
        specialty: s.specialty || s.role || 'general',
        active: s.active !== false,
      }));
    },

    async getAvailableSlots(date, stylistId, serviceId) {
      const day = String(date || new Date().toISOString()).slice(0, 10);
      const params = new URLSearchParams();
      if (stylistId) params.set('stylistId', stylistId);
      if (serviceId) params.set('serviceId', serviceId);
      const qs = params.toString();
      const path = `/slots/${day}${qs ? `?${qs}` : ''}`;
      const data = await request(readConfig(), path, { method: 'GET' });
      return data.slots || [];
    },

    async getBookings() {
      const data = await request(readConfig(), '/bookings', { method: 'GET' });
      return data.bookings || [];
    },

    listBookings() {
      return this.bookingsForSession();
    },

    bookingsForSession() {
      const all = this._cache?.bookings || [];
      const session = getSession();
      if (!session.authenticated) return [];
      const role = session.user?.role || 'customer';
      if (isAdminRole(role) || isTrainerRole(role)) return all;
      const email = String(session.user?.email || '').toLowerCase();
      const name = String(session.user?.name || '').toLowerCase();
      return all.filter((b) => {
        const em = String(b.customerEmail || b.email || '').toLowerCase();
        const cust = String(b.customer || '').toLowerCase();
        if (email && em === email) return true;
        if (email && cust === email) return true;
        if (name && cust === name) return true;
        if (email && email.includes('@')) {
          const local = email.split('@')[0];
          if (local && (cust.includes(local) || em.includes(local))) return true;
        }
        return false;
      });
    },

    listServices() {
      return this._cache?.services || [];
    },

    async createBooking(booking) {
      const result = await request(readConfig(), '/bookings', {
        method: 'POST',
        body: JSON.stringify(booking),
      });
      await this.refreshCache();
      emit('booking.created', { booking: result });
      return result;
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

    getDashboard() {
      const session = getSession();
      const analytics = this._cache?.analytics || {};
      const bookings = this.bookingsForSession();
      const today = new Date().toISOString().slice(0, 10);
      const todayBookings = bookings.filter((b) => String(b.start || '').startsWith(today)).length;
      const pending = bookings.filter((b) => (b.status || 'pending') === 'pending').length;
      const isStaff = session.authenticated && (isAdminRole(session.user?.role) || isTrainerRole(session.user?.role));
      return {
        todayBookings,
        pendingBookings: pending,
        activeCustomers: isStaff ? (analytics.customers || (this._cache?.customers || []).length) : bookings.length,
        monthlyRevenue: isStaff ? (analytics.revenue || 0) : 0,
      };
    },

    async signIn(email, password, roleHint) {
      const result = await request(readConfig(), '/auth/signin', {
        method: 'POST',
        body: JSON.stringify({ email, password, role: roleHint }),
      });
      const role = result.role || roleHint || 'customer';
      const user = {
        email: result.email || email,
        name: result.name || email.split('@')[0],
        role,
        id: result.userId || result.userSub || email,
      };
      const token = result.accessToken || result.token || result.idToken;
      saveSession(user, token, result.expiresIn || 3600);
      await this.refreshCache();
      return { user, token };
    },

    async signUp(email, password, name, role) {
      const result = await request(readConfig(), '/auth/signup', {
        method: 'POST',
        body: JSON.stringify({ email, password, name, role: role || 'customer' }),
      });
      if (result.accessToken || result.token) {
        const user = {
          email: result.email || email,
          name: result.name || name,
          role: result.role || role || 'customer',
          id: result.userId || result.userSub || email,
        };
        saveSession(user, result.accessToken || result.token, result.expiresIn || 3600);
      }
      return result;
    },

    oauthRedirectUri() {
      const config = readConfig();
      if (config.oauthPlatformCallback) {
        return config.oauthPlatformCallback;
      }
      const loc = global.location;
      const url = new URL(loc.href);
      url.searchParams.delete('code');
      url.searchParams.delete('state');
      url.searchParams.delete('zappora_oauth');
      return `${url.origin}${url.pathname}`;
    },

    oauthReturnUrl() {
      const loc = global.location;
      const url = new URL(loc.href);
      url.searchParams.delete('code');
      url.searchParams.delete('state');
      url.searchParams.delete('zappora_oauth');
      return url.toString();
    },

    restoreOAuthSessionFromRelay() {
      const config = readConfig();
      const params = new URLSearchParams(global.location.search);
      const oauthReturn = params.get('zappora_oauth') === '1';
      try {
        const hash = String(global.location.hash || '').replace(/^#/, '');
        const relayMatch = hash.match(/(?:^|&)zappora_session=([^&]+)/);
        if (relayMatch && relayMatch[1]) {
          const padded = relayMatch[1] + '='.repeat((4 - (relayMatch[1].length % 4)) % 4);
          const decoded = decodeURIComponent(escape(atob(padded.replace(/-/g, '+').replace(/_/g, '/'))));
          const relay = JSON.parse(decoded);
          if (relay.token && relay.user) {
            saveSession(
              relay.user,
              relay.token,
              Math.max(60, Math.floor(((relay.expiresAt || Date.now() + 3600000) - Date.now()) / 1000)),
            );
            this._stripOAuthRelayFromUrl(params);
            return true;
          }
        }
        if (oauthReturn && config.tenantId) {
          const raw = global.localStorage.getItem(`zappora_session_${config.tenantId}`);
          if (raw) {
            const session = JSON.parse(raw);
            if (session.token && session.user) {
              saveSession(
                session.user,
                session.token,
                Math.max(60, Math.floor((session.expiresAt - Date.now()) / 1000)),
              );
              this._stripOAuthRelayFromUrl(params);
              return true;
            }
          }
        }
      } catch (err) {
        console.warn('[ZapporaProduction] OAuth session relay failed:', err);
      }
      return false;
    },

    _stripOAuthRelayFromUrl(params) {
      const searchParams = params || new URLSearchParams(global.location.search);
      searchParams.delete('zappora_oauth');
      searchParams.delete('code');
      searchParams.delete('state');
      const clean = searchParams.toString();
      const path = global.location.pathname || '/';
      global.history.replaceState({}, '', path + (clean ? `?${clean}` : ''));
    },

    supportsOAuth() {
      const config = readConfig();
      const providers = config.oauthProviders || [];
      return providers.length > 0 && Boolean(config.cognitoDomain && config.cognitoClientId);
    },

    async getOAuthConfig() {
      const redirectUri = this.oauthRedirectUri();
      return request(readConfig(), `/auth/oauth/config?redirectUri=${encodeURIComponent(redirectUri)}`, { method: 'GET' });
    },

    async signInWithProvider(provider) {
      const config = readConfig();
      const redirectUri = this.oauthRedirectUri();
      const data = await request(config, '/auth/oauth/authorize', {
        method: 'POST',
        body: JSON.stringify({
          provider,
          redirectUri,
          returnUrl: this.oauthReturnUrl(),
          apiUrl: config.apiUrl,
        }),
      });
      if (data.authorizeUrl) {
        global.location.href = data.authorizeUrl;
        return data;
      }
      throw new Error('OAuth is not available.');
    },

    async handleOAuthCallback() {
      const params = new URLSearchParams(global.location.search);
      const code = params.get('code');
      if (!code) return false;
      const redirectUri = this.oauthRedirectUri();
      const result = await request(readConfig(), '/auth/oauth/callback', {
        method: 'POST',
        body: JSON.stringify({ code, redirectUri }),
      });
      const user = {
        email: result.email,
        name: result.name || (result.email || '').split('@')[0],
        role: result.role || inferRole(result.email) || 'customer',
        id: result.userSub || result.email,
      };
      const sessionToken = result.accessToken || result.idToken;
      saveSession(user, sessionToken, result.expiresIn || 3600);
      params.delete('code');
      params.delete('state');
      const clean = params.toString();
      global.history.replaceState({}, '', redirectUri + (clean ? `?${clean}` : ''));
      await this.refreshCache();
      return true;
    },

    logout() {
      clearSession();
      this._cache = null;
    },

    async refreshCache() {
      const config = readConfig();
      const session = getSession();
      const isAdmin = isAdminRole(session.user?.role);
      const isStaff = isAdmin || isTrainerRole(session.user?.role);
      const [services, packages, bookings, customers, analytics, branding] = await Promise.all([
        this.getServices().catch(() => []),
        this.getPackages().catch(() => []),
        session.authenticated ? this.getBookings().catch(() => []) : Promise.resolve([]),
        isStaff ? this.getCustomers().catch(() => []) : Promise.resolve([]),
        isAdmin ? this.getAnalytics().catch(() => ({})) : Promise.resolve({}),
        isAdmin ? this.getBranding().catch(() => ({})) : Promise.resolve({}),
      ]);
      this._cache = { services, packages, bookings, customers, analytics, branding };
      this.bindLiveData();
      emit('data.refresh', { services, packages, bookings, analytics });
      return this._cache;
    },

    loadState() {
      const config = readConfig();
      const cache = this._cache || { services: [], bookings: [], customers: [], analytics: {}, branding: {} };
      return {
        business: {
          name: config.appName || 'Business',
          category: config.businessCategory || config.businessConfiguration?.businessCategory || config.vertical || 'Fitness',
          currency: 'INR',
          color: config.brandColor || '#7c3aed',
        },
        services: cache.services,
        bookings: cache.bookings,
        customers: cache.customers,
        analytics: cache.analytics,
        branding: cache.branding,
        subscription: { status: 'active', planId: config.planId || 'launch' },
      };
    },

    async loadSession() {
      const session = getSession();
      if (session.authenticated) await this.refreshCache();
      const state = this.loadState();
      return { ...session, ...state };
    },

    listPlans() {
      const fromApi = (this._cache?.packages || []).filter((p) => p.active !== false);
      if (fromApi.length) {
        return fromApi.map((p) => ({
          id: p.planId || p.id,
          name: p.name,
          price: p.price,
          popular: Boolean(p.popular),
          features: p.features || [],
          periodLabel: p.periodLabel || '/month',
          entityId: p.entityId,
        }));
      }
      return this._fallbackPlans();
    },

    _fallbackPlans() {
      const config = readConfig();
      const vertical = (config.vertical || 'fitness').toLowerCase();
      if (vertical.includes('beaut') || vertical.includes('salon') || vertical.includes('spa')) {
        return [
          { id: 'starter', name: 'Glow Starter', price: 999, popular: false, features: ['Haircut & blow dry', 'Basic facial', 'Online booking'], periodLabel: ' Per visit' },
          { id: 'pro', name: 'Radiance Pro', price: 2499, popular: true, features: ['2 premium services', 'Priority slots', '10% retail off'], periodLabel: '/month' },
          { id: 'enterprise', name: 'Bridal Elite', price: 24999, popular: false, features: ['Pre-wedding trials', 'Bridal hair & makeup', 'Dedicated stylist'], periodLabel: '/package' },
        ];
      }
      if (vertical.includes('fit') || vertical.includes('gym')) {
        return [
          { id: 'starter', name: 'Starter', price: 999, popular: false, features: ['Gym access', 'Group classes', 'UPI payments'] },
          { id: 'pro', name: 'Pro', price: 2499, popular: true, features: ['PT sessions', 'Nutrition plan', 'Priority booking'] },
          { id: 'enterprise', name: 'Enterprise', price: 5999, popular: false, features: ['Unlimited classes', 'Multi-branch', 'API access'] },
        ];
      }
      if (vertical.includes('food') || vertical.includes('restaurant') || vertical.includes('cafe')) {
        return [
          { id: 'starter', name: 'Dine-in', price: 499, popular: false, features: ['Table booking', 'Chef specials'] },
          { id: 'pro', name: "Chef's Table", price: 1499, popular: true, features: ['Tasting menu', 'Priority seating'] },
          { id: 'enterprise', name: 'Private dining', price: 9999, popular: false, features: ['Custom menu', 'Dedicated host'] },
        ];
      }
      return [
        { id: 'starter', name: 'Starter', price: 999, popular: false, features: ['Core features', 'Email support'] },
        { id: 'pro', name: 'Pro', price: 2499, popular: true, features: ['All Starter', 'Payments', 'Analytics'] },
        { id: 'enterprise', name: 'Enterprise', price: 5999, popular: false, features: ['Unlimited', 'API', 'White-label'] },
      ];
    },

    async createPaymentOrder(amountPaise, meta) {
      const config = readConfig();
      const session = getSession();
      return request(config, '/payments', {
        method: 'POST',
        body: JSON.stringify({
          amount: amountPaise,
          currency: 'INR',
          customerEmail: session.user?.email || meta?.email || '',
          notes: meta || {},
        }),
      });
    },

    async verifyPayment(payload) {
      return request(readConfig(), '/payments/verify', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    },

    isTestCheckout(config, order) {
      const mode = (config.razorpayMode || order?.mode || 'test').toLowerCase();
      const keyId = order?.keyId || config.razorpayKeyId || '';
      return mode === 'test' || order?.mock === true || !keyId || String(keyId).includes('devmode') || String(keyId).includes('placeholder');
    },

    async completeTestPayment(order, amountPaise, meta) {
      const paymentId = `pay_test_${Date.now()}`;
      const signature = `test_sig_${order.orderId}_${paymentId}`;
      return this.verifyPayment({
        orderId: order.orderId,
        paymentId,
        signature,
        amount: amountPaise,
        notes: meta || {},
        mode: 'test',
      });
    },

    openRazorpayCheckout(order, amountPaise, meta, config) {
      const keyId = order.keyId || config.razorpayKeyId;
      return new Promise((resolve, reject) => {
        const session = getSession();
        const options = {
          key: keyId,
          amount: order.amount || amountPaise,
          currency: order.currency || 'INR',
          name: config.appName || 'Zappora',
          description: meta?.description || meta?.planName || 'Payment',
          order_id: order.orderId,
          handler: async (response) => {
            try {
              const verified = await this.verifyPayment({
                orderId: response.razorpay_order_id,
                paymentId: response.razorpay_payment_id,
                signature: response.razorpay_signature,
                amount: amountPaise,
              });
              resolve(verified);
            } catch (err) {
              reject(err);
            }
          },
          prefill: {
            email: session.user?.email || meta?.email || '',
            name: session.user?.name || meta?.name || '',
            contact: meta?.phone || meta?.contact || '',
          },
          theme: { color: config.brandColor || '#7c3aed' },
        };
        const open = () => new global.Razorpay(options).open();
        if (!global.Razorpay) {
          const script = document.createElement('script');
          script.src = 'https://checkout.razorpay.com/v1/checkout.js';
          script.onload = open;
          script.onerror = () => reject(new Error('Could not load Razorpay checkout.'));
          document.head.appendChild(script);
        } else {
          open();
        }
      });
    },

    async checkoutAmount(amountPaise, meta) {
      const config = readConfig();
      const order = await this.createPaymentOrder(amountPaise, meta || {});
      if (this.isTestCheckout(config, order)) {
        const verified = await this.completeTestPayment(order, amountPaise, meta);
        emit('payment.success', { ...(meta || {}), mode: 'test', verified });
        return { status: 'confirmed', mode: 'test', verified };
      }
      const verified = await this.openRazorpayCheckout(order, amountPaise, meta, config);
      emit('payment.success', { ...(meta || {}), verified });
      return verified;
    },

    async checkoutPlan(planId, plan) {
      const amountPaise = (plan?.price || 999) * 100;
      return this.checkoutAmount(amountPaise, {
        planId,
        planName: plan?.name,
        description: `${plan?.name || planId} plan`,
      });
    },

    async getProfile() {
      const data = await request(readConfig(), '/profile', { method: 'GET' });
      return data.profile || data;
    },

    syncSessionProfile(profile) {
      const session = getSession();
      if (!session.authenticated || !profile) return;
      saveSession(
        {
          ...session.user,
          name: profile.name || session.user.name,
          email: profile.email || session.user.email,
          phone: profile.phone || session.user.phone,
          avatarUrl: profile.avatarUrl || session.user.avatarUrl,
        },
        session.token,
        Math.max(60, Math.floor(((session.expiresAt || Date.now() + 3600000) - Date.now()) / 1000)),
      );
    },

    async updateProfile(payload) {
      const data = await request(readConfig(), '/profile', {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
      const profile = data.profile || data;
      const session = getSession();
      if (session.authenticated && profile) {
        saveSession(
          {
            ...session.user,
            name: profile.name || session.user.name,
            email: profile.email || session.user.email,
            phone: profile.phone || session.user.phone,
            avatarUrl: profile.avatarUrl || session.user.avatarUrl,
          },
          session.token,
          28800,
        );
      }
      return profile;
    },

    async getBranding() {
      return request(readConfig(), '/branding', { method: 'GET' });
    },

    async updateBranding(payload) {
      return request(readConfig(), '/branding', {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
    },

    async getProvisionedAccess() {
      const data = await request(readConfig(), '/admin/provisioned-access', { method: 'GET' });
      return data.provisionedAccess || data;
    },

    async createMediaUploadUrl({ purpose, filename, contentType }) {
      return request(readConfig(), '/media/upload-url', {
        method: 'POST',
        body: JSON.stringify({ purpose, filename, contentType }),
      });
    },

    async uploadMediaFile(file, purpose = 'business') {
      if (!file) throw new Error('No file selected');
      const presign = await this.createMediaUploadUrl({
        purpose,
        filename: file.name || 'upload.jpg',
        contentType: file.type || 'image/jpeg',
      });
      const putRes = await fetch(presign.uploadUrl, {
        method: 'PUT',
        body: file,
        headers: { 'Content-Type': presign.contentType || file.type || 'image/jpeg' },
      });
      if (!putRes.ok) throw new Error('Image upload failed');
      return presign.publicUrl;
    },

    async updateService(serviceId, payload) {
      const data = await request(readConfig(), `/services/${encodeURIComponent(serviceId)}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
      await this.refreshCache();
      return data;
    },

    async createService(payload) {
      const data = await request(readConfig(), '/services', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      await this.refreshCache();
      return data;
    },

    async updatePackage(packageId, payload) {
      const data = await request(readConfig(), `/packages/${encodeURIComponent(packageId)}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
      await this.refreshCache();
      return data.package || data;
    },

    getAdminOnboarding() {
      return readConfig().adminOnboarding || null;
    },

    getTheme() {
      return localStorage.getItem(THEME_KEY) || 'dark';
    },

    setTheme(theme) {
      const next = theme === 'light' ? 'light' : 'dark';
      localStorage.setItem(THEME_KEY, next);
      document.documentElement.setAttribute('data-zp-theme', next);
      document.body.classList.toggle('zp-theme-light', next === 'light');
      document.body.classList.toggle('zp-theme-dark', next === 'dark');
      emit('theme.change', { theme: next });
      return next;
    },

    toggleTheme() {
      return this.setTheme(this.getTheme() === 'dark' ? 'light' : 'dark');
    },

    initTheme() {
      this.setTheme(this.getTheme());
    },

    bindLiveData() {
      const dash = this.getDashboard();
      const bookings = this.listBookings();
      const map = {
        'bookings.today': String(dash.todayBookings),
        'revenue.monthly': `₹${(dash.monthlyRevenue || 0).toLocaleString('en-IN')}`,
        'customers.count': String(dash.activeCustomers),
        'bookings.pending': String(dash.pendingBookings),
      };
      document.querySelectorAll('[data-zp-bind]').forEach((el) => {
        const key = el.getAttribute('data-zp-bind');
        if (map[key] !== undefined) el.textContent = map[key];
      });
      document.querySelectorAll('[data-zp-bind-list="bookings"]').forEach((el) => {
        if (!bookings.length) {
          el.innerHTML = '<p class="zp-muted">No bookings yet.</p>';
          return;
        }
        el.innerHTML = bookings.slice(0, 5).map((b) =>
          `<div class="zp-booking-row">${b.customer || 'Guest'} — ${b.serviceName || 'Service'} — <span>${b.status || 'pending'}</span></div>`
        ).join('');
      });
      document.querySelectorAll('*').forEach((el) => {
        if (el.childNodes.length === 1 && el.textContent && /\{\{[^}]+\}\}/.test(el.textContent)) {
          el.textContent = el.textContent.replace(/\{\{customer\}\}/gi, '—')
            .replace(/\{\{serviceName\}\}/gi, '—')
            .replace(/\{\{status\}\}/gi, '—')
            .replace(/\{\{[^}]+\}\}/g, '—');
        }
      });
    },

    async submitContactInquiry(payload) {
      return request(readConfig(), '/email', {
        method: 'POST',
        body: JSON.stringify({
          to: payload.email,
          subject: `Contact from ${payload.name}`,
          body: payload.message,
        }),
      });
    },

    async getOrders() {
      const data = await request(readConfig(), '/orders', { method: 'GET' });
      return data.orders || [];
    },
    async createOrder(payload) {
      return request(readConfig(), '/orders', { method: 'POST', body: JSON.stringify(payload) });
    },
    async updateKitchen(orderId, status) {
      return request(readConfig(), `/kitchen/${orderId}`, { method: 'POST', body: JSON.stringify({ kitchenStatus: status }) });
    },
    async getCart() {
      const session = getSession();
      const customerId = session.user?.email || session.user?.id || 'guest';
      const data = await request(readConfig(), `/cart?customerId=${encodeURIComponent(customerId)}`, { method: 'GET' });
      return data;
    },
    async addToCart(item) {
      const session = getSession();
      const customerId = session.user?.email || session.user?.id || 'guest';
      return request(readConfig(), '/cart', {
        method: 'POST',
        body: JSON.stringify({ ...item, customerId }),
      });
    },
    async checkoutCart(customerId) {
      const session = getSession();
      const id = customerId || session.user?.email || session.user?.id || 'guest';
      return request(readConfig(), '/cart/checkout', {
        method: 'POST',
        body: JSON.stringify({ customerId: id, customerEmail: session.user?.email || id }),
      });
    },
    async getInventory() {
      const data = await request(readConfig(), '/inventory', { method: 'GET' });
      return data.inventory || [];
    },
    async upsertInventory(item) {
      return request(readConfig(), '/inventory', { method: 'POST', body: JSON.stringify(item) });
    },
    async getEnrollments() {
      const data = await request(readConfig(), '/enrollments', { method: 'GET' });
      return data.enrollments || [];
    },
    async createEnrollment(payload) {
      return request(readConfig(), '/enrollments', { method: 'POST', body: JSON.stringify(payload) });
    },
    async getJobs() {
      const data = await request(readConfig(), '/jobs', { method: 'GET' });
      return data.jobs || [];
    },
    async createJob(payload) {
      return request(readConfig(), '/jobs', { method: 'POST', body: JSON.stringify(payload) });
    },
    async dispatchJob(jobId, payload) {
      return request(readConfig(), `/jobs/dispatch/${jobId}`, { method: 'POST', body: JSON.stringify(payload || {}) });
    },
    async getConsents() {
      const data = await request(readConfig(), '/consent', { method: 'GET' });
      return data.consents || [];
    },
    async recordConsent(payload) {
      return request(readConfig(), '/consent', { method: 'POST', body: JSON.stringify(payload) });
    },
    async getCrmLeads() {
      const data = await request(readConfig(), '/crm/leads', { method: 'GET' });
      return data.leads || [];
    },
    async createCrmLead(payload) {
      return request(readConfig(), '/crm/leads', { method: 'POST', body: JSON.stringify(payload) });
    },
    async deleteAccount() {
      return request(readConfig(), '/account/delete', { method: 'POST', body: JSON.stringify({ confirm: true }) });
    },
  };

  ProductionRuntime._cache = null;
  global.ZapporaProductionRuntime = ProductionRuntime;
  ProductionRuntime.initTheme();
})(typeof window !== 'undefined' ? window : globalThis);
