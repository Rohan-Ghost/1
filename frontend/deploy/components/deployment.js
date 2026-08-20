/**
 * Zappora Deployment Banner — carries preview and generated app context into onboarding.
 */
(function (global) {
  'use strict';

  const PREVIEW_KEY = 'deployment_preview';
  const CONTEXT_KEY = 'zappora_deployment_context';

  function safeJsonParse(raw) {
    try {
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function readStorage(key) {
    try {
      return sessionStorage.getItem(key) || localStorage.getItem(key) || null;
    } catch {
      return null;
    }
  }

  function getPreviewUrl() {
    return readStorage(PREVIEW_KEY);
  }

  function getPreviewContext() {
    const storedContext = safeJsonParse(readStorage(CONTEXT_KEY));
    const previewUrl = getPreviewUrl();
    const appName = readStorage('zappora_app_name');
    const prompt = readStorage('zappora_app_prompt');
    const color = readStorage('zappora_app_color');
    const jobId = readStorage('zappora_job_id');
    const businessConfig = safeJsonParse(readStorage('zappora_business_config'));
    const generatedCode = safeJsonParse(readStorage('zappora_generated_code'));
    const generatedAssets = safeJsonParse(readStorage('zappora_generated_assets'));
    const deploymentSettings = safeJsonParse(readStorage('zappora_deployment_settings'));
    const selectedTemplate = readStorage('zappora_selected_template');

    const derived = {
      previewUrl,
      appName: appName || 'Generated App',
      prompt: prompt || '',
      color: color || '#8a3293',
      jobId: jobId || '',
      previewCapturedAt: new Date().toISOString(),
      selectedTemplate: storedContext?.selectedTemplate || selectedTemplate || inferTemplate(prompt),
      previewRuntime: storedContext?.previewRuntime || safeJsonParse(readStorage('zappora_preview_runtime_state')),
      businessConfiguration: storedContext?.businessConfiguration || businessConfig || inferBusinessConfiguration(prompt, appName),
      generatedCode: storedContext?.generatedCode || generatedCode || {
        source: 'preview-pipeline',
        status: jobId ? 'generated' : 'pending',
      },
      assets: storedContext?.assets || generatedAssets || collectAssets(),
      deploymentSettings: storedContext?.deploymentSettings || deploymentSettings || {
        region: 'us-east-1',
        environment: 'production',
        amplifyAppId: 'd20kfrefzf4l9a',
      },
    };

    return storedContext ? mergeContexts(derived, storedContext) : derived;
  }

  function mergeContexts(base, override) {
    return {
      ...base,
      ...override,
      businessConfiguration: {
        ...(base.businessConfiguration || {}),
        ...(override.businessConfiguration || {}),
      },
      generatedCode: {
        ...(base.generatedCode || {}),
        ...(override.generatedCode || {}),
      },
      deploymentSettings: {
        ...(base.deploymentSettings || {}),
        ...(override.deploymentSettings || {}),
      },
      assets: Array.isArray(override.assets) ? override.assets.slice() : (base.assets || []).slice(),
    };
  }

  function persistPreviewContext(context) {
    try {
      sessionStorage.setItem(CONTEXT_KEY, JSON.stringify(context));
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

  function collectAssets() {
    const previewUrl = getPreviewUrl();
    const assets = [];
    if (previewUrl) {
      assets.push({ type: 'preview', url: previewUrl, title: 'Live Preview' });
    }
    return assets;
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
    const context = persistPreviewContext(getPreviewContext());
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
    persistPreviewContext,
    clearPreviewUrl,
    mount,
  };
})(typeof window !== 'undefined' ? window : globalThis);
