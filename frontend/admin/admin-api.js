/**
 * Zappora Platform Admin API client.
 */
(function (global) {
  'use strict';

  function apiBase() {
    return `${(global.ZapporaAPIConfig?.getDeployApiBase?.() || 'https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com/api/v1')}`;
  }

  async function request(path, token) {
    if (!token) {
      throw new Error('Sign in required.');
    }
    const response = await fetch(`${apiBase()}${path}`, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = body.error || body.message || `Request failed (${response.status})`;
      if (response.status === 404) {
        throw new Error(`${detail} — platform admin API route may not be deployed yet.`);
      }
      throw new Error(detail);
    }
    return body;
  }

  async function checkAccess(token) {
    return request('/platform/admin/me', token);
  }

  async function getBiSummary(token) {
    return request('/platform/admin/bi/summary', token);
  }

  async function getOpsCatalog(token) {
    return request('/platform/admin/catalog', token);
  }

  global.ZapporaPlatformAdminAPI = {
    checkAccess,
    getBiSummary,
    getOpsCatalog,
  };
})(typeof window !== 'undefined' ? window : globalThis);
