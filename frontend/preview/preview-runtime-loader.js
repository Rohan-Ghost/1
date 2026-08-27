/**
 * Drop-in loader for sf1-generated preview apps.
 * Loads domain packs, mock data, runtime SDK, app shell, and site bridge.
 */
(function (global) {
  'use strict';

  const LOADER_VERSION = '4.1.0';
  const ASSET_VERSION = 'v=8';

  const BASE = (function resolveBase() {
    const script = global.document?.currentScript;
    if (script?.src) {
      return script.src.replace(/\/preview-runtime-loader\.js.*$/, '');
    }
    return 'https://zappora.co/preview';
  })();

  function loadStylesheet(href) {
    return new Promise((resolve, reject) => {
      if (global.document.querySelector(`link[href^="${href.split('?')[0]}"]`)) {
        resolve();
        return;
      }
      const tag = global.document.createElement('link');
      tag.rel = 'stylesheet';
      tag.href = href;
      tag.onload = () => resolve();
      tag.onerror = () => reject(new Error(`Failed to load ${href}`));
      global.document.head.appendChild(tag);
    });
  }

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const tag = global.document.createElement('script');
      tag.src = src;
      tag.async = false;
      tag.onload = () => resolve();
      tag.onerror = () => reject(new Error(`Failed to load ${src}`));
      global.document.head.appendChild(tag);
    });
  }

  async function boot() {
    const v = ASSET_VERSION;
    await loadStylesheet(`${BASE}/preview-shell.css?${v}`);

    await Promise.all([
      !global.ZapporaPreviewDomainPacks ? loadScript(`${BASE}/preview-domain-packs.js?${v}`) : Promise.resolve(),
      !global.ZapporaPreviewMockData ? loadScript(`${BASE}/preview-mock-data.js?${v}`) : Promise.resolve(),
    ]);
    if (!global.ZapporaPreviewRuntime) {
      await loadScript(`${BASE}/preview-runtime.js?${v}`);
    }
    if (!global.ZapporaPreviewAppShell) {
      await loadScript(`${BASE}/preview-app-shell.js?${v}`);
    }
    if (!global.__zapporaSiteBridgeLoaded) {
      await loadScript(`${BASE}/preview-site-bridge.js?${v}`);
      global.__zapporaSiteBridgeLoaded = true;
    }

    global.ZapporaPreviewRuntime?.loadState();

    if (global.parent && global.parent !== global) {
      global.parent.postMessage(
        {
          protocol: global.ZapporaPreviewRuntime?.PROTOCOL || 'zappora-preview',
          type: 'runtime.embedded',
          version: LOADER_VERSION,
        },
        '*'
      );
    }
  }

  if (global.document?.readyState === 'loading') {
    global.document.addEventListener('DOMContentLoaded', () => {
      boot().catch((error) => console.warn('[ZapporaPreview]', error.message));
    });
  } else {
    boot().catch((error) => console.warn('[ZapporaPreview]', error.message));
  }
})(typeof window !== 'undefined' ? window : globalThis);
