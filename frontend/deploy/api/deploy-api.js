/**
 * Zappora Deploy API — backend integration stubs.
 * Replace endpoint URLs with production API when ready.
 */
(function (global) {
  'use strict';

  const API_BASE = '/api/v1';

  async function request(path, options) {
    const url = `${API_BASE}${path}`;
    const config = {
      headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      ...options,
    };

    try {
      const res = await fetch(url, config);
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.message || `Request failed (${res.status})`);
      }
      return res.json();
    } catch (err) {
      if (err.message.includes('Failed to fetch') || err.message.includes('NetworkError')) {
        return simulateResponse(path, options?.body ? JSON.parse(options.body) : {});
      }
      throw err;
    }
  }

  function simulateResponse(path, body) {
    return new Promise((resolve) => {
      setTimeout(() => {
        resolve({
          success: true,
          simulated: true,
          path,
          data: body,
          message: 'Request queued — connect production API at ' + API_BASE,
        });
      }, 400);
    });
  }

  function startTrial(payload) {
    return request('/billing/trial', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function contactSales(payload) {
    return request('/billing/contact-sales', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function createDeployment(payload) {
    return request('/deploy', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  function getDeploymentStatus(deploymentId) {
    return request(`/deploy/${deploymentId}`, { method: 'GET' });
  }

  global.ZapporaDeployAPI = {
    API_BASE,
    startTrial,
    contactSales,
    createDeployment,
    getDeploymentStatus,
  };
})(typeof window !== 'undefined' ? window : globalThis);
