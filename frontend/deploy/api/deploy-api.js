/**
 * Zappora Deploy API — production-minded onboarding data layer with
 * graceful local simulation when backend routes are unavailable.
 */
(function (global) {
  'use strict';

  const API_BASE = '/api/v1';
  const AUTH_STORAGE_KEY = 'zappora_deploy_auth';
  const SESSION_STORAGE_KEY = 'zappora_deploy_session';
  const ONBOARDING_STORAGE_KEY = 'zappora_onboarding_state';
  const DEPLOYMENTS_STORAGE_KEY = 'zappora_deployments';
  const CONTACT_STORAGE_KEY = 'zappora_contact_sales';
  const COUNTRIES = [
    'Australia',
    'Canada',
    'Germany',
    'India',
    'Singapore',
    'United Arab Emirates',
    'United Kingdom',
    'United States',
  ];
  const TIMEZONES = [
    'Asia/Kolkata',
    'Asia/Dubai',
    'Asia/Singapore',
    'Australia/Sydney',
    'Europe/Berlin',
    'Europe/London',
    'America/New_York',
    'America/Los_Angeles',
  ];
  const CURRENCIES = ['INR', 'USD', 'AED', 'EUR', 'GBP', 'SGD'];
  const LANGUAGES = ['English', 'Hindi', 'Arabic', 'German', 'French'];

  function safeRead(storage, key, fallback) {
    try {
      const raw = storage.getItem(key);
      return raw ? JSON.parse(raw) : fallback;
    } catch {
      return fallback;
    }
  }

  function safeWrite(storage, key, value) {
    try {
      storage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignore quota/permission issues */
    }
  }

  function safeRemove(storage, key) {
    try {
      storage.removeItem(key);
    } catch {
      /* ignore */
    }
  }

  function nowIso() {
    return new Date().toISOString();
  }

  function randomId(prefix) {
    const seed = Math.random().toString(36).slice(2, 8);
    return `${prefix}_${Date.now().toString(36)}_${seed}`;
  }

  function slugify(value) {
    return String(value || '')
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 50);
  }

  function buildToken(payload) {
    const header = btoa(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
    const body = btoa(JSON.stringify(payload));
    return `${header}.${body}.zappora`;
  }

  function parseBody(options) {
    try {
      return options?.body ? JSON.parse(options.body) : {};
    } catch {
      return {};
    }
  }

  function normalizeProviderLabel(provider) {
    const map = {
      google: 'Google',
      microsoft: 'Microsoft',
      github: 'GitHub',
      email: 'Email',
    };
    return map[provider] || 'Account';
  }

  function getSession() {
    const sessionScoped = safeRead(sessionStorage, SESSION_STORAGE_KEY, null);
    return sessionScoped || safeRead(localStorage, AUTH_STORAGE_KEY, null);
  }

  function persistSession(session, remember) {
    safeWrite(sessionStorage, SESSION_STORAGE_KEY, session);
    if (remember) {
      safeWrite(localStorage, AUTH_STORAGE_KEY, session);
    } else {
      safeRemove(localStorage, AUTH_STORAGE_KEY);
    }
  }

  function clearSession() {
    safeRemove(sessionStorage, SESSION_STORAGE_KEY);
    safeRemove(localStorage, AUTH_STORAGE_KEY);
  }

  function getOnboardingState() {
    return safeRead(sessionStorage, ONBOARDING_STORAGE_KEY, null);
  }

  function saveOnboardingState(partialState) {
    const current = getOnboardingState() || {};
    const nextState = deepMerge(current, partialState);
    safeWrite(sessionStorage, ONBOARDING_STORAGE_KEY, nextState);
    return nextState;
  }

  function clearOnboardingState() {
    safeRemove(sessionStorage, ONBOARDING_STORAGE_KEY);
  }

  function getDeployments() {
    return safeRead(localStorage, DEPLOYMENTS_STORAGE_KEY, []);
  }

  function saveDeployments(deployments) {
    safeWrite(localStorage, DEPLOYMENTS_STORAGE_KEY, deployments);
  }

  function deepMerge(target, source) {
    if (!source || typeof source !== 'object') return target;
    const output = Array.isArray(target) ? target.slice() : { ...(target || {}) };
    Object.keys(source).forEach((key) => {
      const value = source[key];
      if (Array.isArray(value)) {
        output[key] = value.slice();
      } else if (value && typeof value === 'object') {
        output[key] = deepMerge(output[key], value);
      } else if (value !== undefined) {
        output[key] = value;
      }
    });
    return output;
  }

  async function request(path, options) {
    const url = `${API_BASE}${path}`;
    const session = getSession();
    const headers = {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      ...(options?.headers || {}),
    };

    if (session?.accessToken) {
      headers.Authorization = `Bearer ${session.accessToken}`;
    }

    try {
      const res = await fetch(url, {
        ...options,
        headers,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.message || `Request failed (${res.status})`);
      }

      return res.json();
    } catch (err) {
      if (String(err.message || '').includes('Failed to fetch') || String(err.message || '').includes('NetworkError')) {
        return simulateResponse(path, parseBody(options));
      }
      throw err;
    }
  }

  function authenticate(payload) {
    return request('/auth/session', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function verifyEmail(payload) {
    return request('/auth/verify-email', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function refreshSession(payload) {
    return request('/auth/refresh', {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    });
  }

  function validateDomain(payload) {
    return request('/domains/validate', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function saveOnboarding(payload) {
    return request('/onboarding', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function startTrial(payload) {
    return request('/billing/trial', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function contactSales(payload) {
    return request('/billing/contact-sales', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function createDeployment(payload) {
    return request('/deploy', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function getDeploymentStatus(deploymentId) {
    return request(`/deploy/${deploymentId}`, { method: 'GET' });
  }

  function buildDeploymentStages(payload) {
    const platforms = payload.platforms || [];
    const stages = [
      { id: 'workspace', label: 'Workspace Created', durationMs: 8000, status: 'pending' },
      { id: 'subscription', label: 'Subscription Verified', durationMs: 7000, status: 'pending' },
      { id: 'tenant', label: 'Tenant Created', durationMs: 8000, status: 'pending' },
      { id: 'aws', label: 'AWS Resources Prepared', durationMs: 12000, status: 'pending' },
      { id: 'amplify', label: 'Amplify Provisioned', durationMs: 12000, status: 'pending' },
      { id: 'lambda', label: 'Lambda Functions Ready', durationMs: 10000, status: 'pending' },
      { id: 'dynamo', label: 'DynamoDB Tables Ready', durationMs: 7000, status: 'pending' },
      { id: 'cloudfront', label: 'CloudFront Configured', durationMs: 9000, status: 'pending' },
    ];

    if (platforms.includes('android')) {
      stages.push({ id: 'android', label: 'Building Android', durationMs: 16000, status: 'pending' });
    }
    if (platforms.includes('ios')) {
      stages.push({ id: 'ios', label: 'Building iOS', durationMs: 18000, status: 'pending' });
    }
    if (platforms.includes('pwa')) {
      stages.push({ id: 'pwa', label: 'Packaging PWA', durationMs: 7000, status: 'pending' });
    }

    stages.push({ id: 'finalize', label: 'Running Final Validation', durationMs: 6000, status: 'pending' });
    return stages;
  }

  function summarizeDeployment(deployment) {
    const totalMs = deployment.stages.reduce((sum, stage) => sum + stage.durationMs, 0);
    const elapsedMs = Math.max(Date.now() - deployment.startedAtMs, 0);
    const progress = Math.min(100, Math.round((elapsedMs / totalMs) * 100));
    let remainingMs = Math.max(totalMs - elapsedMs, 0);
    let cursor = 0;
    let activeStage = deployment.stages[0] || null;

    const stages = deployment.stages.map((stage) => {
      const stageStart = cursor;
      const stageEnd = cursor + stage.durationMs;
      cursor = stageEnd;

      if (elapsedMs >= stageEnd) {
        return { ...stage, status: 'completed', percent: 100 };
      }

      if (elapsedMs >= stageStart && elapsedMs < stageEnd) {
        activeStage = stage;
        const stageElapsed = elapsedMs - stageStart;
        return {
          ...stage,
          status: 'in_progress',
          percent: Math.max(6, Math.min(98, Math.round((stageElapsed / stage.durationMs) * 100))),
        };
      }

      return { ...stage, status: 'pending', percent: 0 };
    });

    if (progress === 100) {
      activeStage = stages[stages.length - 1] || null;
      remainingMs = 0;
    }

    return {
      ...deployment,
      status: progress >= 100 ? 'ready' : 'deploying',
      percent: progress,
      estimatedSecondsRemaining: Math.ceil(remainingMs / 1000),
      activeStage,
      stages,
    };
  }

  function deriveLiveDomain(payload) {
    if (payload.domain?.mode === 'custom') {
      return payload.domain.customDomain;
    }
    if (payload.domain?.mode === 'buy') {
      return payload.domain.purchasedDomain || `${payload.workspace.slug}.com`;
    }
    return `${payload.workspace.slug}.zappora.app`;
  }

  function simulateResponse(path, body) {
    return new Promise((resolve, reject) => {
      setTimeout(() => {
        try {
          if (path === '/auth/session') {
            const email = String(body.email || `${body.provider || 'user'}@zappora.app`).toLowerCase();
            const remember = body.rememberSession !== false;
            const emailVerified = body.provider !== 'email';
            const user = {
              id: randomId('user'),
              name: body.name || email.split('@')[0].replace(/[._-]/g, ' '),
              email,
              provider: body.provider || 'email',
              emailVerified,
              avatarUrl: '',
            };
            const session = {
              accessToken: buildToken({ sub: user.id, email, provider: user.provider, type: 'access' }),
              refreshToken: buildToken({ sub: user.id, email, provider: user.provider, type: 'refresh' }),
              expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
              refreshedAt: nowIso(),
              rememberSession: remember,
              user,
            };
            persistSession(session, remember);
            return resolve({
              success: true,
              simulated: true,
              user,
              session,
              requiresEmailVerification: !emailVerified,
              verification: emailVerified
                ? null
                : {
                    method: body.verificationMethod || 'code',
                    destination: email,
                    codeHint: '482731',
                    expiresInSeconds: 600,
                  },
            });
          }

          if (path === '/auth/verify-email') {
            const session = getSession();
            if (!session) {
              throw new Error('No active session to verify.');
            }
            if (body.code && String(body.code) !== '482731') {
              throw new Error('Invalid verification code.');
            }
            const nextSession = deepMerge(session, {
              user: { emailVerified: true },
              verifiedAt: nowIso(),
            });
            persistSession(nextSession, nextSession.rememberSession);
            return resolve({ success: true, simulated: true, session: nextSession, verified: true });
          }

          if (path === '/auth/refresh') {
            const session = getSession();
            if (!session?.refreshToken) {
              throw new Error('Refresh token missing.');
            }
            const refreshed = {
              ...session,
              accessToken: buildToken({
                sub: session.user?.id,
                email: session.user?.email,
                provider: session.user?.provider,
                type: 'access',
              }),
              refreshedAt: nowIso(),
              expiresAt: new Date(Date.now() + 60 * 60 * 1000).toISOString(),
            };
            persistSession(refreshed, refreshed.rememberSession);
            return resolve({ success: true, simulated: true, session: refreshed });
          }

          if (path === '/domains/validate') {
            const domain = String(body.domain || '').trim().toLowerCase();
            const validFormat = /^[a-z0-9.-]+\.[a-z]{2,}$/i.test(domain);
            const unavailable = ['example.com', 'test.com', 'taken.zappora.app'];
            return resolve({
              success: validFormat,
              simulated: true,
              domain,
              available: validFormat && !unavailable.includes(domain),
              sslReady: validFormat,
              dnsReady: validFormat && body.mode !== 'buy',
              message: validFormat ? 'Domain validation completed.' : 'Enter a valid domain.',
            });
          }

          if (path === '/onboarding') {
            const state = saveOnboardingState(body);
            return resolve({ success: true, simulated: true, state });
          }

          if (path === '/billing/trial') {
            const billing = {
              status: 'trialing',
              trialDays: body.trialDays || 14,
              activatedAt: nowIso(),
              nextBillingDate: new Date(Date.now() + (body.trialDays || 14) * 24 * 60 * 60 * 1000).toISOString(),
              chargeToday: 0,
              invoicePreference: body.invoicePreference || 'gst-ready',
              paymentMethod: body.paymentMethod || 'Card',
              coupon: body.coupon || '',
              promoCode: body.promoCode || '',
              gstNumber: body.gstNumber || '',
              planId: body.planId,
              planName: body.planName,
              price: body.price,
              currency: body.currency || 'INR',
            };
            const state = saveOnboardingState({ billing });
            return resolve({ success: true, simulated: true, billing, state });
          }

          if (path === '/billing/contact-sales') {
            const requests = safeRead(localStorage, CONTACT_STORAGE_KEY, []);
            const requestRecord = { ...body, id: randomId('sales'), createdAt: nowIso() };
            requests.push(requestRecord);
            safeWrite(localStorage, CONTACT_STORAGE_KEY, requests);
            return resolve({ success: true, simulated: true, request: requestRecord });
          }

          if (path === '/deploy') {
            const deploymentId = randomId('deploy');
            const liveDomain = deriveLiveDomain(body);
            const deployment = {
              id: deploymentId,
              status: 'deploying',
              startedAt: nowIso(),
              startedAtMs: Date.now(),
              workspaceId: body.workspace?.workspaceId || randomId('ws'),
              tenantId: body.workspace?.tenantId || randomId('tenant'),
              organizationId: body.workspace?.organizationId || randomId('org'),
              stages: buildDeploymentStages(body),
              plan: body.plan,
              workspace: body.workspace,
              organization: body.organization,
              platforms: body.platforms || [],
              features: body.features || [],
              preview: body.preview || {},
              billing: body.billing || {},
              domain: {
                ...body.domain,
                liveDomain,
                apiUrl: `https://api.${liveDomain.replace(/^https?:\/\//, '')}/v1`,
              },
              artifacts: {
                websiteUrl: `https://${liveDomain}`,
                dashboardUrl: '../dashboard/dashboard.html',
                androidApkUrl: `https://downloads.zappora.app/${deploymentId}/android.apk`,
                androidAabUrl: `https://downloads.zappora.app/${deploymentId}/android.aab`,
                iosBuildUrl: `https://downloads.zappora.app/${deploymentId}/ios.ipa`,
              },
            };
            const deployments = getDeployments();
            deployments.push(deployment);
            saveDeployments(deployments);
            saveOnboardingState({ lastDeploymentId: deploymentId, finalDeployment: deployment });
            return resolve({
              success: true,
              simulated: true,
              deployment: summarizeDeployment(deployment),
            });
          }

          if (path.startsWith('/deploy/')) {
            const deploymentId = path.split('/').pop();
            const deployment = getDeployments().find((item) => item.id === deploymentId);
            if (!deployment) {
              throw new Error('Deployment not found.');
            }
            const summary = summarizeDeployment(deployment);
            return resolve({ success: true, simulated: true, deployment: summary });
          }

          resolve({
            success: true,
            simulated: true,
            path,
            data: body,
            message: `Request queued — connect production API at ${API_BASE}`,
          });
        } catch (error) {
          reject(error);
        }
      }, 320);
    });
  }

  global.ZapporaDeployAPI = {
    API_BASE,
    COUNTRIES,
    TIMEZONES,
    CURRENCIES,
    LANGUAGES,
    authenticate,
    verifyEmail,
    refreshSession,
    validateDomain,
    saveOnboarding,
    startTrial,
    contactSales,
    createDeployment,
    getDeploymentStatus,
    getSession,
    clearSession,
    getOnboardingState,
    saveOnboardingState,
    clearOnboardingState,
    getDeployments,
  };
})(typeof window !== 'undefined' ? window : globalThis);
