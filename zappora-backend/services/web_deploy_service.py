"""Deploy production websites with live tenant API runtime."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict

from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN, _preview_key_from_url, _s3
from services.preview_proxy_service import fetch_preview_html


PRODUCTION_MARKER = "<!-- zappora-production-runtime -->"


def post_process_production_html(page_html: str) -> str:
    """Sanitize production HTML before runtime injection."""
    if not page_html:
        return page_html
    # Replace common template leaks with bindable placeholders
    page_html = re.sub(
        r"\{\{customer\}\}\s*[—\-]\s*\{\{serviceName\}\}\s*[—\-]\s*\{\{status\}\}",
        '<span data-zp-bind-list="bookings"></span>',
        page_html,
        flags=re.IGNORECASE,
    )
    page_html = re.sub(r"\{\{[^}]+\}\}", "—", page_html)
    # Ensure pricing CTAs have plan ids when missing
    for plan_id, pattern in (
        ("starter", r"(Get Started|Starter)"),
        ("pro", r"(Start Free Trial|Most Popular|Pro)"),
        ("enterprise", r"(Enterprise|Contact Sales)"),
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
    if PRODUCTION_MARKER in page_html:
        return page_html

    config_payload = json.dumps(config, ensure_ascii=True)
    v = "v=2"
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
) -> str:
    """Promote preview to live path with production API runtime injected."""
    preview_url = (preview_url or "").strip()
    project_id = (project_id or "app").strip()
    if not preview_url and not production_html:
        return ""

    source_key = _preview_key_from_url(preview_url)
    html = (production_html or "").strip()
    if not html and preview_url.startswith("http"):
        html = fetch_preview_html(preview_url)
    if not html and source_key:
        obj = _s3().get_object(Bucket=PREVIEW_BUCKET, Key=source_key)
        html = obj["Body"].read().decode("utf-8", errors="replace")

    html = post_process_production_html(html)
    runtime_config = {
        "mode": "production",
        "tenantId": tenant_config.get("tenantId"),
        "apiUrl": tenant_config.get("apiUrl"),
        "apiKey": tenant_config.get("apiKey"),
        "appName": app_name,
        "planId": tenant_config.get("planId"),
        "vertical": tenant_config.get("vertical"),
        "features": tenant_config.get("features", []),
        "brandColor": tenant_config.get("brandColor") or "#7c3aed",
        "razorpayKeyId": os.environ.get("RAZORPAY_KEY_ID", ""),
        "platformApiBase": os.environ.get(
            "TENANT_API_BASE_URL",
            "https://umb7hbo965.execute-api.us-east-1.amazonaws.com/api/v1/apps",
        ),
        "businessConfiguration": tenant_config.get("businessConfiguration", {}),
    }
    html = inject_production_runtime(html, runtime_config)

    dest_key = f"live/{project_id}/index.html"
    try:
        _s3().put_object(
            Bucket=PREVIEW_BUCKET,
            Key=dest_key,
            Body=html.encode("utf-8"),
            ContentType="text/html; charset=utf-8",
            CacheControl="max-age=60",
        )
        return f"https://{PREVIEW_CLOUDFRONT_DOMAIN}/{dest_key}"
    except Exception:
        if preview_url.startswith("http"):
            return preview_url
        return ""
