(function () {
  'use strict';

  function readState() {
    try {
      const raw = sessionStorage.getItem('zappora_dashboard_state');
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function text(id, value) {
    const element = document.getElementById(id);
    if (element && value) {
      element.textContent = value;
    }
  }

  function link(id, href, label) {
    const element = document.getElementById(id);
    if (!element || !href) return;
    element.href = href;
    if (label) {
      element.textContent = label;
    }
  }

  function renderList(id, rows) {
    const element = document.getElementById(id);
    if (!element) return;
    element.innerHTML = rows
      .filter((row) => row && row.value)
      .map((row) => `<div><span>${escapeHtml(row.label)}</span><strong>${escapeHtml(row.value)}</strong></div>`)
      .join('');
  }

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
    return (platforms || []).map((item) => labels[item] || item).join(', ');
  }

  function init() {
    const state = readState();
    if (!state) return;

    const workspace = state.workspace || {};
    const app = state.app || {};
    const billing = state.billing || {};
    const deployment = state.deployment || {};
    const domain = deployment.domain || {};

    text('dashboard-workspace-title', workspace.workspaceName || 'Zappora Workspace');
    text('dashboard-app-title', app.appName || 'Generated App');
    text('dashboard-app-copy', app.prompt || 'Your generated preview is now managed from this workspace.');
    text('dashboard-plan', billing.planName || 'Active Trial');
    text('dashboard-status', deployment.status === 'ready' ? 'Ready' : 'Deploying');
    text('dashboard-domain', domain.liveDomain || 'workspace.zappora.app');
    text('dashboard-deploy-badge', deployment.status === 'ready' ? 'Ready' : 'Deploying');
    text('dashboard-public-key', `zp_pk_live_${(deployment.id || 'workspace').slice(-8)}`);
    text('dashboard-secret-key', `zp_sk_live_${(workspace.workspaceId || 'workspace').slice(-8)}`);
    link('dashboard-live-link', deployment.artifacts?.websiteUrl, 'Visit Live Website');

    renderList('dashboard-deployment-list', [
      { label: 'Deployment ID', value: deployment.id },
      { label: 'Workspace ID', value: workspace.workspaceId },
      { label: 'Tenant ID', value: workspace.tenantId },
      { label: 'Platforms', value: formatPlatforms(state.platforms) },
    ]);

    renderList('dashboard-billing-list', [
      { label: 'Plan', value: billing.planName },
      { label: 'Payment Method', value: billing.paymentMethod },
      { label: 'Coupon', value: billing.coupon || 'No coupon applied' },
      { label: 'Trial Status', value: '14-day free trial active' },
    ]);

    renderList('dashboard-domain-list', [
      { label: 'Primary Domain', value: domain.liveDomain },
      { label: 'API URL', value: domain.apiUrl },
      { label: 'SSL', value: 'Managed certificate active' },
      { label: 'CDN', value: 'CloudFront accelerated' },
    ]);

    renderList('dashboard-users-list', [
      { label: 'Owner', value: state.organization?.companyName || workspace.businessName },
      { label: 'Workspace Language', value: workspace.language },
      { label: 'Timezone', value: workspace.timezone },
      { label: 'Roles Enabled', value: state.features?.includes('Role Management') ? 'RBAC enabled' : 'Owner-only access' },
    ]);

    renderList('dashboard-settings-list', [
      { label: 'Country', value: workspace.country },
      { label: 'Currency', value: workspace.currency },
      { label: 'Feature Modules', value: (state.features || []).join(', ') },
      { label: 'Preview URL', value: app.previewUrl || 'Imported from preview workspace' },
    ]);
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
