/**
 * Zappora Preview Session — single source of truth for preview job + URL.
 * Prevents showing a previous app's preview when the same user generates a new app.
 */
(function initPreviewSession(global) {
  'use strict';

  const SESSION_KEYS = [
    'zappora_preview_job_id',
    'zappora_job_id',
    'zappora_preview_url',
    'zappora_job_status',
    'zappora_app_name',
    'zappora_app_prompt',
    'zappora_app_color',
    'zappora_preview_session_id',
    'zappora_selected_template',
    'deployment_preview',
    'zappora_deployment_context',
  ];

  function clearKey(key) {
    try { sessionStorage.removeItem(key); } catch { /* ignore */ }
    try { localStorage.removeItem(key); } catch { /* ignore */ }
  }

  function setKey(key, value) {
    if (value === undefined || value === null) {
      clearKey(key);
      return;
    }
    const str = String(value);
    try { sessionStorage.setItem(key, str); } catch { /* ignore */ }
    try { localStorage.setItem(key, str); } catch { /* ignore */ }
  }

  function getKey(key) {
    try {
      const ss = sessionStorage.getItem(key);
      const ls = localStorage.getItem(key);
      if (ss && ls && ss !== ls) {
        // Prefer localStorage when values diverge — index.html writes there on new generate.
        return ls;
      }
      return ss ?? ls ?? '';
    } catch {
      return '';
    }
  }

  function clearPreviewSession() {
    SESSION_KEYS.forEach(clearKey);
  }

  /**
   * Start a fresh preview build — call before redirecting to preview.html.
   */
  function beginPreviewSession({ jobId, appName, prompt, color, template }) {
    clearPreviewSession();
    if (jobId) {
      setKey('zappora_job_id', jobId);
      setKey('zappora_preview_job_id', jobId);
      setKey('zappora_preview_session_id', jobId);
    }
    setKey('zappora_job_status', 'processing');
    if (appName) setKey('zappora_app_name', appName);
    if (prompt) setKey('zappora_app_prompt', prompt);
    if (color) setKey('zappora_app_color', color);
    if (template) setKey('zappora_selected_template', template);
    setKey('zappora_preview_started_at', String(Date.now()));
  }

  function readPreviewSession() {
    const jobId = getKey('zappora_preview_job_id') || getKey('zappora_job_id');
    return {
      jobId,
      sessionId: getKey('zappora_preview_session_id') || jobId,
      status: getKey('zappora_job_status') || 'idle',
      previewUrl: getKey('zappora_preview_url'),
      appName: getKey('zappora_app_name'),
      prompt: getKey('zappora_app_prompt'),
      color: getKey('zappora_app_color'),
      startedAt: getKey('zappora_preview_started_at'),
    };
  }

  function markJobCompleted(previewUrl) {
    setKey('zappora_job_status', 'completed');
    if (previewUrl) setKey('zappora_preview_url', previewUrl);
  }

  function markJobFailed() {
    setKey('zappora_job_status', 'failed');
  }

  function markJobProcessing() {
    setKey('zappora_job_status', 'processing');
  }

  function setJobId(jobId) {
    if (!jobId) return;
    setKey('zappora_job_id', jobId);
    setKey('zappora_preview_job_id', jobId);
    setKey('zappora_preview_session_id', jobId);
    markJobProcessing();
    clearKey('zappora_preview_url');
  }

  function applyUrlParams() {
    const params = new URLSearchParams(global.location?.search || '');
    const jobId = params.get('jobId') || params.get('job');
    if (!jobId) return false;
    const current = readPreviewSession();
    if (current.jobId !== jobId) {
      setJobId(jobId);
    }
    return true;
  }

  global.ZapporaPreviewSession = {
    clearPreviewSession,
    beginPreviewSession,
    readPreviewSession,
    markJobCompleted,
    markJobFailed,
    markJobProcessing,
    setJobId,
    applyUrlParams,
    getKey,
    setKey,
    clearKey,
  };
})(typeof window !== 'undefined' ? window : globalThis);
