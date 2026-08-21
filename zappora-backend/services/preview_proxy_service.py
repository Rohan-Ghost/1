"""Fetch generated preview HTML and inject Zappora preview runtime scripts."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict
from urllib.parse import urlparse
from urllib.request import Request, urlopen

ALLOWED_HOST_SUFFIXES = (
    ".cloudfront.net",
    ".amazonaws.com",
    ".zappora.app",
    ".zappora.co",
)

INJECTION_MARKER = "<!-- zappora-preview-runtime -->"
ASSET_VERSION = "v=4"


def _is_allowed_preview_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https"):
        return False
    host = (parsed.hostname or "").lower()
    if not host:
        return False
    return any(host.endswith(suffix) or host == suffix.lstrip(".") for suffix in ALLOWED_HOST_SUFFIXES)


def _assets_base() -> str:
    return os.environ.get("ZAPPORA_FRONTEND_URL", "https://zappora.co").rstrip("/")


def fetch_preview_html(url: str, timeout: int = 20) -> str:
    request = Request(url, headers={"User-Agent": "ZapporaPreviewProxy/1.0"})
    with urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def inject_preview_runtime(
    page_html: str,
    *,
    preview_url: str,
    config: Dict[str, Any],
) -> str:
    if INJECTION_MARKER in page_html:
        return page_html

    assets_base = _assets_base()
    config_payload = json.dumps({**config, "previewUrl": preview_url}, ensure_ascii=True)
    v = ASSET_VERSION

    injection = (
        f"{INJECTION_MARKER}\n"
        f"<script>window.__ZAPPORA_PREVIEW_CONFIG__ = {config_payload};</script>\n"
        f'<link rel="stylesheet" href="{assets_base}/preview/preview-shell.css?{v}" />\n'
        f'<script src="{assets_base}/preview/preview-domain-packs.js?{v}"></script>\n'
        f'<script src="{assets_base}/preview/preview-mock-data.js?{v}"></script>\n'
        f'<script src="{assets_base}/preview/preview-runtime.js?{v}"></script>\n'
        f'<script src="{assets_base}/preview/preview-app-shell.js?{v}"></script>\n'
        f'<script src="{assets_base}/preview/preview-site-bridge.js?{v}"></script>\n'
    )

    if re.search(r"</head>", page_html, flags=re.IGNORECASE):
        return re.sub(r"</head>", injection + "</head>", page_html, count=1, flags=re.IGNORECASE)

    if re.search(r"<head[^>]*>", page_html, flags=re.IGNORECASE):
        return re.sub(r"(<head[^>]*>)", r"\1" + injection, page_html, count=1, flags=re.IGNORECASE)

    return injection + page_html


def build_proxied_preview(preview_url: str, config: Dict[str, Any]) -> str:
    if not _is_allowed_preview_url(preview_url):
        raise ValueError("Preview URL host is not allowed.")
    raw_html = fetch_preview_html(preview_url)
    return inject_preview_runtime(raw_html, preview_url=preview_url, config=config)
