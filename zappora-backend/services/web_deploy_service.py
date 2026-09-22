"""Deploy production websites with live tenant API runtime."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict

from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN, _preview_key_from_url, _s3
from services.html_completeness import finalize_production_html
from services.preview_proxy_service import fetch_preview_html
from services.runtime_config import build_client_runtime_config


PRODUCTION_MARKER = "<!-- zappora-production-runtime -->"
# Bump when production runtime JS/CSS changes; must match production-runtime-loader.js cache key.
PRODUCTION_RUNTIME_VERSION = "v=10"


def post_process_production_html(page_html: str, *, project: Dict[str, Any] | None = None, tenant_config: Dict[str, Any] | None = None, live_url: str = "") -> str:
    """Sanitize and complete production HTML before runtime injection."""
    if not page_html:
        return page_html
    project = project or {}
    tenant_config = tenant_config or {}
    runtime_base = _runtime_assets_base()
    page_html = finalize_production_html(
        page_html,
        project=project,
        tenant_config=tenant_config,
        runtime_base=runtime_base,
        live_url=live_url,
    )
    # Ensure pricing CTAs have plan ids when missing
    for plan_id, pattern in (
        ("starter", r"(Get Started|Starter|Glow Starter|Choose Starter)"),
        ("pro", r"(Start Free Trial|Most Popular|Pro|Radiance Pro)"),
        ("enterprise", r"(Enterprise|Contact Sales|Elite)"),
    ):
        page_html = re.sub(
            rf'(<button[^>]*)(>[^<]*{pattern}[^<]*</button>)',
            rf'\1 data-zp-plan-id="{plan_id}" data-zp-action="plan-select"\2',
            page_html,
            count=1,
            flags=re.IGNORECASE,
        )
    return page_html


def _runtime_assets_base() -> str:
    return os.environ.get(
        "ZAPPORA_PRODUCTION_RUNTIME_URL",
        os.environ.get("ZAPPORA_PREVIEW_ASSETS_URL", f"https://{PREVIEW_CLOUDFRONT_DOMAIN}/runtime"),
    ).rstrip("/")


def inject_production_runtime(page_html: str, config: Dict[str, Any]) -> str:
    page_html = re.sub(
        r'<script[^>]*>\s*window\.__ZAPPORA_PRODUCTION_CONFIG__[^<]*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(
        r'<script[^>]*>\s*window\.__ZAPPORA_PREVIEW_CONFIG__[^<]*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )
    if PRODUCTION_MARKER in page_html:
        page_html = page_html.replace(PRODUCTION_MARKER, "")
    page_html = re.sub(
        r'<script[^>]*production-runtime(?:-loader)?\.js[^>]*>\s*</script>\s*',
        "",
        page_html,
        flags=re.IGNORECASE,
    )

    safe_config = dict(config)
    safe_config.pop("apiKey", None)

    config_payload = json.dumps(safe_config, ensure_ascii=True)
    v = PRODUCTION_RUNTIME_VERSION
    base = _runtime_assets_base()
    injection = (
        f"{PRODUCTION_MARKER}\n"
        f"<script>window.__ZAPPORA_PRODUCTION_CONFIG__ = {config_payload};</script>\n"
        f'<script src="{base}/production-runtime-loader.js?{v}" defer></script>\n'
    )
    if re.search(r"</head>", page_html, flags=re.IGNORECASE):
        return re.sub(r"</head>", injection + "</head>", page_html, count=1, flags=re.IGNORECASE)
    return injection + page_html


def deploy_production_web(
    *,
    preview_url: str,
    project_id: str,
    tenant_config: Dict[str, Any],
    app_name: str = "App",
    production_html: str = "",
    project: Dict[str, Any] | None = None,
) -> str:
    """Promote preview to live path with production API runtime injected."""
    preview_url = (preview_url or "").strip()
    project_id = (project_id or "app").strip()
    project = project or {}
    if not preview_url and not production_html:
        return ""

    source_key = _preview_key_from_url(preview_url)
    html = (production_html or "").strip()
    if not html and preview_url.startswith("http"):
        html = fetch_preview_html(preview_url)
    if not html and source_key:
        obj = _s3().get_object(Bucket=PREVIEW_BUCKET, Key=source_key)
        html = obj["Body"].read().decode("utf-8", errors="replace")

    live_url = f"https://{PREVIEW_CLOUDFRONT_DOMAIN}/live/{project_id}/index.html"
    html = post_process_production_html(html, project=project, tenant_config=tenant_config, live_url=live_url)
    runtime_config = build_client_runtime_config(
        tenant_config=tenant_config,
        app_name=app_name,
        project=project,
    )
    html = inject_production_runtime(html, runtime_config)

    dest_key = f"live/{project_id}/index.html"
    try:
        from services.legal_pages_service import publish_legal_pages

        org = (project or {}).get("organization") or {}
        vertical = (project or {}).get("businessCategory") or (project or {}).get("business_category") or ""
        legal_urls = publish_legal_pages(
            project_id=project_id,
            app_name=app_name,
            organization=org,
            vertical=vertical,
            category=vertical,
        )
        tenant_config = {**tenant_config, **legal_urls}
        _s3().put_object(
            Bucket=PREVIEW_BUCKET,
            Key=dest_key,
            Body=html.encode("utf-8"),
            ContentType="text/html; charset=utf-8",
            CacheControl="max-age=60",
        )
        return live_url
    except Exception:
        if preview_url.startswith("http"):
            return preview_url
        return ""
