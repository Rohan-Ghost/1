/**
 * Zappora Deployment Banner — shows preview context when arriving from workspace.
 */
(function (global) {
  'use strict';

  const PREVIEW_KEY = 'deployment_preview';

  function getPreviewUrl() {
    try {
      return sessionStorage.getItem(PREVIEW_KEY) || null;
    } catch {
      return null;
    }
  }

  function clearPreviewUrl() {
    try {
      sessionStorage.removeItem(PREVIEW_KEY);
    } catch { /* ignore */ }
  }

  function renderBanner() {
    const previewUrl = getPreviewUrl();
    if (!previewUrl) return null;

    const banner = document.createElement('div');
    banner.className = 'deploy-banner';
    banner.setAttribute('role', 'status');
    banner.innerHTML = `
      <div class="container deploy-banner__inner">
        <div class="deploy-banner__text">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 00-2.91-.09z"/>
            <path d="M12 15l-3-3a22 22 0 012-3.95A12.88 12.88 0 0122 2c0 2.72-.78 7.5-6 11a22.35 22.35 0 01-4 2z"/>
          </svg>
          <span>Ready to deploy your app — choose a plan to go live</span>
        </div>
        <span class="deploy-banner__preview" title="${previewUrl}">${truncateUrl(previewUrl)}</span>
      </div>`;

    return banner;
  }

  function truncateUrl(url) {
    if (!url) return '';
    try {
      const parsed = new URL(url);
      const path = parsed.pathname + parsed.search;
      const display = parsed.hostname + path;
      return display.length > 48 ? display.slice(0, 45) + '…' : display;
    } catch {
      return url.length > 48 ? url.slice(0, 45) + '…' : url;
    }
  }

  function mount(beforeElement) {
    const banner = renderBanner();
    if (!banner || !beforeElement) return;

    beforeElement.parentNode.insertBefore(banner, beforeElement);
  }

  global.ZapporaDeployment = {
    getPreviewUrl,
    clearPreviewUrl,
    mount,
  };
})(typeof window !== 'undefined' ? window : globalThis);
