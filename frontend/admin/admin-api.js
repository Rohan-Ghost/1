/**
 * Zappora Platform Admin API client.
 */
(function (global) {
  'use strict';

  function apiBase() {
    return `${(global.ZapporaAPIConfig?.getDeployApiBase?.() || 'https://umb7hbo965.execute-api.us-east-1.amazonaws.com/api/v1')}`;
  }

  async function request(path, token) {
    const response = await fetch(`${apiBase()}${path}`, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: `Bearer ${token}`,
      },
    });
    const body = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(body.error || `Request failed (${response.status})`);
    }
    return body;
  }

  async function checkAccess(token) {
    return request('/platform/admin/me', token);
  }

  async function getBiSummary(token) {
    return request('/platform/admin/bi/summary', token);
  }

  global.ZapporaPlatformAdminAPI = {
    checkAccess,
    getBiSummary,
  };
})(typeof window !== 'undefined' ? window : globalThis);
