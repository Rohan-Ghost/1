import { AuthService } from '../components/auth/auth-service.js';

const DASHBOARD_KEY = 'zappora_dashboard_state';
const ONBOARDING_KEY = 'zappora_onboarding_runtime';
const ONBOARDING_API_KEY = 'zappora_onboarding_state';
const BILLING_KEY = 'zappora_billing';

function safeRead(storage, key) {
  try {
    const raw = storage.getItem(key);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

function safeWrite(storage, key, value) {
  try {
    storage.setItem(key, JSON.stringify(value));
  } catch {
    /* ignore quota issues */
  }
}

function buildDefaultWorkspace(user) {
  const email = user?.email || '';
  const name = user?.name || email.split('@')[0] || 'Workspace';
  return {
    workspaceId: '',
    tenantId: '',
    workspaceName: `${name}'s Workspace`,
    businessName: name,
    businessCategory: 'General',
    country: 'India',
    timezone: 'Asia/Kolkata',
    currency: 'INR',
    language: 'English',
  };
}

function buildAppFromPreview(preview = {}) {
  return {
    appId: preview.appId || '',
    appName: preview.appName || 'My App',
    prompt: preview.prompt || '',
    previewUrl: preview.previewUrl || '',
    selectedTemplate: preview.selectedTemplate || 'Business Starter',
    status: preview.previewUrl ? 'preview' : 'draft',
  };
}

function normalizeDeployment(item = {}) {
  return {
    id: item.id || item.deploymentId || '',
    status: item.status || 'unknown',
    percent: item.percent || item.percentComplete || 0,
    startedAt: item.startedAt || item.createdAt || '',
    platforms: item.platforms || [],
    domain: item.domain || {},
    workspace: item.workspace || {},
    artifacts: item.artifacts || {},
  };
}

export function loadWorkspaceState() {
  const user = AuthService.getCurrentUser();
  const dashboardState = safeRead(sessionStorage, DASHBOARD_KEY);
  const onboardingRuntime = safeRead(sessionStorage, ONBOARDING_KEY);
  const onboardingSaved = safeRead(sessionStorage, ONBOARDING_API_KEY);
  const billingSelection = safeRead(sessionStorage, BILLING_KEY);
  const onboarding = onboardingRuntime || onboardingSaved || {};
  const deployments = dashboardState?.deployment
    ? [normalizeDeployment(dashboardState.deployment)]
    : onboarding.deployment?.id || onboarding.deployment?.deploymentId
      ? [normalizeDeployment(onboarding.deployment)]
      : [];
  const workspace = {
    ...buildDefaultWorkspace(user),
    ...(dashboardState?.workspace || {}),
    ...(onboarding.workspace || {}),
  };

  const app = buildAppFromPreview({
    ...(dashboardState?.app || {}),
    ...(onboarding.preview || {}),
  });

  const billing = {
    planName: billingSelection?.planName || dashboardState?.billing?.planName || 'No active plan',
    planId: billingSelection?.planId || dashboardState?.billing?.planId || '',
    price: billingSelection?.price || dashboardState?.billing?.price || null,
    priceLabel: billingSelection?.priceLabel || dashboardState?.billing?.priceLabel || '',
    period: billingSelection?.period || dashboardState?.billing?.period || '/month',
    currency: billingSelection?.currency || dashboardState?.billing?.currency || 'INR',
    paymentMethod: dashboardState?.billing?.paymentMethod || onboarding.billing?.paymentMethod || '',
    paymentStatus: dashboardState?.billing?.paymentStatus || '',
    trialDays: billingSelection?.trialDays || dashboardState?.billing?.trialDays || 14,
    coupon: dashboardState?.billing?.coupon || onboarding.billing?.coupon || '',
    promoCode: dashboardState?.billing?.promoCode || onboarding.billing?.promoCode || '',
  };

  const organization = {
    companyName: workspace.businessName,
    phone: '',
    address: '',
    website: '',
    gstNumber: '',
    ...(dashboardState?.organization || {}),
    ...(onboarding.organization || {}),
  };

  const latestDeployment = normalizeDeployment(
    dashboardState?.deployment
    || onboarding.deployment
    || deployments[deployments.length - 1]
    || null
  );

  const allDeployments = deployments.length
    ? deployments.map(normalizeDeployment)
    : latestDeployment.id ? [latestDeployment] : [];

  const apps = [];
  if (app.appName || app.previewUrl) {
    apps.push({
      ...app,
      isPrimary: true,
      workspaceId: workspace.workspaceId,
      deploymentStatus: latestDeployment.status,
      liveUrl: latestDeployment.artifacts?.liveUrl || latestDeployment.domain?.liveDomain || latestDeployment.artifacts?.websiteUrl || app.previewUrl || '',
    });
  }

  return {
    user,
    workspace,
    organization,
    app,
    apps,
    billing,
    deployment: latestDeployment,
    deployments: allDeployments,
    features: dashboardState?.features || onboarding.features || [],
    platforms: dashboardState?.platforms || onboarding.platforms || [],
    developerAccounts: dashboardState?.developerAccounts || onboarding.developerAccounts || {},
    hasCompletedOnboarding: Boolean(dashboardState?.deployment?.status === 'ready' || latestDeployment.status === 'ready'),
    isEmpty: apps.length === 0 && allDeployments.length === 0,
  };
}

export function saveWorkspaceState(patch) {
  const current = safeRead(sessionStorage, DASHBOARD_KEY) || {};
  const next = {
    ...current,
    ...patch,
    workspace: { ...(current.workspace || {}), ...(patch.workspace || {}) },
    billing: { ...(current.billing || {}), ...(patch.billing || {}) },
    organization: { ...(current.organization || {}), ...(patch.organization || {}) },
    deployment: { ...(current.deployment || {}), ...(patch.deployment || {}) },
    app: { ...(current.app || {}), ...(patch.app || {}) },
  };
  safeWrite(sessionStorage, DASHBOARD_KEY, next);
  return next;
}

export function updateWorkspaceSettings(settings) {
  return saveWorkspaceState({
    workspace: settings,
    organization: {
      companyName: settings.businessName,
      phone: settings.phone,
      address: settings.address,
      website: settings.website,
      gstNumber: settings.gstNumber,
    },
  });
}
