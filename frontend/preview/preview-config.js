/** Shared preview runtime version — keep in sync with preview_proxy_service.py cache bust. */
(function (global) {
  'use strict';
  global.ZapporaPreviewConfig = Object.freeze({
    RUNTIME_VERSION: '7',
    LOADER_URL: 'https://zappora.co/preview/preview-runtime-loader.js?v=7',
    ASSETS_BASE: 'https://zappora.co/preview',
  });
})(typeof window !== 'undefined' ? window : globalThis);
