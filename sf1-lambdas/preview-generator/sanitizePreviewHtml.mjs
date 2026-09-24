/**
 * Client-side mirror of services/html_completeness.py sanitize rules for SF1 Layer 1.
 */

const PLACEHOLDER_RE = /\{\{[^}]+\}\}/g;
const DASHBOARD_REGION_RE =
  /<section\b[^>]*\bdata-zp-region=["']dashboard["'][^>]*>[\s\S]*?<\/section>/gi;
const DASHBOARD_BIND_SECTION_RE =
  /<section\b[^>]*>[\s\S]*?data-zp-bind=["']dashboard[^"']*["'][\s\S]*?<\/section>/gi;
const DASHBOARD_WIDGET_RE =
  /<!--\s*[-─]*\s*LIVE DASHBOARD WIDGETS\s*[-─]*\s*-->[\s\S]*?(?=<!--|<section|<footer|<\/body>)/gi;
const YOUR_DASHBOARD_BLOCK_RE =
  /<(?:section|div|aside)\b[^>]*>[\s\S]*?Your\s+Dashboard[\s\S]*?(?:Monthly\s+Revenue|Today's\s+Bookings)[\s\S]*?<\/(?:section|div|aside)>/gi;

export function sanitizePreviewHtml(html) {
  let out = String(html || "");

  out = out.replace(DASHBOARD_REGION_RE, "");
  out = out.replace(DASHBOARD_BIND_SECTION_RE, "");
  out = out.replace(DASHBOARD_WIDGET_RE, "");
  out = out.replace(YOUR_DASHBOARD_BLOCK_RE, "");

  out = out.replace(
    /<div[^>]*data-zp-item[^>]*>[\s\S]*?\{\{[^}]+\}\}[\s\S]*?<\/div>/gi,
    ""
  );

  out = out.replace(PLACEHOLDER_RE, "");

  out = out.replace(
    /<script[^>]*>[\s\S]*?window\.Zappora[\s\S]*?<\/script>/gi,
    ""
  );

  return out;
}

export function previewHtmlIssues(html) {
  const issues = [];
  const body = String(html || "");
  if (body.length < 800) issues.push("html_too_short");
  if (PLACEHOLDER_RE.test(body)) issues.push("mustache_placeholders");
  if (/your\s+dashboard/i.test(body) && /monthly\s+revenue/i.test(body)) {
    issues.push("dashboard_on_marketing_page");
  }
  if (!/<html/i.test(body) || !/<\/html>/i.test(body)) issues.push("invalid_document");
  return issues;
}
