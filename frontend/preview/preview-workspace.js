/**
 * Zappora Preview Workspace — production builder UX + reliable iframe loading.
 */
(function initPreviewWorkspace(global) {
  'use strict';

  const PREVIEW_PROXY_FALLBACK = 'https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/api/v1/preview/proxy';
  const LEGACY_STATUS_FALLBACK = 'https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/api/v1/preview/status';

  function apiStatusBase() {
    return global.ZapporaAWSConfig?.getUnifiedPreviewStatusUrl?.()
      || global.ZapporaAWSConfig?.getPreviewStatusUrl?.()
      || 'https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/api/v1/preview/status';
  }

  function legacyStatusBase() {
    return global.ZapporaAWSConfig?.getPreviewStatusUrl?.() || LEGACY_STATUS_FALLBACK;
  }

  const MAX_POLL_ATTEMPTS = 60;
  const POLL_INTERVAL_MS = 5000;

  const Session = () => global.ZapporaPreviewSession;

  function storageGet(key) {
    if (Session()?.getKey) return Session().getKey(key);
    const ss = sessionStorage.getItem(key);
    if (ss !== null) return ss;
    const ls = localStorage.getItem(key);
    if (ls !== null) {
      sessionStorage.setItem(key, ls);
      localStorage.removeItem(key);
    }
    return ls;
  }

  function storageSet(key, value) {
    if (Session()?.setKey) {
      Session().setKey(key, value);
      return;
    }
    sessionStorage.setItem(key, value);
    localStorage.removeItem(key);
  }

  function storageRemove(key) {
    if (Session()?.clearKey) {
      Session().clearKey(key);
      return;
    }
    sessionStorage.removeItem(key);
    localStorage.removeItem(key);
  }

  function getPreviewJobId() {
    const session = Session()?.readPreviewSession?.();
    if (session?.jobId) return session.jobId;
    for (const key of ['zappora_preview_job_id', 'zappora_job_id']) {
      const ss = sessionStorage.getItem(key);
      const ls = localStorage.getItem(key);
      if (ls) return ls;
      if (ss) return ss;
    }
    return '';
  }

  function rememberPreviewJobId(jobId) {
    if (!jobId) return;
    if (Session()?.setJobId) {
      const current = Session().readPreviewSession();
      if (current.jobId && current.jobId !== jobId) {
        Session().clearKey('zappora_preview_url');
      }
      Session().setKey('zappora_job_id', jobId);
      Session().setKey('zappora_preview_job_id', jobId);
      Session().setKey('zappora_preview_session_id', jobId);
      return;
    }
    storageSet('zappora_preview_job_id', jobId);
    storageSet('zappora_job_id', jobId);
  }

  const BUILDER_STEPS = [
    { id: 'NormalizeInput', label: 'Reading your idea', hint: 'We capture your business name and what you want to build.' },
    { id: 'InitializeJob', label: 'Preparing your workspace', hint: 'Setting up a private space just for your app.' },
    { id: 'GovernanceCheck', label: 'Quick quality check', hint: 'Making sure everything is safe and ready.' },
    { id: 'BusinessDetector', label: 'Understanding your business', hint: 'Picking the right style for your industry.' },
    { id: 'PreviewGenerator', label: 'Designing your website', hint: 'AI is writing pages, colors, and content.' },
    { id: 'DeployPreview', label: 'Publishing your preview', hint: 'Putting your app online so you can explore it.' },
  ];

  const BUILDER_TIPS = [
    'You can switch between phone, tablet, and desktop views once your preview is ready.',
    'Use “Make it live” when you are happy — we handle hosting and payments.',
    'Your preview includes a working demo login and dashboard.',
    'Most apps are ready in about one to two minutes.',
    'You can edit plans and bookings inside the preview before going live.',
  ];

  let activePollInterval = null;
  let pollInFlight = false;
  let lastOriginalPreviewUrl = '';
  let previewWidthFrame = 0;
  let previewLoadGeneration = 0;
  let tipRotateTimer = null;
  let tipIndex = 0;

  function showToast(message) {
    let toast = document.getElementById('zp-toast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'zp-toast';
      toast.className = 'zp-toast';
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.classList.add('is-visible');
    clearTimeout(showToast._timer);
    showToast._timer = setTimeout(() => toast.classList.remove('is-visible'), 2600);
  }

  function setStatus(mode) {
    const badge = document.getElementById('preview-status');
    const pill = document.getElementById('preview-status-pill') || document.querySelector('.ide-live-pill');
    if (!badge) return;

    const labels = {
      building: 'BUILDING',
      live: 'READY',
      loading: 'OPENING',
      failed: 'ISSUE',
      idle: '—',
    };
    badge.textContent = labels[mode] || mode;
    badge.style.color = {
      building: '#f59e0b',
      live: '#22c55e',
      loading: '#818cf8',
      failed: '#ef4444',
      idle: '#8b949e',
    }[mode] || '#8b949e';

    if (pill) {
      pill.classList.remove('is-building', 'is-failed', 'is-loading');
      if (mode === 'building') pill.classList.add('is-building');
      if (mode === 'failed') pill.classList.add('is-failed');
      if (mode === 'loading') pill.classList.add('is-loading');
    }
  }

  function setBuilderLoader(visible, options = {}) {
    const loader = document.getElementById('builder-loader');
    if (!loader) return;

    loader.classList.toggle('is-visible', visible);
    loader.style.display = visible ? 'flex' : 'none';

    if (!visible) {
      if (tipRotateTimer) clearInterval(tipRotateTimer);
      tipRotateTimer = null;
      return;
    }

    const {
      stageId = '',
      stageLabel = '',
      progress = 0,
      attempts = 0,
      maxAttempts = MAX_POLL_ATTEMPTS,
    } = options;

    const titleEl = document.getElementById('builder-title');
    const subEl = document.getElementById('builder-subtitle');
    const barEl = document.getElementById('builder-progress-bar');
    const etaEl = document.getElementById('builder-eta');
    const stepsEl = document.getElementById('builder-steps');

    if (titleEl) titleEl.textContent = stageLabel || 'Creating your app';
    if (subEl) subEl.textContent = 'Hang tight — we are building something unique for you.';
    const pct = Math.min(100, Math.max(4, progress));
    if (barEl) {
      barEl.style.width = `${pct}%`;
      barEl.parentElement?.setAttribute('aria-valuenow', String(Math.round(pct)));
    }
    if (etaEl) etaEl.textContent = `Step ${Math.min(attempts, maxAttempts)} of ${maxAttempts} · Usually 1–2 min`;

    if (stepsEl) {
      const activeIndex = BUILDER_STEPS.findIndex((s) => s.id === stageId);
      stepsEl.innerHTML = BUILDER_STEPS.map((step, index) => {
        let state = '';
        if (activeIndex >= 0) {
          if (index < activeIndex) state = 'is-done';
          else if (index === activeIndex) state = 'is-active';
        } else if (index === 0 && !stageId) {
          state = 'is-active';
        }
        const icon = state === 'is-done' ? '✓' : String(index + 1);
        return `
          <li class="builder-step ${state}" data-step="${step.id}">
            <span class="builder-step__icon">${icon}</span>
            <div>
              <p class="builder-step__label">${step.label}</p>
              <p class="builder-step__hint">${step.hint}</p>
            </div>
          </li>`;
      }).join('');
    }

    if (!tipRotateTimer) {
      const tipEl = document.getElementById('builder-tip');
      const rotate = () => {
        if (!tipEl) return;
        tipEl.textContent = BUILDER_TIPS[tipIndex % BUILDER_TIPS.length];
        tipIndex += 1;
      };
      rotate();
      tipRotateTimer = setInterval(rotate, 5000);
    }
  }

  function setOpeningLoader(visible, message = 'Opening your preview…', sub = 'Almost there') {
    const loader = document.getElementById('opening-loader');
    if (!loader) return;
    loader.classList.toggle('is-visible', visible);
    loader.style.display = visible ? 'flex' : 'none';
    const text = document.getElementById('opening-loader-text');
    const subEl = document.getElementById('opening-loader-sub');
    if (text && message) text.textContent = message;
    if (subEl && sub) subEl.textContent = sub;
  }

  function setStatePanel(id, visible, message = '') {
    const panel = document.getElementById(id);
    if (!panel) return;
    panel.classList.toggle('is-visible', visible);
    panel.style.display = visible ? 'flex' : 'none';
    if (message) {
      const copy = panel.querySelector('[data-state-copy]');
      if (copy) copy.textContent = message;
    }
  }

  function showNoContext() {
    setBuilderLoader(false);
    setOpeningLoader(false);
    setStatePanel('no-context-screen', true);
    setStatus('idle');
  }

  function setIframeError(visible, message = '') {
    setStatePanel('iframe-error', visible, message);
    if (visible) setStatus('failed');
  }

  function revealPreviewFrame(iframe) {
    if (!iframe) return;
    setBuilderLoader(false);
    setOpeningLoader(false);
    iframe.classList.remove('opacity-0');
    setStatus('live');
  }

  function hidePreviewFrame(iframe) {
    if (!iframe) return;
    iframe.classList.add('opacity-0');
  }

  function inferPreviewCategory(prompt) {
    const lower = String(prompt || '').toLowerCase();
    if (lower.includes('salon') || lower.includes('spa') || lower.includes('beauty')) return 'Beauty & Wellness';
    if (lower.includes('hvac') || lower.includes('labour') || lower.includes('technician')) return 'Field Services';
    if (lower.includes('restaurant') || lower.includes('food')) return 'Food & Beverage';
    if (lower.includes('gym') || lower.includes('fitness')) return 'Fitness';
    return 'Business Services';
  }

  function buildProxiedPreviewUrl(previewUrl) {
    if (!previewUrl || String(previewUrl).includes('/api/v1/preview/proxy')) return previewUrl;
    const proxyBase = global.ZapporaAWSConfig?.getPreviewProxyUrl?.() || PREVIEW_PROXY_FALLBACK;
    const appName = storageGet('zappora_app_name') || '';
    const prompt = storageGet('zappora_app_prompt') || '';
    const params = new URLSearchParams({
      url: previewUrl,
      appName,
      prompt,
      color: storageGet('zappora_app_color') || '#8a3293',
      jobId: getPreviewJobId() || '',
      category: inferPreviewCategory(prompt),
      t: String(Date.now()),
    });
    return `${proxyBase}?${params.toString()}`;
  }

  function initPreviewChrome(previewUrl) {
    const goLiveBar = document.getElementById('preview-go-live-bar');
    const goLiveTitle = document.getElementById('preview-go-live-title');
    const appName = storageGet('zappora_app_name') || 'Your app';
    if (goLiveTitle) goLiveTitle.textContent = `${appName} is ready — make it live with Zappora`;
    if (goLiveBar) goLiveBar.hidden = false;
    if (previewUrl) lastOriginalPreviewUrl = previewUrl;
  }

  async function fetchJobStatus(jobId) {
    const parsePayload = (data) => (data?.body && typeof data.body === 'string' ? JSON.parse(data.body) : data);
    let primaryData = { status: 'pending' };

    try {
      const primary = await fetch(`${apiStatusBase()}?jobId=${encodeURIComponent(jobId)}`);
      if (primary.ok) {
        primaryData = parsePayload(await primary.json());
        if (primaryData?.previewUrl || ['completed', 'failed', 'error'].includes(String(primaryData?.status || '').toLowerCase())) {
          return primaryData;
        }
      }
    } catch (err) {
      console.warn('[ZapporaPreview] Primary status poll failed:', err);
    }

    const legacyBase = legacyStatusBase();
    if (legacyBase && legacyBase !== apiStatusBase()) {
      try {
        const legacy = await fetch(`${legacyBase}?jobId=${encodeURIComponent(jobId)}`);
        if (legacy.ok) return parsePayload(await legacy.json());
      } catch (err) {
        console.warn('[ZapporaPreview] Legacy status poll failed:', err);
      }
    }

    return primaryData;
  }

  async function resolvePreviewUrl(previewUrl) {
    if (!previewUrl) previewUrl = '';
    const jobId = getPreviewJobId();
    if (jobId) {
      try {
        const status = await fetchJobStatus(jobId);
        if (status?.previewUrl) {
          previewUrl = status.previewUrl;
          if (Session()?.markJobCompleted) Session().markJobCompleted(previewUrl);
          else storageSet('zappora_preview_url', previewUrl);
        }
      } catch (error) {
        console.warn('[ZapporaPreview] Could not refresh preview URL from job status.', error);
      }
    }
    return previewUrl;
  }

  function isLikelyHtmlDocument(body) {
    const sample = String(body || '').trim().slice(0, 256).toLowerCase();
    return sample.startsWith('<!doctype') || sample.startsWith('<html') || sample.includes('<body');
  }

  function previewBaseHref(previewUrl) {
    try {
      const parsed = new URL(previewUrl);
      const slash = parsed.pathname.lastIndexOf('/');
      const dir = slash >= 0 ? parsed.pathname.slice(0, slash + 1) : '/';
      return `${parsed.origin}${dir}`;
    } catch {
      return '';
    }
  }

  function preparePreviewDocument(html, previewUrl) {
    let documentHtml = String(html || '');
    const baseHref = previewBaseHref(previewUrl);
    if (baseHref && !/<base\s/i.test(documentHtml)) {
      const baseTag = `<base href="${baseHref}">`;
      if (/<head[^>]*>/i.test(documentHtml)) {
        documentHtml = documentHtml.replace(/<head[^>]*>/i, (match) => match + baseTag);
      } else {
        documentHtml = baseTag + documentHtml;
      }
    }
    return documentHtml;
  }

  function mountPreviewInIframe(iframe, html, previewUrl, proxiedUrl, loadId, finishLoad) {
    iframe.removeAttribute('src');
    iframe.dataset.usedProxy = '1';
    iframe.onload = () => {
      if (loadId !== previewLoadGeneration) return;
      finishLoad();
    };

    const prepared = preparePreviewDocument(html, previewUrl);
    iframe.srcdoc = prepared;

    let checks = 0;
    const poll = window.setInterval(() => {
      if (loadId !== previewLoadGeneration) {
        window.clearInterval(poll);
        return;
      }
      checks += 1;
      try {
        const doc = iframe.contentDocument;
        if (doc?.body && doc.body.childElementCount > 0) {
          window.clearInterval(poll);
          finishLoad();
        }
      } catch {
        /* ignore */
      }
      if (checks >= 30) {
        window.clearInterval(poll);
      }
    }, 150);

    window.setTimeout(() => {
      if (loadId !== previewLoadGeneration) return;
      if (!iframe.src && !iframe.srcdoc) return;
      // Fallback when srcdoc is blocked: load validated proxy URL (allowed by updated CSP).
      try {
        if (!iframe.contentDocument?.body?.childElementCount) {
          iframe.removeAttribute('srcdoc');
          iframe.src = proxiedUrl + (proxiedUrl.includes('?') ? '&' : '?') + 't=' + Date.now();
        }
      } catch {
        iframe.removeAttribute('srcdoc');
        iframe.src = proxiedUrl + (proxiedUrl.includes('?') ? '&' : '?') + 't=' + Date.now();
      }
    }, 2500);
  }

  function stageFromStatus(data, fallbackIndex = 0) {
    const stages = Array.isArray(data?.stages) ? data.stages : [];
    const inProgress = stages.find((s) => s.status === 'in_progress');
    if (inProgress?.id) return { id: inProgress.id, label: inProgress.label || '' };
    if (data?.stage) return { id: data.stage, label: data.stageLabel || '' };
    const step = BUILDER_STEPS[fallbackIndex % BUILDER_STEPS.length];
    return { id: step.id, label: step.label };
  }

  function builderProgressFromStage(stageId, attempts) {
    const index = BUILDER_STEPS.findIndex((s) => s.id === stageId);
    const base = index >= 0 ? ((index + 1) / BUILDER_STEPS.length) * 88 : 12;
    const tick = Math.min(10, attempts * 1.5);
    return Math.min(96, base + tick);
  }

  async function loadPreviewFrame(previewUrl) {
    const iframe = document.getElementById('zp-preview-frame');
    const urlLabel = document.getElementById('preview-url');
    const loadId = ++previewLoadGeneration;

    setIframeError(false);
    setBuilderLoader(false);
    setOpeningLoader(true, 'Opening your preview…', 'Fetching your latest design');

    if (!iframe) {
      setOpeningLoader(false);
      return;
    }

    previewUrl = await resolvePreviewUrl(previewUrl);
    if (loadId !== previewLoadGeneration) return;

    if (!previewUrl) {
      setOpeningLoader(false);
      setIframeError(true, 'We could not find a preview for this session. Go back home and create a new app.');
      return;
    }

    hidePreviewFrame(iframe);
    if (urlLabel) urlLabel.textContent = previewUrl;
    setStatus('loading');

    const proxiedUrl = buildProxiedPreviewUrl(previewUrl);
    let loadTimeout = null;

    const failLoad = (message) => {
      if (loadId !== previewLoadGeneration) return;
      if (loadTimeout) clearTimeout(loadTimeout);
      hidePreviewFrame(iframe);
      setOpeningLoader(false);
      setIframeError(true, message || 'We could not open your preview. Tap Try again or create a new app from home.');
      setPreviewBridgeWarning(true);
    };

    let loadFinished = false;

    const finishLoad = () => {
      if (loadFinished || loadId !== previewLoadGeneration) return;
      loadFinished = true;
      if (loadTimeout) clearTimeout(loadTimeout);
      revealPreviewFrame(iframe);
      if (Session()?.markJobCompleted) Session().markJobCompleted(previewUrl);
      else storageSet('zappora_preview_url', previewUrl);
      initPreviewChrome(previewUrl);
      verifyPreviewBridge(iframe, true);
      const updatedEl = document.getElementById('preview-updated');
      if (updatedEl) updatedEl.textContent = 'Updated ' + new Date().toLocaleTimeString();
    };

    loadTimeout = setTimeout(() => {
      failLoad('Your preview is still loading. Tap Try again — we will reconnect and fetch the latest version.');
    }, 90000);

    try {
      const response = await fetch(proxiedUrl, { credentials: 'omit', cache: 'no-store' });
      const body = await response.text();
      if (loadId !== previewLoadGeneration) return;

      if (!response.ok) {
        let detail = 'Our preview service is temporarily unavailable.';
        try {
          const parsed = JSON.parse(body);
          if (parsed?.error) detail = parsed.error;
        } catch { /* ignore */ }
        throw new Error(detail);
      }

      if (!isLikelyHtmlDocument(body)) {
        throw new Error('The preview file looks invalid. Try again or generate a fresh app from home.');
      }

      setOpeningLoader(true, 'Almost ready…', 'Rendering your app in the preview window');
      mountPreviewInIframe(iframe, body, previewUrl, proxiedUrl, loadId, finishLoad);
    } catch (error) {
      console.error('[ZapporaPreview] Preview load failed.', error);
      failLoad(error?.message || 'We could not open your preview right now.');
    }
  }

  function verifyPreviewBridge(iframe, usedProxy = true) {
    if (!usedProxy) {
      setPreviewBridgeWarning(true);
      return;
    }

    setPreviewBridgeWarning(true);
    const timeout = setTimeout(() => {
      window.removeEventListener('message', onMessage);
    }, 15000);

    const readyTypes = new Set(['bridge.ready', 'runtime.embedded', 'shell.open']);
    const onMessage = (event) => {
      const data = event?.data;
      if (!data || data.protocol !== 'zappora-preview') return;
      if (readyTypes.has(data.type)) {
        clearTimeout(timeout);
        setPreviewBridgeWarning(false);
        window.removeEventListener('message', onMessage);
      }
    };
    window.addEventListener('message', onMessage);
  }

  function setPreviewBridgeWarning(visible) {
    const warn = document.getElementById('preview-bridge-warning');
    const ok = document.getElementById('preview-bridge-online');
    if (warn) warn.classList.toggle('is-visible', Boolean(visible));
    if (ok) ok.classList.toggle('is-visible', !visible);
  }

  function pollJobStatus(jobId) {
    let attempts = 0;
    setStatus('building');
    setBuilderLoader(true, {
      stageId: BUILDER_STEPS[0].id,
      stageLabel: BUILDER_STEPS[0].label,
      progress: 8,
      attempts: 0,
      maxAttempts: MAX_POLL_ATTEMPTS,
    });

    activePollInterval = setInterval(async () => {
      if (pollInFlight) return;
      pollInFlight = true;
      attempts += 1;

      try {
        const actualData = await fetchJobStatus(jobId);
        const status = (actualData.status || 'pending').toLowerCase();
        const stage = stageFromStatus(actualData, attempts - 1);

        if (status === 'completed' && actualData.previewUrl) {
          clearInterval(activePollInterval);
          rememberPreviewJobId(jobId);
          if (Session()?.markJobCompleted) {
            Session().markJobCompleted(actualData.previewUrl);
          } else {
            storageSet('zappora_job_status', 'completed');
            storageSet('zappora_preview_url', actualData.previewUrl);
          }
          setBuilderLoader(true, {
            stageId: 'DeployPreview',
            stageLabel: 'Your app is ready!',
            progress: 100,
            attempts,
            maxAttempts: MAX_POLL_ATTEMPTS,
          });
          setStatus('loading');
          setTimeout(() => loadPreviewFrame(actualData.previewUrl), 800);
        } else if (status === 'failed' || status === 'error') {
          clearInterval(activePollInterval);
          if (Session()?.markJobFailed) Session().markJobFailed();
          else storageSet('zappora_job_status', 'failed');
          setBuilderLoader(false);
          setIframeError(true, 'Something went wrong while building your app. Please go back home and try again with a slightly different description.');
        } else {
          setBuilderLoader(true, {
            stageId: stage.id,
            stageLabel: stage.label,
            progress: builderProgressFromStage(stage.id, attempts),
            attempts,
            maxAttempts: MAX_POLL_ATTEMPTS,
          });
        }
      } catch (err) {
        console.error('[ZapporaPreview] Polling glitch:', err);
      } finally {
        pollInFlight = false;
      }

      if (attempts >= MAX_POLL_ATTEMPTS) {
        clearInterval(activePollInterval);
        if (Session()?.markJobFailed) Session().markJobFailed();
        else storageSet('zappora_job_status', 'failed');
        setBuilderLoader(false);
        setIframeError(true, 'This is taking longer than usual. Tap Try again — we will keep checking for your preview.');
      }
    }, POLL_INTERVAL_MS);
  }

  async function bootstrapPreviewWorkspace() {
    if (Session()?.applyUrlParams) Session().applyUrlParams();

    const session = Session()?.readPreviewSession?.() || {
      jobId: getPreviewJobId(),
      status: storageGet('zappora_job_status'),
      previewUrl: storageGet('zappora_preview_url'),
    };

    const jobId = session.jobId || getPreviewJobId();
    let previewUrl = session.previewUrl || storageGet('zappora_preview_url');
    let jobStatus = (session.status || storageGet('zappora_job_status') || '').toLowerCase();

    if (jobId) {
      try {
        const status = await fetchJobStatus(jobId);
        const normalized = String(status?.status || '').toLowerCase();
        if (status?.previewUrl) {
          previewUrl = status.previewUrl;
          if (Session()?.markJobCompleted) Session().markJobCompleted(previewUrl);
          else storageSet('zappora_preview_url', previewUrl);
        }
        rememberPreviewJobId(jobId);
        if (normalized === 'completed') {
          if (Session()?.markJobCompleted) Session().markJobCompleted(previewUrl);
          else storageSet('zappora_job_status', 'completed');
          jobStatus = 'completed';
        } else if (normalized === 'failed' || normalized === 'error') {
          if (Session()?.markJobFailed) Session().markJobFailed();
          else storageSet('zappora_job_status', 'failed');
          jobStatus = 'failed';
        } else if (normalized === 'processing' || normalized === 'pending') {
          if (Session()?.markJobProcessing) Session().markJobProcessing();
          else storageSet('zappora_job_status', 'processing');
          jobStatus = 'processing';
        }
      } catch (error) {
        console.warn('[ZapporaPreview] Job status refresh failed.', error);
      }
    }

    // Always poll when build is in progress — never show a stale cached preview.
    if (jobId && jobStatus !== 'completed' && jobStatus !== 'failed') {
      pollJobStatus(jobId);
      return;
    }

    if (jobId && jobStatus === 'completed' && previewUrl) {
      await loadPreviewFrame(previewUrl);
      return;
    }

    if (jobId && jobStatus === 'failed') {
      setIframeError(true, 'Something went wrong while building your app. Go back home and try again with a slightly different description.');
      return;
    }

    if (jobId) {
      pollJobStatus(jobId);
      return;
    }

    showNoContext();
  }

  function setPreviewWidth(type) {
    cancelAnimationFrame(previewWidthFrame);
    previewWidthFrame = requestAnimationFrame(() => {
      const container = document.getElementById('preview-container');
      if (!container) return;

      if (type === 'mobile') {
        container.style.width = '430px';
        container.style.maxWidth = '430px';
        container.style.marginLeft = 'auto';
        container.style.marginRight = 'auto';
        container.style.borderRadius = '12px';
        container.style.boxShadow = '0 0 0 1px #30363d, 0 24px 64px rgba(0,0,0,0.7)';
      } else if (type === 'tablet') {
        container.style.width = '768px';
        container.style.maxWidth = '768px';
        container.style.marginLeft = 'auto';
        container.style.marginRight = 'auto';
        container.style.borderRadius = '12px';
        container.style.boxShadow = '0 0 0 1px #30363d, 0 24px 64px rgba(0,0,0,0.7)';
      } else {
        container.style.width = '100%';
        container.style.maxWidth = '100%';
        container.style.marginLeft = '0';
        container.style.marginRight = '0';
        container.style.borderRadius = '0';
        container.style.boxShadow = 'none';
      }

      storageSet('preview-device', type);
      document.querySelectorAll('.ide-device-btn').forEach((btn) => btn.classList.remove('active'));
      document.getElementById(`dev-${type}`)?.classList.add('active');
    });
  }

  function inferTemplateFromPrompt(prompt) {
    const lower = String(prompt || '').toLowerCase();
    if (lower.includes('restaurant') || lower.includes('food')) return 'Restaurant Growth';
    if (lower.includes('gym') || lower.includes('fitness')) return 'Fitness Booking';
    if (lower.includes('salon') || lower.includes('spa')) return 'Salon Commerce';
    if (lower.includes('clinic') || lower.includes('health')) return 'Healthcare Experience';
    return 'Business Starter';
  }

  function inferBusinessCategory(prompt) {
    const lower = String(prompt || '').toLowerCase();
    if (lower.includes('restaurant') || lower.includes('food')) return 'Food & Beverage';
    if (lower.includes('salon') || lower.includes('spa')) return 'Beauty & Wellness';
    if (lower.includes('clinic') || lower.includes('health')) return 'Healthcare';
    if (lower.includes('gym') || lower.includes('fitness')) return 'Fitness';
    if (lower.includes('retail') || lower.includes('store')) return 'Retail';
    return 'Professional Services';
  }

  function persistBillingFromPreview(runtimeState) {
    const planId = runtimeState?.subscription?.planId;
    if (!planId) return;
    const catalogPlanId = String(planId).replace(/_monthly$/, '');
    const billingPlanId = String(planId).endsWith('_monthly') ? planId : `${catalogPlanId}_monthly`;
    try {
      sessionStorage.setItem('zappora_billing', JSON.stringify({
        planId: billingPlanId,
        catalogPlanId,
        planName: runtimeState.subscription.planName || catalogPlanId,
        platform: 'all',
        currency: 'INR',
        price: runtimeState.subscription.price || 0,
      }));
    } catch { /* ignore */ }
  }

  function deployPreview() {
    const previewUrl = storageGet('zappora_preview_url');
    const appName = storageGet('zappora_app_name');
    const prompt = storageGet('zappora_app_prompt');
    const color = storageGet('zappora_app_color');
    const jobId = getPreviewJobId();
    const selectedTemplate = storageGet('zappora_selected_template') || inferTemplateFromPrompt(prompt);
    const runtimeState = global.ZapporaPreviewRuntime?.loadState?.() || null;

    if (!previewUrl) {
      showToast('No preview found — generate an app first.');
      return;
    }

    try { sessionStorage.removeItem('zappora_onboarding_runtime'); } catch { /* ignore */ }
    try { sessionStorage.removeItem('zappora_billing'); } catch { /* ignore */ }
    global.ZapporaBilling?.clear?.();

    const deploymentContext = {
      previewUrl,
      appName,
      prompt,
      color,
      jobId,
      selectedTemplate,
      previewCapturedAt: new Date().toISOString(),
      businessConfiguration: {
        businessName: appName || 'My Business',
        businessCategory: inferBusinessCategory(prompt),
        market: 'SMB',
      },
      previewRuntime: runtimeState ? {
        subscription: runtimeState.subscription,
        business: runtimeState.business,
        bookingsCount: runtimeState.bookings?.length || 0,
      } : null,
      generatedCode: { source: 'preview-workspace', status: 'generated' },
      deploymentSettings: { source: 'preview-workspace', region: 'us-east-1', environment: 'production' },
    };

    sessionStorage.setItem('deployment_preview', previewUrl);
    localStorage.setItem('zappora_preview_url', previewUrl);
    sessionStorage.setItem('zappora_deployment_context', JSON.stringify(deploymentContext));
    localStorage.setItem('zappora_selected_template', selectedTemplate);
    window.location.href = 'deploy/deploy.html?from=preview&intent=checkout';
  }

  function exitWorkspace() {
    window.location.href = 'home';
  }

  function retryPreviewLoad() {
    setIframeError(false);
    const saved = storageGet('zappora_preview_url');
    const jobId = getPreviewJobId();
    if (jobId && !saved) {
      pollJobStatus(jobId);
      return;
    }
    if (saved || jobId) loadPreviewFrame(saved || '');
    else showNoContext();
  }

  function openPreviewNewTab() {
    const src = lastOriginalPreviewUrl || storageGet('zappora_preview_url');
    if (src) window.open(buildProxiedPreviewUrl(src), '_blank', 'noopener');
    else showToast('No preview URL yet.');
  }

  function copyPreviewUrl() {
    const url = document.getElementById('preview-url')?.textContent || '';
    if (!url) return;
    navigator.clipboard.writeText(url).then(() => showToast('Preview link copied')).catch(() => showToast('Could not copy link'));
  }

  function refreshPreview() {
    retryPreviewLoad();
    showToast('Refreshing your preview…');
  }

  function fullscreenPreview() {
    const el = document.documentElement;
    if (el.requestFullscreen) el.requestFullscreen();
    else if (el.webkitRequestFullscreen) el.webkitRequestFullscreen();
  }

  global.exitWorkspace = exitWorkspace;
  global.retryPreviewLoad = retryPreviewLoad;
  global.retryBuildHandshaking = retryPreviewLoad;
  global.deployPreview = deployPreview;
  global.setPreviewWidth = setPreviewWidth;
  global.openPreviewNewTab = openPreviewNewTab;
  global.copyPreviewUrl = copyPreviewUrl;
  global.refreshPreview = refreshPreview;
  global.fullscreenPreview = fullscreenPreview;
  global.loadPreviewFrame = loadPreviewFrame;

  document.addEventListener('DOMContentLoaded', () => {
    const savedDevice = storageGet('preview-device') || 'desktop';
    setPreviewWidth(savedDevice);

    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === 'r') {
        e.preventDefault();
        refreshPreview();
      }
    });

    const appName = localStorage.getItem('zappora_app_name');
    const title = document.getElementById('workspace-title');
    if (appName && title) title.textContent = appName;

    bootstrapPreviewWorkspace();
  });

  window.addEventListener('beforeunload', () => {
    if (activePollInterval) clearInterval(activePollInterval);
    if (tipRotateTimer) clearInterval(tipRotateTimer);
  });
})(window);
