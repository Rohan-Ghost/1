/**
 * Zappora Deployment Banner — carries preview and generated app context into onboarding.
 */
(function (global) {
  'use strict';

  const PREVIEW_KEY = 'deployment_preview';
  const CONTEXT_KEY = 'zappora_deployment_context';

  const LIVE_KEYS = {
    previewUrl: ['zappora_preview_url', PREVIEW_KEY],
    appName: ['zappora_app_name'],
    prompt: ['zappora_app_prompt'],
    color: ['zappora_app_color'],
    jobId: ['zappora_job_id'],
    selectedTemplate: ['zappora_selected_template'],
  };

  function safeJsonParse(raw) {
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function readFromStorage(storage, key) {
    try {
      return storage.getItem(key);
    } catch {
      return null;
    }
  }

  /** Prefer the freshest non-empty value across session + local storage. */
  function readLiveValue(keys) {
    const values = [];
    for (const key of keys) {
      const local = readFromStorage(localStorage, key);
      const session = readFromStorage(sessionStorage, key);
      if (local) values.push(local);
      if (session && session !== local) values.push(session);
    }
    return values[0] || '';
  }

  function syncPreviewKeys() {
    const previewUrl = readLiveValue(LIVE_KEYS.previewUrl);
    if (!previewUrl) return;
    try {
      sessionStorage.setItem(PREVIEW_KEY, previewUrl);
      localStorage.setItem('zappora_preview_url', previewUrl);
    } catch {
      /* ignore */
    }
  }

  function getPreviewUrl() {
    syncPreviewKeys();
    return readLiveValue(LIVE_KEYS.previewUrl);
  }

  function inferTemplate(prompt) {
    const lower = String(prompt || '').toLowerCase();
    if (lower.includes('restaurant') || lower.includes('food')) return 'Restaurant Growth';
    if (lower.includes('gym') || lower.includes('fitness')) return 'Fitness Booking';
    if (lower.includes('salon') || lower.includes('spa')) return 'Salon Commerce';
    if (lower.includes('clinic') || lower.includes('health')) return 'Healthcare Experience';
    return 'Business Starter';
  }

  function inferBusinessConfiguration(prompt, appName) {
    const lower = String(prompt || '').toLowerCase();
    let category = 'Business Services';
    if (lower.includes('restaurant') || lower.includes('food')) category = 'Food & Beverage';
    if (lower.includes('salon') || lower.includes('spa')) category = 'Beauty & Wellness';
    if (lower.includes('clinic') || lower.includes('health')) category = 'Healthcare';
    if (lower.includes('gym') || lower.includes('fitness')) category = 'Fitness';
    if (lower.includes('retail') || lower.includes('store')) category = 'Retail';

    return {
      businessName: appName || 'My Business',
      businessCategory: category,
      market: 'SMB',
    };
  }

  function collectAssets(previewUrl) {
    const assets = [];
    if (previewUrl) {
      assets.push({ type: 'preview', url: previewUrl, title: 'Live Preview' });
    }
    return assets;
  }

  function buildFreshPreviewContext() {
    syncPreviewKeys();

    const previewUrl = getPreviewUrl();
    const appName = readLiveValue(LIVE_KEYS.appName) || 'Generated App';
    const prompt = readLiveValue(LIVE_KEYS.prompt);
    const color = readLiveValue(LIVE_KEYS.color) || '#8a3293';
    const jobId = readLiveValue(LIVE_KEYS.jobId);
    const selectedTemplate = readLiveValue(LIVE_KEYS.selectedTemplate) || inferTemplate(prompt);
    const businessConfig = safeJsonParse(readLiveValue(['zappora_business_config'])) || inferBusinessConfiguration(prompt, appName);
    const generatedCode = safeJsonParse(readLiveValue(['zappora_generated_code']));
    const generatedAssets = safeJsonParse(readLiveValue(['zappora_generated_assets']));
    const deploymentSettings = safeJsonParse(readLiveValue(['zappora_deployment_settings']));
    const storedContext = safeJsonParse(readLiveValue([CONTEXT_KEY]));

    return {
      previewUrl,
      appName,
      prompt,
      color,
      jobId,
      previewCapturedAt: storedContext?.previewCapturedAt || (previewUrl ? new Date().toISOString() : ''),
      selectedTemplate,
      previewRuntime: storedContext?.previewRuntime || safeJsonParse(readLiveValue(['zappora_preview_runtime_state'])),
      businessConfiguration: {
        ...inferBusinessConfiguration(prompt, appName),
        ...(storedContext?.businessConfiguration || {}),
        ...businessConfig,
        businessName: appName || businessConfig.businessName || storedContext?.businessConfiguration?.businessName,
      },
      generatedCode: generatedCode || storedContext?.generatedCode || {
        source: 'preview-pipeline',
        status: jobId || previewUrl ? 'generated' : 'pending',
      },
      assets: Array.isArray(generatedAssets) ? generatedAssets : (storedContext?.assets || collectAssets(previewUrl)),
      deploymentSettings: deploymentSettings || storedContext?.deploymentSettings || {
        region: 'us-east-1',
        environment: 'production',
        amplifyAppId: 'd20kfrefzf4l9a',
      },
    };
  }

  function getPreviewContext() {
    return buildFreshPreviewContext();
  }

  function getFreshPreviewContext() {
    return buildFreshPreviewContext();
  }

  function persistPreviewContext(context) {
    try {
      sessionStorage.setItem(CONTEXT_KEY, JSON.stringify(context));
      if (context.previewUrl) {
        sessionStorage.setItem(PREVIEW_KEY, context.previewUrl);
        localStorage.setItem('zappora_preview_url', context.previewUrl);
      }
      if (context.appName) {
        localStorage.setItem('zappora_app_name', context.appName);
        sessionStorage.setItem('zappora_app_name', context.appName);
      }
      if (context.prompt) {
        localStorage.setItem('zappora_app_prompt', context.prompt);
        sessionStorage.setItem('zappora_app_prompt', context.prompt);
      }
      if (context.selectedTemplate) {
        localStorage.setItem('zappora_selected_template', context.selectedTemplate);
      }
    } catch {
      /* ignore quota */
    }
    return context;
  }

  function clearPreviewUrl() {
    try {
      sessionStorage.removeItem(PREVIEW_KEY);
      sessionStorage.removeItem(CONTEXT_KEY);
    } catch {
      /* ignore */
    }
  }

  function renderPreviewMeta(context) {
    const chips = [
      context.businessConfiguration?.businessCategory,
      context.selectedTemplate,
      context.generatedCode?.status === 'generated' ? 'Generated Code Ready' : '',
    ]
      .filter(Boolean)
      .map((item) => `<span class="deploy-banner__chip">${item}</span>`)
      .join('');

    return `
      <div class="deploy-banner__meta">
        <div>
          <p class="deploy-banner__label">Preview to Production</p>
          <p class="deploy-banner__title">${context.appName}</p>
        </div>
        <div class="deploy-banner__chips">${chips}</div>
      </div>`;
  }

  function renderBanner() {
    const context = persistPreviewContext(getFreshPreviewContext());
    if (!context.previewUrl) return null;

    const banner = document.createElement('div');
    banner.className = 'deploy-banner';
    banner.setAttribute('role', 'status');
    banner.innerHTML = `
      <div class="container deploy-banner__inner">
        <div class="deploy-banner__summary">
          <div class="deploy-banner__text">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
              <path d="M4.5 16.5c-1.5 1.26-2 5-2 5s3.74-.5 5-2c.71-.84.7-2.13-.09-2.91a2.18 2.18 0 00-2.91-.09z"/>
              <path d="M12 15l-3-3a22 22 0 012-3.95A12.88 12.88 0 0122 2c0 2.72 0 7.5-6 11a22.35 22.35 0 01-4 2z"/>
            </svg>
            <span>Your generated app is ready to become the first app in its new workspace.</span>
          </div>
          ${renderPreviewMeta(context)}
        </div>
        <div class="deploy-banner__links">
          <span class="deploy-banner__preview" title="${context.previewUrl}">${truncateUrl(context.previewUrl)}</span>
          <a href="${context.previewUrl}" class="btn btn--outline btn--sm" target="_blank" rel="noopener noreferrer">Open Preview</a>
        </div>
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
    getPreviewContext,
    getFreshPreviewContext,
    persistPreviewContext,
    clearPreviewUrl,
    mount,
  };
})(typeof window !== 'undefined' ? window : globalThis);
