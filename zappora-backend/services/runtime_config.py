"""Build browser-safe production runtime config (no secrets)."""

from __future__ import annotations

import os
from typing import Any, Dict

from services.html_completeness import _branding_context


def build_client_runtime_config(
    *,
    tenant_config: Dict[str, Any],
    app_name: str,
    project: Dict[str, Any] | None = None,
    extra: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Runtime config safe to embed in public HTML — never includes tenant API keys."""
    project = project or {}
    branding = _branding_context(project, {**tenant_config, "appName": app_name})
    key_id = os.environ.get("RAZORPAY_KEY_ID", "")
    mode = os.environ.get("RAZORPAY_MODE", "test")
    if mode != "live" and (not key_id or key_id.startswith("rzp_live_")):
        key_id = "rzp_test_devmode"
    config: Dict[str, Any] = {
        "mode": "production",
        "tenantId": tenant_config.get("tenantId"),
        "apiUrl": tenant_config.get("apiUrl"),
        "appName": branding.get("appName") or app_name,
        "planId": tenant_config.get("planId"),
        "vertical": tenant_config.get("vertical"),
        "businessCategory": (
            tenant_config.get("businessConfiguration", {}).get("businessCategory")
            or tenant_config.get("vertical")
            or project.get("businessCategory")
            or "Business"
        ),
        "authProvider": "cognito" if os.environ.get("COGNITO_USER_POOL_ID") else "local",
        "features": tenant_config.get("features", []),
        "brandColor": branding.get("brandColor") or "#7c3aed",
        "razorpayKeyId": key_id,
        "razorpayMode": mode,
        "platformApiBase": os.environ.get(
            "TENANT_API_BASE_URL",
            "https://umb7hbo965.execute-api.us-east-1.amazonaws.com/api/v1/apps",
        ),
        "businessConfiguration": {
            **(tenant_config.get("businessConfiguration") or {}),
            "businessName": branding.get("appName"),
            "phone": branding.get("phone"),
            "address": branding.get("address"),
            "whatsapp": branding.get("whatsapp"),
            "email": branding.get("email"),
            "city": branding.get("city"),
        },
    }
    if extra:
        config.update(extra)
    return config
