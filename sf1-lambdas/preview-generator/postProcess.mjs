const RUNTIME_LOADER_URL =
  process.env.ZAPPORA_RUNTIME_LOADER_URL ||
  "https://zappora.co/preview/preview-runtime-loader.js?v=5";

/**
 * Strip conflicting inline runtimes from model output and attach Zappora loader.
 */
export function postProcessHtml(html, { appName, brandColor }) {
  let out = String(html || "").trim();

  out = out
    .replace(/^```html\s*/i, "")
    .replace(/^```\s*/i, "")
    .replace(/\s*```$/i, "")
    .trim();

  // Remove model-generated inline Zappora shims that conflict with Layer 2 runtime.
  out = out.replace(/<script[^>]*>[\s\S]*?window\.Zappora[\s\S]*?<\/script>/gi, "");
  out = out.replace(/<script[^>]*>[\s\S]*?function\s+(showDashboard|loginUser|logoutUser)\s*\([\s\S]*?<\/script>/gi, "");

  if (!out.includes('data-zp-action="login"')) {
    out = injectHeaderAuth(out, appName, brandColor);
  }

  const loaderTag = `<script src="${RUNTIME_LOADER_URL}" defer></script>`;
  if (!out.includes("preview-runtime-loader.js")) {
    if (/<\/body>/i.test(out)) {
      out = out.replace(/<\/body>/i, `${loaderTag}\n</body>`);
    } else {
      out += loaderTag;
    }
  }

  return out;
}

function injectHeaderAuth(html, appName, brandColor) {
  const bar = `
<header id="zp-generated-header" style="position:fixed;top:0;left:0;right:0;z-index:1000;display:flex;align-items:center;justify-content:space-between;padding:12px 20px;background:rgba(255,255,255,.95);border-bottom:1px solid #e5e7eb;font-family:system-ui,sans-serif">
  <strong style="color:#111827">${escapeHtml(appName)}</strong>
  <div style="display:flex;gap:8px">
    <button type="button" data-zp-action="login" style="padding:8px 14px;border-radius:8px;border:1px solid #d1d5db;background:#fff;cursor:pointer">Log in</button>
    <button type="button" data-zp-action="dashboard" style="padding:8px 14px;border-radius:8px;border:none;background:${brandColor};color:#fff;cursor:pointer">Dashboard</button>
  </div>
</header>
<div style="height:56px"></div>`;

  if (/<body[^>]*>/i.test(html)) {
    return html.replace(/<body([^>]*)>/i, `<body$1>${bar}`);
  }
  return bar + html;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
