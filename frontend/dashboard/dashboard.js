import { AuthService } from '../components/auth/auth-service.js';
import { requireAuthentication } from '../components/auth/route-guard.js';
import { getAccountLinks, getDeployHref, getPreviewHref, normalizeSection } from '../components/dashboard-paths.js';
import { loadWorkspaceState, refreshDeploymentFromApi, updateWorkspaceSettings } from './workspace-store.js';

const SECTION_META = {
  overview: { eyebrow: 'Dashboard', title: 'Overview' },
  apps: { eyebrow: 'Applications', title: 'My Apps' },
  deployments: { eyebrow: 'Infrastructure', title: 'Deployments' },
  billing: { eyebrow: 'Subscription', title: 'Billing' },
  settings: { eyebrow: 'Workspace', title: 'Settings' },
  support: { eyebrow: 'Help', title: 'Support' },
};

let state = null;
let activeSection = 'overview';
const renderedSections = new Set();
let deploymentPoll = null;

function escapeHtml(value) {
  return String(value || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function formatPlatforms(platforms) {
  const labels = { web: 'Web', android: 'Android', ios: 'iOS', pwa: 'PWA' };
  return (platforms || []).map((item) => labels[item] || item).join(', ') || 'Web';
}

function renderEmptyCard(title, copy, ctaLabel, ctaHref) {
  return `
    <article class="dashboard-card dashboard-card--empty">
      <p class="dashboard-card__eyebrow">Getting started</p>
      <h3>${escapeHtml(title)}</h3>
      <p class="card-copy">${escapeHtml(copy)}</p>
      <a class="btn btn--primary" href="${escapeHtml(ctaHref)}">${escapeHtml(ctaLabel)}</a>
    </article>`;
}

function renderKeyValueCard(title, rows) {
  const items = rows.filter((row) => row.value).map((row) => `
    <div><span>${escapeHtml(row.label)}</span><strong>${escapeHtml(row.value)}</strong></div>
  `).join('');

  return `
    <article class="dashboard-card">
      <p class="dashboard-card__eyebrow">${escapeHtml(title)}</p>
      <div class="dashboard-list">${items || '<p class="card-copy">No data yet.</p>'}</div>
    </article>`;
}

function renderSidebar() {
  const nav = document.getElementById('dashboard-nav');
  const links = getAccountLinks();
  nav.innerHTML = links.map((item) => `
    <a href="${item.href}" data-section-link="${item.id}"${item.id === activeSection ? ' class="is-active" aria-current="page"' : ''}>
      ${escapeHtml(item.label)}
    </a>
  `).join('');

  nav.querySelectorAll('[data-section-link]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      navigateTo(link.dataset.sectionLink, true);
    });
  });

  document.getElementById('sidebar-user-email').textContent = state.user?.email || state.user?.name || '';
}

function navigateTo(section, updateHash = false) {
  activeSection = normalizeSection(section);
  if (updateHash) {
    const nextHash = activeSection === 'overview' ? '' : `#${activeSection}`;
    history.replaceState(null, '', `${window.location.pathname}${nextHash}`);
  }

  document.querySelectorAll('.dashboard-section').forEach((panel) => {
    panel.classList.toggle('is-active', panel.dataset.section === activeSection);
  });

  document.querySelectorAll('[data-section-link]').forEach((link) => {
    const isActive = link.dataset.sectionLink === activeSection;
    link.classList.toggle('is-active', isActive);
    if (isActive) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });

  const meta = SECTION_META[activeSection] || SECTION_META.overview;
  document.getElementById('section-eyebrow').textContent = meta.eyebrow;
  document.getElementById('section-title').textContent = meta.title;
  document.title = `${meta.title} — Zappora Dashboard`;

  if (!renderedSections.has(activeSection)) {
    renderSection(activeSection);
    renderedSections.add(activeSection);
  }

  if (activeSection === 'settings') {
    populateSettingsForm();
  }
}

function renderSection(section) {
  switch (section) {
    case 'overview':
      renderOverview();
      break;
    case 'apps':
      renderApps();
      break;
    case 'deployments':
      renderDeployments();
      break;
    case 'billing':
      renderBilling();
      break;
    default:
      break;
  }
}

function renderOverview() {
  const workspace = state.workspace;
  const billing = state.billing;
  const deployment = state.deployment;

  document.getElementById('overview-badge').textContent = state.hasCompletedOnboarding ? 'Live Workspace' : 'Workspace';
  document.getElementById('overview-workspace-name').textContent = workspace.workspaceName || 'Your Workspace';
  document.getElementById('overview-workspace-copy').textContent = state.isEmpty
    ? 'Deploy your first app to unlock deployments, billing, and live URLs.'
    : 'Your generated app, deployment status, and subscription are synced here.';

  document.getElementById('overview-stats').innerHTML = `
    <div><span>Plan</span><strong>${escapeHtml(billing.planName || 'No plan')}</strong></div>
    <div><span>Deployment</span><strong>${escapeHtml(deployment.status === 'ready' ? 'Ready' : deployment.status || 'Not started')}</strong></div>
    <div><span>Apps</span><strong>${state.apps.length}</strong></div>
    <div><span>Live URL</span><strong>${escapeHtml(deployment.artifacts?.liveUrl || deployment.domain?.liveDomain || deployment.artifacts?.websiteUrl || 'Pending')}</strong></div>
  `;

  document.getElementById('overview-cards').innerHTML = state.isEmpty
    ? renderEmptyCard('Create your first app', 'Start from pricing, complete onboarding, and deploy your generated application.', 'Go to Pricing', getDeployHref())
    : [
        renderKeyValueCard('Workspace', [
          { label: 'Workspace ID', value: workspace.workspaceId },
          { label: 'Business', value: workspace.businessName },
          { label: 'Timezone', value: workspace.timezone },
          { label: 'Currency', value: workspace.currency },
        ]),
        renderKeyValueCard('Latest Deployment', [
          { label: 'Status', value: deployment.status },
          { label: 'Progress', value: deployment.percent ? `${deployment.percent}%` : '' },
          { label: 'Platforms', value: formatPlatforms(state.platforms) },
          { label: 'Domain', value: deployment.domain?.liveDomain },
        ]),
      ].join('');
}

function renderApps() {
  const container = document.getElementById('apps-list');
  if (!state.apps.length) {
    container.innerHTML = renderEmptyCard('No apps yet', 'Generate a preview and deploy it to create your first application.', 'Start Deployment', getDeployHref());
    return;
  }

  container.innerHTML = state.apps.map((app) => `
    <article class="dashboard-card">
      <div class="dashboard-card__header">
        <div>
          <p class="dashboard-card__eyebrow">${app.isPrimary ? 'Primary App' : 'Application'}</p>
          <h3>${escapeHtml(app.appName)}</h3>
        </div>
        <span class="dashboard-chip">${escapeHtml(app.deploymentStatus || app.status || 'draft')}</span>
      </div>
      <p class="card-copy">${escapeHtml(app.prompt || 'Imported from your generated preview.')}</p>
      <div class="dashboard-list">
        <div><span>Template</span><strong>${escapeHtml(app.selectedTemplate || 'Business Starter')}</strong></div>
        <div><span>Preview</span><strong>${escapeHtml(app.previewUrl || 'Not available')}</strong></div>
        <div><span>Live URL</span><strong>${escapeHtml(app.liveUrl || 'Not deployed')}</strong></div>
        <div><span>Workspace</span><strong>${escapeHtml(state.workspace.workspaceName)}</strong></div>
      </div>
      ${app.previewUrl ? `<a class="btn btn--primary" href="${escapeHtml(getPreviewHref())}">Open Preview</a>` : ''}
      ${app.liveUrl ? `<a class="btn btn--ghost" href="${escapeHtml(app.liveUrl)}" target="_blank" rel="noopener noreferrer">Visit Live App</a>` : ''}
      <a class="btn btn--ghost" href="${escapeHtml(getDeployHref())}">Deploy / Upgrade</a>
    </article>
  `).join('');
}

function renderDeployments() {
  const container = document.getElementById('deployments-list');
  if (!state.deployments.length) {
    container.innerHTML = renderEmptyCard('No deployments yet', 'Deployments appear here after you complete onboarding and payment.', 'Deploy Now', getDeployHref());
    return;
  }

  container.innerHTML = state.deployments.map((deployment) => `
    <article class="dashboard-card">
      <div class="dashboard-card__header">
        <div>
          <p class="dashboard-card__eyebrow">Deployment</p>
          <h3>${escapeHtml(deployment.id || 'Deployment')}</h3>
        </div>
        <span class="dashboard-chip">${escapeHtml(deployment.status || 'unknown')}</span>
      </div>
      <div class="dashboard-list">
        <div><span>Progress</span><strong>${deployment.percent ? `${deployment.percent}%` : '—'}</strong></div>
        <div><span>Started</span><strong>${escapeHtml(deployment.startedAt || '—')}</strong></div>
        <div><span>Platforms</span><strong>${escapeHtml(formatPlatforms(deployment.platforms))}</strong></div>
        <div><span>Domain</span><strong>${escapeHtml(deployment.domain?.liveDomain || '—')}</strong></div>
      </div>
      ${(deployment.artifacts?.liveUrl || deployment.artifacts?.websiteUrl) ? `<a class="btn btn--ghost" href="${escapeHtml(deployment.artifacts.liveUrl || deployment.artifacts.websiteUrl)}" target="_blank" rel="noopener noreferrer">Open Website</a>` : ''}
      ${deployment.status && deployment.status !== 'ready' ? `<button type="button" class="btn btn--ghost" data-action="refresh-deployment">Refresh Status</button>` : ''}
    </article>
  `).join('');
}

function renderBilling() {
  const billing = state.billing;
  const priceDisplay = billing.priceLabel
    ? `${billing.priceLabel}${billing.period || '/month'}`
    : billing.price
      ? `₹${billing.price}/month`
      : 'Not selected';

  document.getElementById('billing-panel').innerHTML = `
    <article class="dashboard-card">
      <p class="dashboard-card__eyebrow">Current Plan</p>
      <h3>${escapeHtml(billing.planName || 'No active plan')}</h3>
      <div class="dashboard-list">
        <div><span>Monthly Price</span><strong>${escapeHtml(priceDisplay)}</strong></div>
        <div><span>Plan ID</span><strong>${escapeHtml(billing.planId || '—')}</strong></div>
        <div><span>Payment Method</span><strong>${escapeHtml(billing.paymentMethod || 'Not configured')}</strong></div>
        <div><span>Payment Status</span><strong>${escapeHtml(billing.paymentStatus || (billing.planId ? 'Trial / Pending' : '—'))}</strong></div>
        <div><span>Trial</span><strong>${billing.trialDays || 14}-day trial</strong></div>
        <div><span>Coupon</span><strong>${escapeHtml(billing.coupon || 'No coupon applied')}</strong></div>
      </div>
      <a class="btn btn--primary" href="${escapeHtml(getDeployHref())}">Change Plan</a>
    </article>
    <article class="dashboard-card">
      <p class="dashboard-card__eyebrow">Invoices</p>
      <h3>Billing history</h3>
      <p class="card-copy">Invoices and GST-ready receipts will appear here after your first paid cycle.</p>
    </article>
  `;
}

function populateSettingsForm() {
  const form = document.getElementById('settings-form');
  if (!form || !state) return;
  const workspace = state.workspace;
  const organization = state.organization;

  form.workspaceName.value = workspace.workspaceName || '';
  form.businessName.value = workspace.businessName || '';
  form.country.value = workspace.country || '';
  form.timezone.value = workspace.timezone || '';
  form.currency.value = workspace.currency || '';
  form.language.value = workspace.language || '';
  form.phone.value = organization.phone || '';
  form.address.value = organization.address || '';
}

function invalidateRenderedSections() {
  renderedSections.clear();
}

async function reloadState() {
  state = loadWorkspaceState();
  invalidateRenderedSections();
  renderSidebar();
  navigateTo(activeSection, false);
}

async function refreshDeploymentStatus() {
  const deploymentId = state?.deployment?.id;
  if (!deploymentId) return;
  try {
    await refreshDeploymentFromApi(deploymentId);
    await reloadState();
    if (state.deployment.status === 'ready') {
      stopDeploymentPolling();
    }
  } catch (error) {
    console.warn('[Dashboard] Could not refresh deployment status:', error);
  }
}

function stopDeploymentPolling() {
  if (deploymentPoll) {
    clearInterval(deploymentPoll);
    deploymentPoll = null;
  }
}

function startDeploymentPolling() {
  const deploymentId = state?.deployment?.id;
  if (!deploymentId || state.deployment.status === 'ready') return;
  stopDeploymentPolling();
  deploymentPoll = window.setInterval(() => {
    refreshDeploymentStatus();
  }, 5000);
}

function bindDeploymentActions() {
  document.getElementById('deployments-list')?.addEventListener('click', (event) => {
    const button = event.target.closest('[data-action="refresh-deployment"]');
    if (!button) return;
    event.preventDefault();
    refreshDeploymentStatus();
  });
}

function bindSettingsForm() {
  const form = document.getElementById('settings-form');
  populateSettingsForm();

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const status = document.getElementById('settings-status');
    const payload = {
      workspaceName: form.workspaceName.value.trim(),
      businessName: form.businessName.value.trim(),
      country: form.country.value.trim(),
      timezone: form.timezone.value.trim(),
      currency: form.currency.value.trim(),
      language: form.language.value.trim(),
      phone: form.phone.value.trim(),
      address: form.address.value.trim(),
      website: state.organization.website || '',
      gstNumber: state.organization.gstNumber || '',
    };

    updateWorkspaceSettings(payload);
    status.textContent = 'Settings saved successfully.';
    await reloadState();
    setTimeout(() => { status.textContent = ''; }, 2500);
  });
}

function bindSupportLinks() {
  document.querySelectorAll('.support-list a[href^="#"]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      navigateTo(link.getAttribute('href'), true);
    });
  });
}

function bindLogout() {
  document.getElementById('dashboard-logout').addEventListener('click', () => {
    AuthService.logout();
    window.location.assign('../index.html');
  });
}

function renderAll() {
  renderSidebar();
  const initialSection = normalizeSection(window.location.hash || 'overview');
  renderedSections.clear();
  if (initialSection === 'overview') {
    renderOverview();
    renderedSections.add('overview');
  } else {
    renderSection(initialSection);
    renderedSections.add(initialSection);
  }
  bindSupportLinks();
  navigateTo(initialSection, false);
}

function refreshSupportLinks() {
  const supportLink = document.getElementById('support-email-link');
  if (supportLink && state?.workspace?.workspaceName) {
    const subject = encodeURIComponent(`Zappora Support - ${state.workspace.workspaceName}`);
    supportLink.href = `mailto:support@zappora.co?subject=${subject}`;
  }
}

function init() {
  if (!requireAuthentication()) return;

  if (window.ZapporaDeployAPI?.setAuthTokenProvider) {
    window.ZapporaDeployAPI.setAuthTokenProvider(() => AuthService.getApiToken());
  }

  state = loadWorkspaceState();
  bindSettingsForm();
  bindLogout();
  bindDeploymentActions();
  renderAll();
  refreshSupportLinks();
  startDeploymentPolling();

  window.addEventListener('hashchange', () => {
    navigateTo(window.location.hash, false);
  });

  window.addEventListener('beforeunload', () => stopDeploymentPolling());
}

init();
