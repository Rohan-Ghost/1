import { AuthService } from '../../components/auth/auth-service.js';
import { blockedVerticalMessage, isVerticalBlocked } from '../../config/vertical-policy.js';

if (typeof window !== 'undefined' && window.ZapporaDeployAPI?.setAuthTokenProvider) {
  window.ZapporaDeployAPI.setAuthTokenProvider(() => AuthService.getApiToken());
}

/**
 * Zappora Onboarding — premium multi-step deployment onboarding flow.
 */
(function (global) {
  'use strict';

  const ONBOARDING_KEY = 'zappora_onboarding_runtime';
  const FEATURES = [
    'AI Assistant',
    'CRM',
    'Analytics',
    'Inventory',
    'Booking',
    'Payments',
    'WhatsApp',
    'Email',
    'Marketing',
    'Maps',
    'Push Notifications',
    'Role Management',
  ];
  const BUSINESS_CATEGORIES = [
    'Beauty & Wellness',
    'Food & Beverage',
    'Fitness',
    'Professional Services',
    'Retail',
    'Education',
    'Field Services',
    'Real Estate',
  ];
  const DOMAIN_SELLERS = [
    {
      name: 'GoDaddy',
      url: 'https://www.godaddy.com/domains',
      copy: 'Search and register domains with GoDaddy.',
    },
    {
      name: 'Namecheap',
      url: 'https://www.namecheap.com/domains/domain-name-search/',
      copy: 'Find available domains through Namecheap.',
    },
    {
      name: 'Squarespace Domains',
      url: 'https://domains.squarespace.com/',
      copy: 'Search and buy domains with Squarespace.',
    },
    {
      name: 'Cloudflare Registrar',
      url: 'https://dash.cloudflare.com/?to=/:account/domains/register',
      copy: 'Register domains from your Cloudflare account.',
    },
    {
      name: 'Dynadot',
      url: 'https://www.dynadot.com/domain/search',
      copy: 'Search and register domains with Dynadot.',
    },
  ];
  const STEP_ORDER = [
    { id: 'auth', label: 'Authentication' },
    { id: 'verify', label: 'Email Verification' },
    { id: 'plan', label: 'Choose Plan' },
    { id: 'workspace', label: 'Workspace' },
    { id: 'organization', label: 'Organization' },
    { id: 'platforms', label: 'Platforms' },
    { id: 'accounts', label: 'Developer Accounts' },
    { id: 'domain', label: 'Domain' },
    { id: 'features', label: 'Features' },
    { id: 'review', label: 'Review' },
    { id: 'deployment', label: 'Deployment' },
    { id: 'success', label: 'Success' },
  ];

  let overlay = null;
  let state = null;
  let currentStepIndex = 0;
  let deploymentPoll = null;

  function safeWrite(value) {
    try {
      const payload = {
        ...value,
        auth: value?.auth ? { ...value.auth, pendingPassword: undefined } : value?.auth,
      };
      sessionStorage.setItem(ONBOARDING_KEY, JSON.stringify(payload));
    } catch {
      /* ignore */
    }
  }

  function readRuntimeState() {
    try {
      const raw = sessionStorage.getItem(ONBOARDING_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function buildPreviewFingerprint(preview) {
    if (!preview) return '';
    return [
      preview.previewUrl || '',
      preview.appName || '',
      preview.prompt || '',
      preview.jobId || '',
      preview.selectedTemplate || '',
    ].join('|');
  }

  function readFreshPreviewContext() {
    const deployment = global.ZapporaDeployment;
    if (!deployment) return {};
    const fresh = deployment.getFreshPreviewContext?.() || deployment.getPreviewContext?.() || {};
    return deployment.persistPreviewContext?.(fresh) || fresh;
  }

  function stripPlanFromPersisted(persistedState) {
    if (!persistedState) return null;
    const next = { ...persistedState };
    delete next.selectedPlan;
    delete next.planConfirmed;
    delete next.suggestedPlanId;
    if (Array.isArray(next.features) && !next.planConfirmed) {
      next.features = [];
    }
    return next;
  }

  function sanitizePersistedState(persisted, freshPreview) {
    if (!persisted) return null;
    const freshFingerprint = buildPreviewFingerprint(freshPreview);
    const persistedFingerprint = buildPreviewFingerprint(persisted.preview);
    if (freshFingerprint === persistedFingerprint) {
      return stripPlanFromPersisted(persisted);
    }

    return {
      auth: {
        mode: 'signup',
        provider: '',
        verified: false,
        sessionAcknowledged: false,
        pendingPassword: '',
        rememberSession: persisted.auth?.rememberSession ?? true,
      },
      platforms: persisted.platforms,
      developerAccounts: persisted.developerAccounts,
    };
  }

  function ensureLatestPreviewInState() {
    if (!state) return;

    const fresh = readFreshPreviewContext();
    const previousFingerprint = buildPreviewFingerprint(state.preview);
    const freshFingerprint = buildPreviewFingerprint(fresh);
    if (!freshFingerprint || previousFingerprint === freshFingerprint) return;

    const previousAppName = state.preview?.appName || '';
    state.preview = fresh;

    if (!state.workspace.workspaceName || state.workspace.workspaceName === previousAppName) {
      state.workspace.workspaceName = fresh.appName || state.workspace.workspaceName;
    }
    if (!state.workspace.businessName || state.workspace.businessName === previousAppName) {
      state.workspace.businessName = fresh.businessConfiguration?.businessName || fresh.appName || state.workspace.businessName;
    }
    if (fresh.businessConfiguration?.businessCategory) {
      state.workspace.businessCategory = fresh.businessConfiguration.businessCategory;
    }

    if (!state.organization.companyName || state.organization.companyName === previousAppName) {
      state.organization.companyName = fresh.businessConfiguration?.businessName || fresh.appName || state.organization.companyName;
    }
    if (fresh.previewUrl) {
      state.organization.website = fresh.previewUrl;
    }

    safeWrite(state);
  }

  function createOverlay() {
    if (overlay) return overlay;

    overlay = document.createElement('div');
    overlay.className = 'onboarding-overlay';
    overlay.setAttribute('role', 'dialog');
    overlay.setAttribute('aria-modal', 'true');
    overlay.setAttribute('aria-labelledby', 'onboarding-title');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.innerHTML = `
      <div class="onboarding-overlay__frame">
        <header class="onboarding-flow-bar">
          <a href="../preview.html" class="onboarding-flow-bar__back">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M19 12H5M12 19l-7-7 7-7"/></svg>
            Back to preview
          </a>
          <div class="onboarding-flow-bar__center">
            <span class="onboarding-flow-bar__mark" aria-hidden="true">Z</span>
            <span class="onboarding-flow-bar__title">Deploy to production</span>
          </div>
          <span class="onboarding-flow-bar__badge">Secure setup</span>
        </header>
      <div class="onboarding-shell" role="document">
        <aside class="onboarding-sidebar">
          <div class="onboarding-brand">
            <span class="onboarding-brand__eyebrow">Deploy Onboarding</span>
            <h2 class="onboarding-brand__title" id="onboarding-title">Turn your preview into production.</h2>
            <p class="onboarding-brand__copy">Complete setup once. Zappora carries your generated app into its first workspace, plan, and deployment.</p>
          </div>
          <div class="onboarding-preview" id="onboarding-preview-panel"></div>
          <div class="onboarding-steps" id="onboarding-stepper"></div>
        </aside>
        <section class="onboarding-main">
          <header class="onboarding-main__header">
            <div>
              <p class="onboarding-main__eyebrow" id="onboarding-step-eyebrow">Step 1</p>
              <h3 class="onboarding-main__title" id="onboarding-step-title">Authentication</h3>
            </div>
            <button type="button" class="onboarding-close" aria-label="Close deployment onboarding">&times;</button>
          </header>
          <div class="onboarding-alert" id="onboarding-alert" hidden></div>
          <div class="onboarding-main__body" id="onboarding-body"></div>
          <footer class="onboarding-main__footer" id="onboarding-footer"></footer>
        </section>
      </div>
      </div>`;

    document.body.appendChild(overlay);
    overlay.querySelector('.onboarding-close').addEventListener('click', close);
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay && !isLockedStep()) {
        close();
      }
    });
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape' && overlay.classList.contains('is-open') && !isLockedStep()) {
        close();
      }
    });

    return overlay;
  }

  function isLockedStep() {
    const stepId = getCurrentStep().id;
    return stepId === 'deployment';
  }

  function close() {
    stopPolling();
    if (!overlay) return;
    overlay.classList.remove('is-open');
    overlay.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('onboarding-active');
    document.body.style.overflow = '';

    const params = new URLSearchParams(window.location.search);
    if (params.get('from') === 'preview') {
      window.location.href = '../preview.html';
    }
  }

  function notify(message, type) {
    const alert = overlay?.querySelector('#onboarding-alert');
    if (!alert) return;
    if (!message) {
      alert.hidden = true;
      alert.textContent = '';
      alert.className = 'onboarding-alert';
      return;
    }
    alert.hidden = false;
    alert.textContent = message;
    alert.className = `onboarding-alert is-${type || 'info'}`;
  }

  function toast(message) {
    const node = document.createElement('div');
    node.className = 'onboarding-toast';
    node.setAttribute('role', 'status');
    node.textContent = message;
    document.body.appendChild(node);
    requestAnimationFrame(() => node.classList.add('is-visible'));
    setTimeout(() => {
      node.classList.remove('is-visible');
      setTimeout(() => node.remove(), 250);
    }, 2600);
  }

  function createInitialState(plan, platform) {
    const preview = readFreshPreviewContext();
    const persisted = sanitizePersistedState(readRuntimeState(), preview);
    const session = AuthService.getCurrentUser();
    global.ZapporaBilling?.clear?.();

    const preferredPlatforms = normalizePlatforms(platform);
    const suggestedPlan = plan ? global.ZapporaPricingAPI?.toBillingSnapshot(plan, platform) : null;

    const baseState = {
      selectedPlan: {},
      planConfirmed: false,
      suggestedPlanId: suggestedPlan?.catalogPlanId || '',
      preview,
      auth: {
        mode: session ? 'session' : 'signup',
        provider: '',
        name: session?.name || '',
        email: session?.email || '',
        rememberSession: true,
        verificationMethod: 'code',
        verified: false,
        sessionAcknowledged: false,
        pendingPassword: '',
      },
      workspace: {
        workspaceName: preview.appName || '',
        businessName: preview.businessConfiguration?.businessName || preview.appName || '',
        businessCategory: preview.businessConfiguration?.businessCategory || BUSINESS_CATEGORIES[0],
        country: 'India',
        timezone: 'Asia/Kolkata',
        currency: 'INR',
        language: 'English',
      },
      organization: {
        companyName: preview.businessConfiguration?.businessName || preview.appName || '',
        gstNumber: '',
        phone: '',
        address: '',
        website: preview.previewUrl || '',
      },
      platforms: preferredPlatforms,
      developerAccounts: {
        googlePlayConnected: false,
        appleConnected: false,
        googleDeveloperEmail: '',
        appleDeveloperEmail: '',
      },
      domain: {
        mode: 'free',
        customDomain: '',
        purchasedDomain: '',
        validation: null,
      },
      features: [],
      billing: {
        paymentMethod: 'UPI',
        coupon: '',
        promoCode: '',
        gstNumber: '',
        invoicePreference: 'gst-ready',
      },
      deployment: {
        id: '',
        percent: 0,
        status: 'idle',
        stages: [],
        estimatedSecondsRemaining: 0,
      },
    };

    return mergeState(baseState, persisted || {});
  }

  function normalizeBillingPlanId(planId) {
    const resolved = global.ZapporaPricingAPI?.resolvePlan(planId);
    if (resolved?.billingPlanId) return resolved.billingPlanId;
    if (!planId || planId === 'enterprise') return planId;
    return planId.endsWith('_monthly') ? planId : `${planId}_monthly`;
  }

  function normalizeCatalogPlanId(planId) {
    const resolved = global.ZapporaPricingAPI?.resolvePlan(planId);
    return resolved?.id || (planId ? planId.replace(/_monthly$/, '') : planId);
  }

  function mergeState(base, incoming) {
    const merged = {
      ...base,
      ...incoming,
      auth: { ...base.auth, ...(incoming?.auth || {}) },
      workspace: { ...base.workspace, ...(incoming?.workspace || {}) },
      organization: { ...base.organization, ...(incoming?.organization || {}) },
      developerAccounts: { ...base.developerAccounts, ...(incoming?.developerAccounts || {}) },
      domain: { ...base.domain, ...(incoming?.domain || {}) },
      billing: { ...base.billing, ...(incoming?.billing || {}) },
      deployment: { ...base.deployment, ...(incoming?.deployment || {}) },
      preview: { ...(incoming?.preview || {}), ...(base.preview || {}) },
      selectedPlan: incoming?.planConfirmed ? { ...(base.selectedPlan || {}), ...(incoming?.selectedPlan || {}) } : (base.selectedPlan || {}),
      planConfirmed: Boolean(incoming?.planConfirmed && incoming?.selectedPlan?.planId),
      platforms: Array.isArray(incoming?.platforms) ? incoming.platforms.slice() : base.platforms.slice(),
      features: Array.isArray(incoming?.features) ? incoming.features.slice() : base.features.slice(),
    };
    if (merged.selectedPlan?.planId) {
      merged.selectedPlan.planId = normalizeBillingPlanId(merged.selectedPlan.planId);
    }
    return merged;
  }

  function normalizePlatforms(platform) {
    if (platform === 'all') return ['web', 'android', 'ios', 'pwa'];
    if (!platform) return ['web'];
    return platform === 'web' ? ['web', 'pwa'] : [platform];
  }

  function inferFeatures(planId) {
    const catalogPlanId = normalizeCatalogPlanId(planId);
    const base = ['Analytics', 'Payments', 'Booking', 'CRM', 'WhatsApp', 'Email', 'Maps'];
    if (catalogPlanId === 'scale') {
      return [...base, 'Inventory', 'Push Notifications', 'Role Management', 'AI Assistant', 'Marketing'];
    }
    if (catalogPlanId === 'growth') {
      return [...base, 'AI Assistant', 'Marketing', 'Role Management'];
    }
    return base;
  }

  function getPlanIncludedFeatures(planId) {
    const catalogPlanId = normalizeCatalogPlanId(planId);
    const launch = ['Analytics', 'Payments', 'Booking', 'CRM', 'WhatsApp', 'Email', 'Maps'];
    if (catalogPlanId === 'scale') {
      return [...launch, 'Inventory', 'Push Notifications', 'Role Management', 'AI Assistant', 'Marketing'];
    }
    if (catalogPlanId === 'growth') {
      return [...launch, 'AI Assistant', 'Marketing', 'Role Management'];
    }
    return launch;
  }

  const ADDON_PRICING_INR = {
    Inventory: 499,
    'Push Notifications': 399,
    Marketing: 299,
    'AI Assistant': 199,
    'Role Management': 149,
  };

  function getFeatureAddonPrice(feature, planId) {
    const included = new Set(getPlanIncludedFeatures(planId));
    if (included.has(feature)) return null;
    const price = ADDON_PRICING_INR[feature];
    return price ? `+₹${price}/mo extra` : '+₹199/mo extra';
  }

  function getCurrentStep() {
    const visibleSteps = getVisibleSteps();
    return visibleSteps[currentStepIndex] || visibleSteps[0] || STEP_ORDER[0];
  }

  function getVisibleSteps() {
    return STEP_ORDER.filter((step) => {
      if (step.id === 'verify') {
        return state?.auth?.provider === 'email' && !state?.auth?.verified;
      }
      return true;
    });
  }

  function syncStepIndex() {
    const visibleSteps = getVisibleSteps();
    const currentId = getCurrentStep()?.id || 'auth';
    const nextIndex = visibleSteps.findIndex((step) => step.id === currentId);
    currentStepIndex = Math.max(0, nextIndex === -1 ? 0 : nextIndex);
  }

  function saveState(nextPartial) {
    state = mergeState(state, nextPartial || {});
    safeWrite(state);
    global.ZapporaDeployAPI?.saveOnboardingState(state);
  }

  function open(plan, platform) {
    stopPolling();
    try { sessionStorage.removeItem(ONBOARDING_KEY); } catch { /* ignore */ }
    global.ZapporaBilling?.clear?.();
    state = createInitialState(plan, platform);
    currentStepIndex = 0;
    syncStepIndex();
    createOverlay();
    overlay.classList.add('is-open');
    overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('onboarding-active');
    document.body.style.overflow = 'hidden';
    render();
  }

  function render() {
    if (!overlay || !state) return;

    ensureLatestPreviewInState();

    const visibleSteps = getVisibleSteps();
    const step = visibleSteps[currentStepIndex];
    overlay.querySelector('#onboarding-step-eyebrow').textContent = `Step ${currentStepIndex + 1} of ${visibleSteps.length}`;
    overlay.querySelector('#onboarding-step-title').textContent = step.label;
    overlay.querySelector('#onboarding-preview-panel').innerHTML = renderPreviewPanel();
    overlay.querySelector('#onboarding-stepper').innerHTML = visibleSteps.map(renderStepItem).join('');
    overlay.querySelector('#onboarding-body').innerHTML = renderStepBody(step.id);
    overlay.querySelector('#onboarding-footer').innerHTML = renderFooter(step.id, visibleSteps.length);
    bindStepEvents(step.id);
    if (step.id === 'review' && global.ZapporaPaymentAPI?.loadRazorpaySdk) {
      global.ZapporaPaymentAPI.loadRazorpaySdk().catch(() => {});
    }
  }

  function updateDeploymentProgress() {
    if (!overlay || !state || getCurrentStep().id !== 'deployment') return;
    const deployment = state.deployment;
    const body = overlay.querySelector('#onboarding-body');
    if (body) body.innerHTML = renderDeploymentStep();
    const active = deployment.stages?.find((stage) => stage.status === 'in_progress');
    const titleEl = overlay.querySelector('#onboarding-step-title');
    if (titleEl && active?.label) titleEl.textContent = active.label;
  }

  function renderStepItem(step, index) {
    const currentId = getCurrentStep().id;
    let stateClass = 'pending';
    if (step.id === currentId) stateClass = 'active';
    if (index < currentStepIndex) stateClass = 'done';

    return `
      <div class="stepper-item is-${stateClass}">
        <span class="stepper-item__dot">${index + 1}</span>
        <div>
          <p class="stepper-item__label">${step.label}</p>
          <p class="stepper-item__meta">${stateClass === 'done' ? 'Configured' : stateClass === 'active' ? 'In progress' : 'Pending'}</p>
        </div>
      </div>`;
  }

  function formatPreviewStatus(preview) {
    if (!preview?.previewUrl) return 'Not ready';
    try {
      const parsed = new URL(preview.previewUrl);
      const host = parsed.hostname;
      const label = host.length > 22 ? `${host.slice(0, 20)}…` : host;
      return `Live · ${label}`;
    } catch {
      return truncate(preview.previewUrl, 26);
    }
  }

  function formatCapturedAt(preview) {
    const raw = preview?.previewCapturedAt;
    if (!raw) return '';
    const date = new Date(raw);
    if (Number.isNaN(date.getTime())) return '';
    return `Updated ${date.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}`;
  }

  function renderPreviewPanel() {
    const preview = state.preview || {};
    const plan = state.selectedPlan || {};
    const platforms = state.platforms.map(formatPlatform).join(', ');
    const capturedAt = formatCapturedAt(preview);
    const previewStatus = formatPreviewStatus(preview);
    const statusClass = preview.previewUrl ? 'is-live' : 'is-pending';
    return `
      <div class="preview-card">
        <div class="preview-card__head">
          <p class="preview-card__eyebrow">Carried from preview</p>
          ${capturedAt ? `<span class="preview-card__stamp">${escapeHtml(capturedAt)}</span>` : ''}
        </div>
        <h4 class="preview-card__title">${escapeHtml(preview.appName || 'Generated App')}</h4>
        <p class="preview-card__copy">${escapeHtml(preview.prompt || 'Your AI-generated application stays attached to this deployment journey.')}</p>
        <div class="preview-card__grid">
          <div><span>Plan</span><strong>${escapeHtml(plan.planName || 'Not selected')}</strong></div>
          <div><span>Preview</span><strong class="preview-card__status ${statusClass}">${escapeHtml(previewStatus)}</strong></div>
          <div><span>Template</span><strong>${escapeHtml(preview.selectedTemplate || 'Business Starter')}</strong></div>
          <div><span>Platforms</span><strong>${escapeHtml(platforms || 'Web')}</strong></div>
        </div>
        ${preview.previewUrl ? `<a href="${escapeAttribute(preview.previewUrl)}" class="preview-card__link" target="_blank" rel="noopener noreferrer">Open live preview</a>` : ''}
      </div>`;
  }

  function renderStepBody(stepId) {
    switch (stepId) {
      case 'auth':
        return renderAuthStep();
      case 'verify':
        return renderVerifyStep();
      case 'plan':
        return renderPlanStep();
      case 'workspace':
        return renderWorkspaceStep();
      case 'organization':
        return renderOrganizationStep();
      case 'platforms':
        return renderPlatformStep();
      case 'accounts':
        return renderDeveloperAccountsStep();
      case 'domain':
        return renderDomainStep();
      case 'features':
        return renderFeaturesStep();
      case 'review':
        return renderReviewStep();
      case 'deployment':
        return renderDeploymentStep();
      case 'success':
        return renderSuccessStep();
      default:
        return '';
    }
  }

  function renderFooter(stepId, stepCount) {
    if (stepId === 'deployment') {
      return `
        <div class="footer-spacer"></div>
        <button type="button" class="btn btn--ghost" disabled>Deployment in progress</button>`;
    }

    if (stepId === 'success') {
      return `
        <button type="button" class="btn btn--ghost" data-action="close-success">Close</button>
        <a href="../dashboard/dashboard.html" class="btn btn--primary">Open Dashboard</a>`;
    }

    if (stepId === 'auth') {
      const session = AuthService.getCurrentUser();
      const mode = state.auth?.mode || 'signup';
      if (session && !state.auth?.sessionAcknowledged) {
        return `
          <button type="button" class="btn btn--ghost" data-action="back" disabled>Back</button>
          <button type="button" class="btn btn--primary" disabled>Select an account option above</button>`;
      }
      const isFirst = currentStepIndex === 0;
      const primaryLabel = mode === 'signin' ? 'Sign in' : 'Create account';
      return `
        <button type="button" class="btn btn--ghost" data-action="back"${isFirst ? ' disabled' : ''}>Back</button>
        <button type="button" class="btn btn--primary" data-action="next">${primaryLabel}</button>`;
    }

    const isFirst = currentStepIndex === 0;
    const isReview = stepId === 'review';
    const isPlan = stepId === 'plan';
    const planReady = Boolean(state?.planConfirmed && state?.selectedPlan?.planId);
    const nextLabel = isReview ? 'Deploy Now' : currentStepIndex === stepCount - 1 ? 'Finish' : 'Continue';
    return `
      <button type="button" class="btn btn--ghost" data-action="back"${isFirst ? ' disabled' : ''}>Back</button>
      <button type="button" class="btn btn--primary" data-action="next"${isPlan && !planReady ? ' disabled' : ''}>${isPlan && !planReady ? 'Select a plan' : nextLabel}</button>`;
  }

  function renderPlanStep() {
    const plans = global.ZapporaPricingAPI?.getPlans?.('all') || [];
    const selectedId = normalizeCatalogPlanId(state.selectedPlan?.planId || state.selectedPlan?.catalogPlanId || state.suggestedPlanId || '');
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step ${currentStepIndex + 1}</p>
            <h4>Choose a plan for this app</h4>
          </div>
          <p class="section-copy">Every new app requires its own plan selection — your previous app subscriptions are not carried over. Pick the tier that fits this deployment.</p>
        </div>
        <div class="onboarding-plan-grid">
          ${plans.filter((p) => p.id !== 'enterprise').map((plan) => {
            const active = selectedId === plan.id;
            return `
            <button type="button" class="onboarding-plan-card${active ? ' is-selected' : ''}${plan.popular ? ' is-popular' : ''}" data-plan-select="${escapeAttribute(plan.id)}">
              ${plan.popular ? '<span class="onboarding-plan-card__badge">Most Popular</span>' : ''}
              <h4>${escapeHtml(plan.name)}</h4>
              <p class="onboarding-plan-card__tagline">${escapeHtml(plan.tagline)}</p>
              <p class="onboarding-plan-card__price">${escapeHtml(plan.priceLabel)}<small>${escapeHtml(plan.period || '/month')}</small></p>
              <ul>${plan.features.slice(0, 5).map((f) => `<li>${escapeHtml(f)}</li>`).join('')}</ul>
              <span class="onboarding-plan-card__cta">${active ? 'Selected for this app' : 'Select plan'}</span>
            </button>`;
          }).join('')}
        </div>
        ${state.planConfirmed && state.selectedPlan?.planName ? `<p class="onboarding-plan-note">Selected: <strong>${escapeHtml(state.selectedPlan.planName)}</strong> · ₹${state.selectedPlan.price || 0}/mo after trial</p>` : '<p class="onboarding-plan-note">Select one plan to continue — billing applies to this app only.</p>'}
      </section>`;
  }

  function renderAuthStep() {
    const providers = [
      { id: 'google', label: 'Continue with Google', badge: 'OAuth' },
    ];
    const session = AuthService.getCurrentUser();
    const mode = state.auth?.mode || (session ? 'session' : 'signup');
    const showSessionCard = Boolean(session) && mode !== 'signup' && mode !== 'signin';

    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 1</p>
            <h4>${showSessionCard ? 'Choose how to continue' : 'Create an account or sign in'}</h4>
          </div>
          <p class="section-copy">${showSessionCard
    ? 'You already have an active session. Continue with it, or sign out to use a different account.'
    : 'Create a new Zappora account for this deployment, or sign in with an existing one. Email sign-up requires verification before provisioning.'}</p>
        </div>
        ${showSessionCard ? `
          <div class="session-card">
            <p class="session-card__eyebrow">Active session</p>
            <h5>${escapeHtml(session.name || session.email || 'Signed in user')}</h5>
            <p>${escapeHtml(session.email || '')} · ${escapeHtml(capitalize(session.provider || 'account'))}</p>
            <div class="session-card__actions">
              <button type="button" class="btn btn--outline btn--sm" data-action="keep-session">Continue as current user</button>
              <button type="button" class="btn btn--ghost btn--sm" data-action="sign-out">Use another account</button>
            </div>
          </div>
          <div class="auth-divider"><span>or use a different account</span></div>` : ''}
        ${!showSessionCard ? `
        <div class="auth-mode-tabs" role="tablist" aria-label="Authentication mode">
          <button type="button" class="auth-mode-tab${mode === 'signup' ? ' is-active' : ''}" data-auth-mode="signup" role="tab" aria-selected="${mode === 'signup'}">Create account</button>
          <button type="button" class="auth-mode-tab${mode === 'signin' ? ' is-active' : ''}" data-auth-mode="signin" role="tab" aria-selected="${mode === 'signin'}">Sign in</button>
        </div>` : ''}
        <div class="provider-grid">
          ${providers.map((provider) => `
            <button type="button" class="provider-card" data-provider="${provider.id}">
              <span class="provider-card__label">${provider.label}</span>
              <span class="provider-card__badge">${provider.badge}</span>
            </button>`).join('')}
        </div>
        ${!showSessionCard ? `
        <div class="form-panel">
          <div class="form-panel__header">
            <div>
              <p class="section-eyebrow">${mode === 'signin' ? 'Email Sign In' : 'Email Sign Up'}</p>
              <h5>${mode === 'signin' ? 'Sign in with email' : 'Create your account'}</h5>
            </div>
          </div>
          <div class="form-grid form-grid--two">
            ${mode === 'signup' ? `
            <label class="field">
              <span>Full Name</span>
              <input class="form-input" id="auth-name" type="text" value="${escapeAttribute(state.auth.name)}" autocomplete="name" placeholder="Aarav Kapoor">
            </label>` : ''}
            <label class="field${mode === 'signin' ? ' field--span-2' : ''}">
              <span>Work Email</span>
              <input class="form-input" id="auth-email" type="email" value="${escapeAttribute(state.auth.email)}" autocomplete="email" placeholder="founder@business.com">
            </label>
            <label class="field field--span-2">
              <span>Password</span>
              <input class="form-input" id="auth-password" type="password" value="" autocomplete="${mode === 'signin' ? 'current-password' : 'new-password'}" placeholder="${mode === 'signin' ? 'Enter your password' : 'At least 8 characters'}">
            </label>
            ${mode === 'signup' ? `
            <label class="field field--span-2">
              <span>Confirm Password</span>
              <input class="form-input" id="auth-password-confirm" type="password" value="" autocomplete="new-password" placeholder="Re-enter your password">
            </label>` : ''}
          </div>
          <label class="checkbox-row">
            <input type="checkbox" id="auth-remember"${state.auth.rememberSession ? ' checked' : ''}>
            <span>Remember this device and restore the session automatically.</span>
          </label>
          <p class="helper-copy">${mode === 'signin'
    ? 'Sign in only completes after your credentials are verified. You will not be signed in until you submit this form.'
    : 'A verification code will be emailed before workspace provisioning. Your account is not active until verification is complete.'}</p>
        </div>` : ''}
      </section>`;
  }

  function renderVerifyStep() {
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 2</p>
            <h4>Verify your email before provisioning</h4>
          </div>
          <p class="section-copy">Unverified email accounts cannot create workspaces, subscriptions, or deploy resources.</p>
        </div>
        <div class="verification-card">
          <p class="verification-card__title">Verification code sent</p>
          <p class="verification-card__copy">We sent a verification code to <strong>${escapeHtml(state.auth.email)}</strong>.</p>
          <div class="form-grid form-grid--two">
            <label class="field">
              <span>Verification code</span>
              <input class="form-input" id="verify-code" type="text" inputmode="numeric" autocomplete="one-time-code" placeholder="Enter the code from your email">
            </label>
            <div class="verification-card__note">
              <span class="pill">Email verification</span>
              <p>Enter the code sent by Amazon Cognito. Codes expire after a short time for your security.</p>
            </div>
          </div>
          <button type="button" class="btn btn--outline btn--sm" data-action="resend-verification">Resend verification</button>
        </div>
      </section>`;
  }

  function renderWorkspaceStep() {
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 3</p>
            <h4>Create the workspace for your first app</h4>
          </div>
          <p class="section-copy">Zappora automatically assigns a workspace ID, tenant ID, and organization ID while keeping your AI-generated app as the first app inside it.</p>
        </div>
        <div class="form-grid form-grid--two">
          <label class="field">
            <span>Workspace Name</span>
            <input class="form-input" id="workspace-name" type="text" value="${escapeAttribute(state.workspace.workspaceName)}" placeholder="Glowup Studio">
          </label>
          <label class="field">
            <span>Business Name</span>
            <input class="form-input" id="workspace-business-name" type="text" value="${escapeAttribute(state.workspace.businessName)}" placeholder="Glowup Studio">
          </label>
          <label class="field">
            <span>Business Category</span>
            <select class="form-input" id="workspace-category">${BUSINESS_CATEGORIES.map((item) => option(item, state.workspace.businessCategory)).join('')}</select>
          </label>
          <label class="field">
            <span>Country</span>
            <select class="form-input" id="workspace-country">${global.ZapporaDeployAPI.COUNTRIES.map((item) => option(item, state.workspace.country)).join('')}</select>
          </label>
          <label class="field">
            <span>Timezone</span>
            <select class="form-input" id="workspace-timezone">${global.ZapporaDeployAPI.TIMEZONES.map((item) => option(item, state.workspace.timezone)).join('')}</select>
          </label>
          <label class="field">
            <span>Currency</span>
            <select class="form-input" id="workspace-currency">${global.ZapporaDeployAPI.CURRENCIES.map((item) => option(item, state.workspace.currency)).join('')}</select>
          </label>
          <label class="field">
            <span>Language</span>
            <select class="form-input" id="workspace-language">${global.ZapporaDeployAPI.LANGUAGES.map((item) => option(item, state.workspace.language)).join('')}</select>
          </label>
          <div class="generated-identifiers">
            <span class="pill">Auto-generated</span>
            <p>Workspace, tenant, and organization identifiers are created after validation.</p>
          </div>
        </div>
      </section>`;
  }

  function renderOrganizationStep() {
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 4</p>
            <h4>Set up the organization profile</h4>
          </div>
          <p class="section-copy">This profile powers invoicing, compliance, notifications, and tenancy metadata.</p>
        </div>
        <div class="form-grid form-grid--two">
          <label class="field">
            <span>Company Name</span>
            <input class="form-input" id="org-company-name" type="text" value="${escapeAttribute(state.organization.companyName)}" placeholder="Glowup Private Limited">
          </label>
          <label class="field">
            <span>GST Number <small>(optional)</small></span>
            <input class="form-input" id="org-gst-number" type="text" value="${escapeAttribute(state.organization.gstNumber)}" placeholder="29ABCDE1234F1Z5">
          </label>
          <label class="field">
            <span>Phone</span>
            <input class="form-input" id="org-phone" type="tel" value="${escapeAttribute(state.organization.phone)}" placeholder="+91 98765 43210">
          </label>
          <label class="field">
            <span>Website</span>
            <input class="form-input" id="org-website" type="url" value="${escapeAttribute(state.organization.website)}" placeholder="https://yourcompany.com">
          </label>
          <label class="field field--full">
            <span>Address</span>
            <textarea class="form-input" id="org-address" rows="4" placeholder="Corporate address for billing, support and compliance">${escapeHtml(state.organization.address)}</textarea>
          </label>
        </div>
      </section>`;
  }

  function renderPlatformStep() {
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 5</p>
            <h4>Select deployment targets</h4>
          </div>
          <p class="section-copy">Choose one or many channels. Zappora provisions web, mobile, and progressive delivery from the same generated application.</p>
        </div>
        <div class="selection-grid">
          ${['web', 'android', 'ios'].map((item) => `
            <button type="button" class="select-card${state.platforms.includes(item) ? ' is-selected' : ''}" data-platform-card="${item}">
              <span class="select-card__eyebrow">Deploy target</span>
              <strong>${formatPlatform(item)}</strong>
              <p>${platformDescription(item)}</p>
            </button>`).join('')}
        </div>
      </section>`;
  }

  function renderDeveloperAccountsStep() {
    const needsGoogle = state.platforms.includes('android');
    const needsApple = state.platforms.includes('ios');
    if (!needsGoogle && !needsApple) {
      return `
        <section class="onboarding-section">
          <div class="section-header">
            <div>
              <p class="section-eyebrow">Step 6</p>
              <h4>Developer accounts</h4>
            </div>
            <p class="section-copy">No mobile targets selected yet. You can skip this step or add Android/iOS later.</p>
          </div>
          <div class="empty-state">
            <h5>Nothing to connect right now</h5>
            <p>Android and iOS developer accounts are only required for store publishing.</p>
          </div>
        </section>`;
    }

    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 6</p>
            <h4>Connect developer accounts</h4>
          </div>
          <p class="section-copy">Google Play and Apple Developer are required for store-ready mobile builds. Zappora still deploys the workspace before store submission.</p>
        </div>
        <div class="account-grid">
          ${needsGoogle ? renderDeveloperAccountCard('googlePlayConnected', 'Google Play Developer Account', 'Publish Android builds, bundles, and store metadata.', 'googleDeveloperEmail') : ''}
          ${needsApple ? renderDeveloperAccountCard('appleConnected', 'Apple Developer Account', 'Sign iOS builds, manage provisioning profiles, and ship to App Store Connect.', 'appleDeveloperEmail') : ''}
        </div>
      </section>`;
  }

  function renderDeveloperAccountCard(key, title, copy, emailKey) {
    const connected = state.developerAccounts[key];
    return `
      <div class="account-card${connected ? ' is-connected' : ''}">
        <div class="account-card__top">
          <div>
            <p class="account-card__eyebrow">${connected ? 'Connected' : 'Action needed'}</p>
            <h5>${title}</h5>
          </div>
          <label class="switch">
            <input type="checkbox" data-account-toggle="${key}"${connected ? ' checked' : ''}>
            <span>${connected ? 'Yes' : 'No'}</span>
          </label>
        </div>
        <p>${copy}</p>
        <label class="field">
          <span>Account Email</span>
          <input class="form-input" id="${emailKey}" type="email" value="${escapeAttribute(state.developerAccounts[emailKey] || '')}" placeholder="developer@business.com">
        </label>
        ${connected ? '' : `
          <div class="instruction-list">
            <p>Recommended next steps</p>
            <ul>
              <li>Create or confirm the developer account owner.</li>
              <li>Enable two-factor authentication.</li>
              <li>Grant Zappora release-manager access.</li>
            </ul>
          </div>`}
      </div>`;
  }

  function renderDomainStep() {
    const validation = state.domain.validation;
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 7</p>
            <h4>Choose your domain strategy</h4>
          </div>
          <p class="section-copy">Every app gets SSL, CDN delivery, and domain health checks before launch.</p>
        </div>
        <div class="selection-grid">
          ${renderDomainCard('free', 'Use free zappora.app domain', `${slugify(state.workspace.workspaceName || state.preview.appName || 'workspace')}.zappora.app`)}
          ${renderDomainCard('custom', 'Connect custom domain', 'Bring your own DNS and validate records before cutover.')}
          ${renderDomainCard('buy', 'Buy new domain', 'Choose a registrar to search and buy directly on their website.')}
        </div>
        ${state.domain.mode === 'custom' ? `
          <div class="form-panel">
            <label class="field">
              <span>Custom Domain</span>
              <input class="form-input" id="custom-domain" type="text" value="${escapeAttribute(state.domain.customDomain)}" placeholder="app.yourbrand.com">
            </label>
          </div>` : ''}
        ${state.domain.mode === 'buy' ? `
          <div class="form-panel">
            <div class="domain-seller-grid">
              ${DOMAIN_SELLERS.map((seller) => `
                <a class="domain-seller-link" href="${seller.url}" target="_blank" rel="noopener noreferrer">
                  <strong>${seller.name}</strong>
                  <span>${seller.copy}</span>
                </a>`).join('')}
            </div>
          </div>` : ''}
        ${validation ? `
          <div class="validation-card${validation.available || validation.mode === 'free' ? ' is-valid' : ' is-warning'}">
            <p><strong>Availability:</strong> ${validation.available ? 'Available' : 'Needs attention'}</p>
            <p><strong>DNS:</strong> ${validation.dnsReady ? 'Validated' : 'Pending configuration'}</p>
            <p><strong>SSL:</strong> ${validation.sslReady ? 'Ready' : 'Will be provisioned after DNS validation'}</p>
          </div>` : ''}
      </section>`;
  }

  function renderDomainCard(id, title, copy) {
    return `
      <button type="button" class="select-card${state.domain.mode === id ? ' is-selected' : ''}" data-domain-mode="${id}">
        <span class="select-card__eyebrow">Domain option</span>
        <strong>${title}</strong>
        <p>${copy}</p>
      </button>`;
  }

  function renderFeaturesStep() {
    const planId = state.selectedPlan?.planId || 'launch';
    const included = new Set(getPlanIncludedFeatures(planId));
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 8</p>
            <h4>Enable platform features</h4>
          </div>
          <p class="section-copy">Included in your ${escapeHtml(normalizeCatalogPlanId(planId))} plan are highlighted. Extra modules show add-on pricing before you pay.</p>
        </div>
        <div class="selection-grid selection-grid--compact">
          ${FEATURES.map((item) => {
            const selected = state.features.includes(item);
            const inPlan = included.has(item);
            const addon = getFeatureAddonPrice(item, planId);
            return `
            <button type="button" class="feature-chip${selected ? ' is-selected' : ''}${inPlan ? ' is-in-plan' : ''}" data-feature="${escapeAttribute(item)}">
              <span>${item}</span>
              ${inPlan ? '<small>Included</small>' : `<small class="feature-chip__addon">${escapeHtml(addon || '')}</small>`}
            </button>`;
          }).join('')}
        </div>
        ${renderAddonSummary(planId)}
      </section>`;
  }

  function buildAddonPayload(planId, features) {
    const included = new Set(getPlanIncludedFeatures(planId));
    const addons = (features || []).filter((f) => !included.has(f)).map((feature) => {
      const priceMatch = String(getFeatureAddonPrice(feature, planId) || '').match(/(\d+)/);
      return {
        feature,
        monthlyInr: priceMatch ? Number(priceMatch[1]) : 199,
        label: getFeatureAddonPrice(feature, planId) || '+₹199/mo extra',
      };
    });
    return {
      addons,
      addonMonthlyTotalInr: addons.reduce((sum, item) => sum + item.monthlyInr, 0),
    };
  }

  function renderAddonSummary(planId) {
    const included = new Set(getPlanIncludedFeatures(planId));
    const extras = state.features.filter((f) => !included.has(f));
    if (!extras.length) return '';
    const lines = extras.map((f) => `${f}: ${getFeatureAddonPrice(f, planId) || '+₹199/mo'}`);
    return `<div class="onboarding-addon-summary"><strong>Extra add-ons selected:</strong><ul>${lines.map((l) => `<li>${escapeHtml(l)}</li>`).join('')}</ul><p>These charges apply on top of your plan after deployment.</p></div>`;
  }

  function renderReviewStep() {
    const plan = state.selectedPlan || {};
    const planId = plan.planId || 'launch';
    const addonPayload = buildAddonPayload(planId, state.features);
    const deploymentTime = estimateDeploymentTime();
    const addonLines = addonPayload.addons.map((a) => `${a.feature}: +₹${a.monthlyInr}/mo`);
    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step ${currentStepIndex + 1}</p>
            <h4>Final review before deployment</h4>
          </div>
          <p class="section-copy">Everything below is created together so the workspace, subscription, deployment, and dashboard stay in sync.</p>
        </div>
        <div class="review-grid">
          ${renderReviewCard('Workspace', [state.workspace.workspaceName, state.workspace.businessCategory, `${state.workspace.country} · ${state.workspace.timezone}`])}
          ${renderReviewCard('Plan', [plan.planName, `${plan.priceLabel || 'Custom'}${plan.period || ''}`, `Billed monthly · ₹${plan.price || (plan.amountPaise ? plan.amountPaise / 100 : 0)}/mo after trial`])}
          ${renderReviewCard('Platforms', state.platforms.map(formatPlatform))}
          ${renderReviewCard('Domain', [describeDomainChoice(), state.domain.validation?.sslReady ? 'SSL ready' : 'SSL on provisioning'])}
          ${renderReviewCard('Included Features', getPlanIncludedFeatures(planId))}
          ${addonLines.length ? renderReviewCard('Extra Add-ons (billable)', [...addonLines, `Total add-ons: ₹${addonPayload.addonMonthlyTotalInr}/mo`]) : ''}
          ${renderReviewCard('Developer Accounts', summarizeDeveloperAccounts())}
          ${renderReviewCard('Estimated Deployment Time', [deploymentTime])}
        </div>
      </section>`;
  }

  function renderReviewCard(title, items) {
    return `
      <div class="review-card">
        <p class="review-card__eyebrow">${title}</p>
        <div class="review-card__items">
          ${items.filter(Boolean).map((item) => `<span>${escapeHtml(item)}</span>`).join('')}
        </div>
      </div>`;
  }

  function renderDeploymentStep() {
    const deployment = state.deployment;
    const active = deployment.stages.find((stage) => stage.status === 'in_progress');
    const estimate = formatEta(deployment.estimatedSecondsRemaining);

    return `
      <section class="onboarding-section">
        <div class="section-header">
          <div>
            <p class="section-eyebrow">Step 11</p>
            <h4>Deploying your application</h4>
          </div>
          <p class="section-copy">Progress is stage-based and updates in real time as the deployment pipeline advances through infrastructure and build milestones.</p>
        </div>
        <div class="deployment-progress">
          <div class="deployment-progress__header">
            <div>
              <p class="deployment-progress__label">${active ? active.label : 'Initializing deployment'}</p>
              <strong>${deployment.percent}%</strong>
            </div>
            <div class="deployment-progress__eta">
              <span>Estimated</span>
              <strong>${estimate}</strong>
            </div>
          </div>
          <div class="deployment-progress__track">
            <span style="width:${deployment.percent}%"></span>
          </div>
          <div class="deployment-stage-list">
            ${deployment.stages.map((stage) => `
              <div class="deployment-stage is-${stage.status}">
                <span class="deployment-stage__status">${stage.status === 'completed' ? 'OK' : stage.status === 'in_progress' ? `${stage.percent}%` : '...'}</span>
                <span>${escapeHtml(stage.label)}</span>
              </div>`).join('')}
          </div>
        </div>
      </section>`;
  }

  function getLiveWebsiteUrl(deployment = {}) {
    const artifacts = deployment.artifacts || {};
    const domain = deployment.domain || {};
    const candidates = [
      artifacts.liveUrl,
      domain.liveDomain,
      artifacts.websiteUrl,
      artifacts.previewUrl,
      state.preview?.previewUrl,
    ];
    for (const value of candidates) {
      if (typeof value === 'string' && value.trim().startsWith('http')) {
        return value.trim();
      }
    }
    return '';
  }

  function getArtifactDownloadUrl(deployment, field) {
    const artifacts = deployment?.artifacts || {};
    const direct = artifacts[field];
    if (typeof direct === 'string' && (direct.startsWith('https://') || direct.startsWith('http://'))) {
      return direct;
    }
    return '';
  }

  function isInstallableAndroidReady(deployment = state.deployment || {}) {
    const status = deployment?.artifacts?.androidBuildStatus;
    if (status === 'SUCCEEDED') return true;
    if (status === 'source_only' || status === 'codebuild_failed' || status === 'TIMEOUT' || status === 'FAILED') {
      return false;
    }
    // Legacy deployments uploaded Expo source zip as .apk — treat as not installable.
    const apkUrl = deployment?.artifacts?.androidApkUrl || '';
    const expoUrl = deployment?.artifacts?.expoSourceZipUrl || '';
    if (apkUrl && expoUrl && apkUrl === expoUrl) return false;
    if (apkUrl && !expoUrl && apkUrl.includes('-expo-source')) return false;
    return Boolean(status);
  }

  function getAndroidDownloadMeta(deployment = state.deployment || {}) {
    if (isInstallableAndroidReady(deployment)) {
      return {
        apkLabel: 'Download Android APK',
        aabLabel: 'Download Android AAB',
        apkField: 'androidApkUrl',
        aabField: 'androidAabUrl',
        artifactHint: 'Android packages ready',
      };
    }
    return {
      apkLabel: 'Download Expo Source (APK building)',
      aabLabel: 'Download Expo Source',
      apkField: 'expoSourceZipUrl',
      aabField: 'expoSourceZipUrl',
      artifactHint: 'Expo mobile source ready — installable APK builds after CodeBuild',
    };
  }

  async function openArtifactDownload(artifactType) {
    const deployment = state.deployment || {};
    const deploymentId = deployment.deploymentId || deployment.id;
    const androidReady = isInstallableAndroidReady(deployment);
    const fieldMap = {
      'android-apk': androidReady ? 'androidApkUrl' : 'expoSourceZipUrl',
      'android-aab': androidReady ? 'androidAabUrl' : 'expoSourceZipUrl',
      ios: 'iosBuildUrl',
    };
    const field = fieldMap[artifactType];
    const directUrl = field ? getArtifactDownloadUrl(deployment, field) : '';
    if (directUrl) {
      if ((artifactType === 'android-apk' || artifactType === 'android-aab') && !androidReady) {
        notify('Installable APK is still building. Downloading Expo mobile source project instead.', 'info');
      }
      window.open(directUrl, '_blank', 'noopener,noreferrer');
      return;
    }
    if (!deploymentId) {
      notify('Deployment is not ready yet.', 'error');
      return;
    }
    try {
      const result = await global.ZapporaDeployAPI.getArtifactDownloadUrl(deploymentId, artifactType);
      if (result.downloadUrl) {
        if ((artifactType === 'android-apk' || artifactType === 'android-aab') && !androidReady) {
          notify('Installable APK is still building. Downloading Expo mobile source project instead.', 'info');
        }
        window.open(result.downloadUrl, '_blank', 'noopener,noreferrer');
        return;
      }
      notify(result.error || 'Download is not available yet.', 'error');
    } catch (error) {
      notify(error.message || 'Download failed.', 'error');
    }
  }

  function formatLiveDomain(domain = {}, deployment = state.deployment || {}) {
    const liveUrl = getLiveWebsiteUrl(deployment);
    if (liveUrl) return liveUrl;
    const value = domain.liveDomain ?? domain.customDomain ?? domain.purchasedDomain ?? '';
    if (typeof value === 'string' && value.trim()) return value.trim();
    if (value && typeof value === 'object') {
      const nested = value.liveDomain || value.customDomain || value.purchasedDomain;
      if (typeof nested === 'string' && nested.trim()) return nested.trim();
    }
    return describeDomainChoice();
  }

  function renderSuccessStep() {
    const deployment = state.deployment || {};
    const domain = deployment.domain || {};
    const workspace = deployment.workspace || state.workspace || {};
    const executionId = deployment.deploymentId || deployment.id || '';
    const liveWebsiteUrl = getLiveWebsiteUrl(deployment);
    const androidMeta = getAndroidDownloadMeta(deployment);
    return `
      <section class="onboarding-section">
        <div class="success-hero">
          <span class="success-hero__badge">Deployment Successful</span>
          <h4>Your app is live and your workspace is ready.</h4>
          <p>Zappora created the workspace, linked the generated app as the first app, and completed deployment provisioning.</p>
        </div>
        <div class="review-grid">
          ${renderReviewCard('Workspace', [workspace.workspaceName, workspace.workspaceId, workspace.tenantId])}
          ${renderReviewCard('Live Domain', [formatLiveDomain(domain, deployment), domain.apiUrl || 'API endpoint ready'])}
          ${executionId ? renderReviewCard('Deployment', [`Execution: ${executionId}`, deployment.status === 'ready' ? 'Step Function completed' : `Status: ${deployment.status || 'unknown'}`]) : ''}
          ${renderReviewCard('Artifacts', ['Dashboard access', 'Website live', state.platforms.includes('android') ? androidMeta.artifactHint : '', state.platforms.includes('ios') ? 'iOS build ready' : ''])}
        </div>
        <div class="success-actions">
          <a class="btn btn--primary" href="../dashboard/dashboard.html">Open Dashboard</a>
          ${liveWebsiteUrl ? `<a class="btn btn--outline" href="${liveWebsiteUrl}" target="_blank" rel="noopener noreferrer">Visit Live Website</a>` : '<button type="button" class="btn btn--outline" disabled>Website provisioning</button>'}
          ${state.platforms.includes('android') ? `<button type="button" class="btn btn--outline" data-action="download-android-apk">${androidMeta.apkLabel}</button>` : ''}
          ${state.platforms.includes('android') ? `<button type="button" class="btn btn--outline" data-action="download-android-aab">${androidMeta.aabLabel}</button>` : ''}
          ${state.platforms.includes('ios') ? '<button type="button" class="btn btn--outline" data-action="download-ios">Download iOS Build</button>' : ''}
          <button type="button" class="btn btn--ghost" data-action="copy-api-url">Copy API URL</button>
        </div>
      </section>`;
  }

  function bindStepEvents(stepId) {
    overlay.querySelector('[data-action="back"]')?.addEventListener('click', previousStep);
    overlay.querySelector('[data-action="next"]')?.addEventListener('click', handleNext);
    overlay.querySelector('[data-action="close-success"]')?.addEventListener('click', close);

    if (stepId === 'auth') {
      overlay.querySelectorAll('[data-provider]').forEach((button) => {
        button.addEventListener('click', async () => {
          try {
            await AuthService.loginWithGoogle(Boolean(overlay.querySelector('#auth-remember')?.checked));
          } catch (error) {
            notify(error.message, 'error');
          }
        });
      });

      overlay.querySelectorAll('[data-verify-method]').forEach((button) => {
        button.addEventListener('click', () => {
          saveState({ auth: { verificationMethod: button.dataset.verifyMethod } });
          render();
        });
      });

      overlay.querySelector('[data-action="keep-session"]')?.addEventListener('click', () => {
        const session = AuthService.getCurrentUser();
        if (!session) return;
        saveState({
          auth: {
            mode: 'session',
            provider: session.provider || 'cognito',
            name: session.name,
            email: session.email,
            rememberSession: true,
            verified: true,
            sessionAcknowledged: true,
            pendingPassword: '',
          },
        });
        nextStep();
      });

      overlay.querySelector('[data-action="sign-out"]')?.addEventListener('click', () => {
        AuthService.logout();
        saveState({
          auth: {
            mode: 'signup',
            provider: '',
            name: '',
            email: '',
            rememberSession: true,
            verificationMethod: 'code',
            verified: false,
            sessionAcknowledged: false,
            pendingPassword: '',
          },
        });
        render();
      });

      overlay.querySelectorAll('[data-auth-mode]').forEach((button) => {
        button.addEventListener('click', () => {
          saveState({
            auth: {
              mode: button.dataset.authMode,
              sessionAcknowledged: false,
              verified: false,
              pendingPassword: '',
            },
          });
          render();
        });
      });
    }

    if (stepId === 'verify') {
      overlay.querySelector('[data-action="resend-verification"]')?.addEventListener('click', async () => {
        try { await AuthService.resendVerificationCode(state.auth.email); toast('A new verification code was sent.'); } catch (error) { notify(error.message, 'error'); }
      });
    }

    if (stepId === 'plan') {
      overlay.querySelectorAll('[data-plan-select]').forEach((button) => {
        button.addEventListener('click', () => {
          const catalogId = button.dataset.planSelect;
          const resolved = global.ZapporaPricingAPI?.resolvePlan?.(catalogId);
          if (!resolved) return;
          const snapshot = global.ZapporaPricingAPI.toBillingSnapshot(resolved, state.platforms.includes('web') ? 'all' : (state.platforms[0] || 'all'));
          if (!snapshot) return;
          global.ZapporaBilling?.setSelectedPlan?.(resolved, snapshot.platform || 'all');
          saveState({
            selectedPlan: snapshot,
            planConfirmed: true,
            suggestedPlanId: resolved.id,
            features: inferFeatures(resolved.id),
          });
          render();
        });
      });
    }

    if (stepId === 'platforms') {
      overlay.querySelectorAll('[data-platform-card]').forEach((button) => {
        button.addEventListener('click', () => {
          const platform = button.dataset.platformCard;
          const set = new Set(state.platforms);
          if (set.has(platform)) {
            set.delete(platform);
          } else {
            set.add(platform);
          }
          saveState({ platforms: Array.from(set) });
          render();
        });
      });
    }

    if (stepId === 'accounts') {
      overlay.querySelectorAll('[data-account-toggle]').forEach((input) => {
        input.addEventListener('change', () => {
          saveState({ developerAccounts: { [input.dataset.accountToggle]: input.checked } });
          render();
        });
      });
    }

    if (stepId === 'domain') {
      overlay.querySelectorAll('[data-domain-mode]').forEach((button) => {
        button.addEventListener('click', () => {
          saveState({ domain: { mode: button.dataset.domainMode, validation: null } });
          render();
        });
      });
      overlay.querySelector('[data-action="validate-domain"]')?.addEventListener('click', validateDomainSelection);
    }

    if (stepId === 'features') {
      overlay.querySelectorAll('[data-feature]').forEach((button) => {
        button.addEventListener('click', () => {
          const feature = button.dataset.feature;
          const nextFeatures = new Set(state.features);
          if (nextFeatures.has(feature)) nextFeatures.delete(feature);
          else nextFeatures.add(feature);
          saveState({ features: Array.from(nextFeatures) });
          render();
        });
      });
    }

    if (stepId === 'success') {
      overlay.querySelector('[data-action="copy-api-url"]')?.addEventListener('click', async () => {
        const apiUrl = state.deployment.domain?.apiUrl || '';
        try {
          await navigator.clipboard.writeText(apiUrl);
          toast('API URL copied to clipboard.');
        } catch {
          notify('Clipboard access is unavailable in this browser.', 'error');
        }
      });
      overlay.querySelector('[data-action="download-android-apk"]')?.addEventListener('click', () => {
        openArtifactDownload('android-apk');
      });
      overlay.querySelector('[data-action="download-android-aab"]')?.addEventListener('click', () => {
        openArtifactDownload('android-aab');
      });
      overlay.querySelector('[data-action="download-ios"]')?.addEventListener('click', () => {
        openArtifactDownload('ios');
      });
    }
  }

  async function handleNext() {
    const stepId = getCurrentStep().id;
    try {
      notify('');
      if (stepId === 'auth') {
        await handleAuthContinue();
        return;
      }
      if (stepId === 'verify') {
        await handleVerifyContinue();
        return;
      }
      if (stepId === 'review') {
        await handleDeploy();
        return;
      }
      validateCurrentStep(stepId);
      persistStepValues(stepId);
      nextStep();
    } catch (error) {
      notify(error.message || 'Please review the highlighted fields and try again.', 'error');
    }
  }

  function validateCurrentStep(stepId) {
    const values = collectStepValues(stepId);
    if (stepId === 'workspace') {
      if (!values.workspaceName || !values.businessName) {
        throw new Error('Workspace name and business name are required.');
      }
    }
    if (stepId === 'organization') {
      if (!values.companyName || !values.phone || !values.address) {
        throw new Error('Company name, phone, and address are required.');
      }
    }
    if (stepId === 'platforms') {
      if (!state.platforms.length) {
        throw new Error('Select at least one deployment platform.');
      }
    }
    if (stepId === 'plan') {
      if (!state.planConfirmed || !state.selectedPlan?.planId || !state.selectedPlan?.amountPaise) {
        throw new Error('Select a subscription plan for this app before continuing.');
      }
    }
    if (stepId === 'domain') {
      if (state.domain.mode === 'custom' && !values.customDomain) {
        throw new Error('Enter a custom domain to continue.');
      }
    }
  }

  function persistStepValues(stepId) {
    const values = collectStepValues(stepId);
    if (stepId === 'workspace') {
      const workspace = { ...state.workspace };
      Object.entries(values).forEach(([key, value]) => {
        if (value) workspace[key] = value;
      });
      saveState({
        workspace: {
          ...workspace,
          slug: slugify(workspace.workspaceName),
          workspaceId: workspace.workspaceId || `ws_${slugify(workspace.workspaceName)}`,
          tenantId: workspace.tenantId || `tenant_${slugify(workspace.businessName)}`,
          organizationId: workspace.organizationId || `org_${slugify(workspace.businessName)}`,
        },
      });
      return;
    }
    if (stepId === 'organization') {
      const organization = { ...state.organization };
      Object.entries(values).forEach(([key, value]) => {
        if (value) organization[key] = value;
      });
      saveState({ organization });
      return;
    }
    if (stepId === 'accounts') {
      saveState({
        developerAccounts: {
          ...state.developerAccounts,
          googleDeveloperEmail: values.googleDeveloperEmail,
          appleDeveloperEmail: values.appleDeveloperEmail,
        },
      });
      return;
    }
    if (stepId === 'domain') {
      saveState({
        domain: {
          ...state.domain,
          customDomain: values.customDomain,
          purchasedDomain: values.purchasedDomain,
        },
      });
      return;
    }
    saveState(values);
  }

  function collectStepValues(stepId) {
    if (!overlay) return {};
    switch (stepId) {
      case 'workspace':
        return {
          workspaceName: getValueOrState('workspace-name', state.workspace.workspaceName),
          businessName: getValueOrState('workspace-business-name', state.workspace.businessName),
          businessCategory: getValueOrState('workspace-category', state.workspace.businessCategory),
          country: getValueOrState('workspace-country', state.workspace.country),
          timezone: getValueOrState('workspace-timezone', state.workspace.timezone),
          currency: getValueOrState('workspace-currency', state.workspace.currency),
          language: getValueOrState('workspace-language', state.workspace.language),
        };
      case 'organization':
        return {
          companyName: getValueOrState('org-company-name', state.organization.companyName),
          gstNumber: getValueOrState('org-gst-number', state.organization.gstNumber),
          phone: getValueOrState('org-phone', state.organization.phone),
          address: getValueOrState('org-address', state.organization.address),
          website: getValueOrState('org-website', state.organization.website),
        };
      case 'accounts':
        return {
          googleDeveloperEmail: getValue('googleDeveloperEmail'),
          appleDeveloperEmail: getValue('appleDeveloperEmail'),
        };
      case 'domain':
        return {
          customDomain: getValue('custom-domain'),
          purchasedDomain: state.domain.purchasedDomain,
        };
      default:
        return {};
    }
  }

  async function handleAuthContinue() {
    const session = AuthService.getCurrentUser();
    if (session && !state.auth?.sessionAcknowledged) {
      throw new Error('Select "Continue as current user" or sign out to use a different account.');
    }
    if (state.auth?.sessionAcknowledged && session) {
      nextStep();
      return;
    }

    const mode = state.auth?.mode || 'signup';
    const email = getValue('auth-email');
    const password = getValue('auth-password');
    const rememberSession = Boolean(overlay.querySelector('#auth-remember')?.checked);

    if (!email || !password) {
      throw new Error('Email and password are required.');
    }

    if (mode === 'signin') {
      await AuthService.loginWithEmail(email, password, rememberSession);
      saveState({
        auth: {
          mode: 'signin',
          provider: 'email',
          name: state.auth.name,
          email,
          rememberSession,
          verificationMethod: 'code',
          verified: true,
          sessionAcknowledged: true,
          pendingPassword: '',
        },
      });
      nextStep();
      return;
    }

    const name = getValue('auth-name');
    const confirmPassword = getValue('auth-password-confirm');
    if (!name) {
      throw new Error('Full name is required to create an account.');
    }
    if (password.length < 8) {
      throw new Error('Password must be at least 8 characters.');
    }
    if (password !== confirmPassword) {
      throw new Error('Passwords do not match.');
    }

    await AuthService.signup(email, password, name);

    saveState({
      auth: {
        mode: 'signup',
        provider: 'email',
        name,
        email,
        rememberSession,
        verificationMethod: state.auth.verificationMethod,
        verified: false,
        sessionAcknowledged: false,
        pendingPassword: password,
      },
    });
    nextStep();
  }

  async function handleVerifyContinue() {
    const code = getValue('verify-code');
    if (!code) throw new Error('Enter the verification code from your email.');
    await AuthService.confirmSignup(state.auth.email, code);

    const password = state.auth.pendingPassword;
    if (!password) {
      throw new Error('Your sign-up session expired. Go back and create your account again.');
    }

    await AuthService.loginWithEmail(
      state.auth.email,
      password,
      Boolean(state.auth.rememberSession),
    );

    saveState({
      auth: {
        verified: true,
        sessionAcknowledged: true,
        pendingPassword: '',
      },
    });
    nextStep();
  }

  async function validateDomainSelection() {
    try {
      const values = collectStepValues('domain');
      saveState({
        domain: {
          ...state.domain,
          customDomain: values.customDomain,
          purchasedDomain: values.purchasedDomain,
        },
      });
      if (state.domain.mode === 'free') {
        saveState({
          domain: {
            ...state.domain,
            validation: {
              mode: 'free',
              available: true,
              dnsReady: true,
              sslReady: true,
            },
          },
        });
        render();
        return;
      }
      const domain = state.domain.mode === 'custom' ? values.customDomain : values.purchasedDomain;
      if (!domain) {
        throw new Error('Enter a domain before running validation.');
      }
      notify('Validating domain configuration...', 'info');
      const result = await global.ZapporaDeployAPI.validateDomain({
        domain,
        mode: state.domain.mode,
      });
      saveState({
        domain: {
          ...state.domain,
          customDomain: values.customDomain,
          purchasedDomain: values.purchasedDomain,
          validation: { ...result, mode: state.domain.mode },
        },
      });
      notify(result.available ? 'Domain validation passed.' : 'Domain validation completed with warnings.', result.available ? 'success' : 'warning');
      render();
    } catch (error) {
      notify(error.message, 'error');
    }
  }

  async function handleDeploy() {
    const category = state.workspace?.businessCategory || '';
    const prompt = state.preview?.prompt || '';
    if (isVerticalBlocked(category) || isVerticalBlocked(prompt)) {
      notify(blockedVerticalMessage(category || prompt), 'error');
      return;
    }

    const payload = normalizeDeploymentPayload();
    if (!payload.preview.previewUrl) {
      notify('Preview URL is missing. Go back to preview and deploy again.', 'error');
      return;
    }

    const token = await AuthService.getApiToken();
    if (!token) {
      notify('Your session has expired. Please sign in again.', 'error');
      return;
    }

    const selectedPlan = state.selectedPlan || global.ZapporaBilling?.getSelectedPlan();
    if (!selectedPlan?.planId || !selectedPlan?.amountPaise) {
      notify('No plan selected. Please go back and choose a plan.', 'error');
      return;
    }

    if (!global.ZapporaPaymentAPI) {
      notify('Payment service is unavailable. Please refresh and try again.', 'error');
      return;
    }

    const deployButton = overlay?.querySelector('[data-action="next"]');
    if (deployButton) {
      deployButton.disabled = true;
      deployButton.textContent = 'Opening checkout...';
    }

    try {
      await global.ZapporaPaymentAPI.startCheckout({
        plan: selectedPlan,
        token,
        prefill: {
          name: state.auth.name || state.workspace.businessName,
          email: state.auth.email,
          contact: state.organization.phone,
        },
        notes: {
          workspace: state.workspace.workspaceName,
        },
        onSuccess: async (payment) => {
          saveState({
            billing: {
              ...state.billing,
              paymentMethod: 'Razorpay',
              paymentStatus: 'completed',
              razorpayPaymentId: payment.razorpay_payment_id,
              razorpayOrderId: payment.razorpay_order_id,
              razorpaySignature: payment.razorpay_signature,
              paidAmountPaise: selectedPlan.amountPaise,
              paidPlanId: selectedPlan.planId,
            },
          });
          await beginDeploymentAfterPayment();
        },
        onFailure: (error) => {
          notify(error?.description || error?.message || 'Payment failed. Please try again.', 'error');
        },
        onDismiss: () => {
          notify('Checkout was closed before payment completed.', 'warning');
        },
      });
    } catch (error) {
      if (error.status === 401) {
        notify('Your session has expired. Please sign in again.', 'error');
      } else if (error.status === 404 && /plan/i.test(error.message || '')) {
        notify('Selected plan was not found. Please contact support.', 'error');
      } else {
        notify(error.message || 'Could not start checkout. Please try again.', 'error');
      }
    } finally {
      if (deployButton) {
        deployButton.disabled = false;
        deployButton.textContent = 'Deploy Now';
      }
    }
  }

  async function beginDeploymentAfterPayment() {
    notify('Payment received. Starting deployment...', 'success');
    moveToStep('deployment');
    render();

    try {
      const payload = normalizeDeploymentPayload();

      const trial = await global.ZapporaDeployAPI.startTrial({
        planId: state.selectedPlan.planId,
        planName: state.selectedPlan.planName,
        price: state.selectedPlan.price,
        amountPaise: state.selectedPlan.amountPaise,
        currency: state.selectedPlan.currency || 'INR',
        paymentMethod: 'Razorpay',
        trialDays: state.selectedPlan.trialDays || 14,
        gstNumber: state.organization.gstNumber || state.billing.gstNumber || '',
        coupon: state.billing.coupon || '',
        promoCode: state.billing.promoCode || '',
        invoicePreference: state.billing.invoicePreference || 'gst-ready',
      });

      const workspaceResult = await global.ZapporaDeployAPI.saveOnboarding(payload);
      const deploymentResult = await global.ZapporaDeployAPI.createDeployment({
        ...payload,
        workspace: workspaceResult?.workspace || state.workspace,
        organization: workspaceResult?.organization || state.organization,
        subscription: trial?.subscription || trial?.billing || null,
      });

      const deployment = deploymentResult.deployment;
      const deploymentId = deployment.deploymentId || deployment.id;

      saveState({
        deployment: {
          ...deployment,
          id: deploymentId,
          percent: deployment.percent || 0,
          stages: deployment.stages || [],
          estimatedSecondsRemaining: deployment.estimatedSecondsRemaining || 180,
        },
      });

      notify('');
      render();
      startPolling(deploymentId);
    } catch (error) {
      notify(error.message || 'Deployment could not be started after payment.', 'error');
    }
  }

  function buildDeploymentPayload() {
    return normalizeDeploymentPayload();
  }

  function startPolling(deploymentId) {
    stopPolling();
    deploymentPoll = setInterval(async () => {
      try {
        const result = await global.ZapporaDeployAPI.getDeploymentStatus(deploymentId);
        saveState({ deployment: result.deployment });
        updateDeploymentProgress();
        if (global.ZapporaDeployAPI?.isDeploymentComplete?.(result.deployment.status)) {
          stopPolling();
          finalizeDeployment(result.deployment);
        }
      } catch (error) {
        stopPolling();
        notify(error.message || 'Deployment progress could not be refreshed.', 'error');
      }
    }, 1800);
  }

  function stopPolling() {
    if (deploymentPoll) {
      clearInterval(deploymentPoll);
      deploymentPoll = null;
    }
  }

  function finalizeDeployment(deployment) {
    const dashboardState = {
      app: state.preview,
      workspace: state.workspace,
      organization: state.organization,
      billing: { ...state.billing, ...state.selectedPlan },
      deployment,
      features: state.features,
      platforms: state.platforms,
      developerAccounts: state.developerAccounts,
    };
    try {
      sessionStorage.setItem('zappora_dashboard_state', JSON.stringify(dashboardState));
    } catch {
      /* ignore */
    }
    saveState({
      deployment: {
        ...deployment,
        workspace: deployment.workspace || state.workspace,
        organization: deployment.organization || state.organization,
      },
    });
    moveToStep('success');
    notify('');
    render();
  }

  function nextStep() {
    const visibleSteps = getVisibleSteps();
    currentStepIndex = Math.min(currentStepIndex + 1, visibleSteps.length - 1);
    render();
  }

  function previousStep() {
    currentStepIndex = Math.max(currentStepIndex - 1, 0);
    notify('');
    render();
  }

  function moveToStep(stepId) {
    const visibleSteps = getVisibleSteps();
    const index = visibleSteps.findIndex((item) => item.id === stepId);
    if (index !== -1) {
      currentStepIndex = index;
    }
  }

  function getValue(id) {
    const element = overlay?.querySelector(`#${id}`);
    return element ? element.value.trim() : '';
  }

  function getValueOrState(id, fallback) {
    const fromDom = getValue(id);
    return fromDom || fallback || '';
  }

  function refreshPreviewContext() {
    const latest = global.ZapporaDeployment?.getPreviewContext?.() || {};
    if (!latest || !Object.keys(latest).length) return;
    saveState({ preview: { ...state.preview, ...latest } });
  }

  function normalizeDeploymentPayload() {
    refreshPreviewContext();

    const preview = { ...(state.preview || {}) };
    const workspace = { ...(state.workspace || {}) };
    const organization = { ...(state.organization || {}) };

    const appName = preview.appName
      || workspace.workspaceName
      || localStorage.getItem('zappora_app_name')
      || 'My Workspace';

    const businessName = workspace.businessName
      || preview.businessConfiguration?.businessName
      || appName;

    const previewUrl = preview.previewUrl
      || sessionStorage.getItem('deployment_preview')
      || localStorage.getItem('zappora_preview_url')
      || organization.website
      || '';

    workspace.workspaceName = workspace.workspaceName || appName;
    workspace.businessName = workspace.businessName || businessName;
    organization.companyName = organization.companyName || businessName || appName;

    preview.appName = preview.appName || appName;
    preview.previewUrl = previewUrl;
    preview.prompt = preview.prompt || localStorage.getItem('zappora_app_prompt') || '';

    if (!organization.phone) organization.phone = '0000000000';
    if (!organization.address) organization.address = organization.companyName;

    saveState({ preview, workspace, organization });

    const planId = state.selectedPlan?.planId || 'launch';
    const addonPayload = buildAddonPayload(planId, state.features);

    return {
      preview,
      plan: state.selectedPlan,
      workspace,
      organization,
      platforms: state.platforms,
      features: state.features,
      addons: addonPayload.addons,
      addonMonthlyTotalInr: addonPayload.addonMonthlyTotalInr,
      domain: state.domain,
      billing: state.billing,
      developerAccounts: state.developerAccounts,
    };
  }

  function estimateDeploymentTime() {
    const minutes = state.platforms.includes('ios') ? 4 : state.platforms.includes('android') ? 3 : 2;
    return `~${minutes}m ${state.platforms.includes('android') ? '15s' : '05s'}`;
  }

  function summarizeDeveloperAccounts() {
    const result = [];
    if (state.platforms.includes('android')) {
      result.push(state.developerAccounts.googlePlayConnected ? 'Google Play connected' : 'Google Play pending');
    }
    if (state.platforms.includes('ios')) {
      result.push(state.developerAccounts.appleConnected ? 'Apple Developer connected' : 'Apple Developer pending');
    }
    if (!result.length) result.push('No mobile store accounts required');
    return result;
  }

  function describeDomainChoice() {
    if (state.domain.mode === 'custom') return state.domain.customDomain || 'Custom domain';
    if (state.domain.mode === 'buy') return state.domain.purchasedDomain || 'New domain purchase';
    return `${slugify(state.workspace.workspaceName || state.preview.appName || 'workspace')}.zappora.app`;
  }

  function formatPlatform(value) {
    const labels = { web: 'Web', android: 'Android', ios: 'iOS' };
    return labels[value] || value;
  }

  function platformDescription(value) {
    const descriptions = {
      web: 'CloudFront-hosted website and dashboard experience.',
      android: 'Google Play-ready Android packages and signing workflow.',
      ios: 'Apple build signing and App Store Connect delivery.',
    };
    return descriptions[value] || '';
  }

  function option(value, selectedValue, label) {
    return `<option value="${escapeAttribute(value)}"${selectedValue === value ? ' selected' : ''}>${escapeHtml(label || value)}</option>`;
  }

  function escapeHtml(value) {
    return String(value || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function escapeAttribute(value) {
    return escapeHtml(value).replace(/`/g, '&#96;');
  }

  function truncate(value, maxLength) {
    const stringValue = String(value || '');
    return stringValue.length > maxLength ? `${stringValue.slice(0, maxLength - 1)}...` : stringValue;
  }

  function capitalize(value) {
    const stringValue = String(value || '');
    return stringValue ? stringValue.charAt(0).toUpperCase() + stringValue.slice(1) : '';
  }

  function slugify(value) {
    return String(value || '')
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'workspace';
  }

  function addDays(days) {
    const date = new Date();
    date.setDate(date.getDate() + days);
    return date;
  }

  function formatDate(date) {
    return new Intl.DateTimeFormat('en-IN', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
    }).format(date);
  }

  function formatEta(totalSeconds) {
    const seconds = Math.max(0, Number(totalSeconds) || 0);
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = seconds % 60;
    return `${minutes}m ${String(remainingSeconds).padStart(2, '0')}s`;
  }

  global.ZapporaOnboarding = {
    open,
    close,
  };
})(typeof window !== 'undefined' ? window : globalThis);
