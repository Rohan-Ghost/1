/**
 * Drop-in loader for sf1-generated preview apps.
 * Add to generated index.html:
 * <script src="https://zappora.co/preview/preview-runtime-loader.js" defer></script>
 */
(function (global) {
  'use strict';

  const BASE = (function resolveBase() {
    const script = global.document?.currentScript;
    if (script?.src) {
      return script.src.replace(/\/preview-runtime-loader\.js.*$/, '');
    }
    return '/preview';
  })();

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
    if (!global.ZapporaPreviewRuntime) {
      await loadScript(`${BASE}/preview-mock-data.js`);
      await loadScript(`${BASE}/preview-runtime.js`);
    }
    global.ZapporaPreviewRuntime?.loadState();
    if (global.parent && global.parent !== global) {
      global.parent.postMessage(
        {
          protocol: global.ZapporaPreviewRuntime?.PROTOCOL || 'zappora-preview',
          type: 'runtime.embedded',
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
