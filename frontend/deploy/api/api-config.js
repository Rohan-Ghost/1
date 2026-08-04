/**
 * Zappora API configuration — set window.ZAPPORA_API_URL before loading other API scripts.
 *
 * Example (production — HTTP API umb7hbo965):
 *   <script>window.ZAPPORA_API_URL = 'https://umb7hbo965.execute-api.us-east-1.amazonaws.com/prod';</script>
 */
(function (global) {
  'use strict';

  const DEFAULT_API_URL = 'https://umb7hbo965.execute-api.us-east-1.amazonaws.com';

  function getApiUrl() {
    if (global.ZapporaAWSConfig) {
      return global.ZapporaAWSConfig.getApiUrl();
    }
    return String(global.ZAPPORA_API_URL || DEFAULT_API_URL).replace(/\/$/, '');
  }

  function getDeployApiBase() {
    return `${getApiUrl()}/api/v1`;
  }

  function getPaymentsUrl() {
    return `${getApiUrl()}/payments/create-order`;
  }

  global.ZapporaAPIConfig = {
    getApiUrl,
    getDeployApiBase,
    getPaymentsUrl,
  };
})(typeof window !== 'undefined' ? window : globalThis);
