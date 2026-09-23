"""Build browser-safe production runtime config (no secrets)."""

from __future__ import annotations

import os
from typing import Any, Dict

from services.cognito_oauth_service import PLATFORM_OAUTH_CALLBACK, cognito_domain_prefix
from services.html_completeness import _branding_context


def _production_cognito_ids() -> tuple[str, str]:
    pool_id = os.environ.get("COGNITO_USER_POOL_ID", "")
    client_id = os.environ.get("COGNITO_APP_CLIENT_ID", "")
    if pool_id and client_id:
        return pool_id, client_id
    try:
        import json
        from pathlib import Path

        for candidate in (
            Path("/var/task/config/aws-production.json"),
            Path(__file__).resolve().parents[2] / "config" / "aws-production.json",
        ):
            if candidate.exists():
                data = json.loads(candidate.read_text(encoding="utf-8-sig"))
                cognito = data.get("cognito") or {}
                pool_id = pool_id or str(cognito.get("userPoolId") or "")
                client_id = client_id or str(cognito.get("appClientId") or "")
                break
    except Exception:
        pass
    return pool_id, client_id


def _oauth_providers() -> list[str]:
    pool_id, client_id = _production_cognito_ids()
    if not cognito_domain_prefix() or not client_id or not pool_id:
        return []
    providers: list[str] = []
    if os.environ.get("COGNITO_GOOGLE_ENABLED", "true").lower() in ("1", "true", "yes"):
        providers.append("google")
    if os.environ.get("COGNITO_APPLE_ENABLED", "true").lower() in ("1", "true", "yes"):
        providers.append("apple")
    return providers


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
        "authProvider": "cognito" if _production_cognito_ids()[0] else "local",
        "cognitoDomain": cognito_domain_prefix(),
        "cognitoRegion": os.environ.get("COGNITO_REGION") or os.environ.get("AWS_REGION", "us-east-1"),
        "cognitoClientId": _production_cognito_ids()[1],
        "oauthProviders": _oauth_providers(),
        "oauthPlatformCallback": PLATFORM_OAUTH_CALLBACK if _oauth_providers() else "",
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
    access = tenant_config.get("provisionedAccess") or {}
    admin = access.get("admin") or {}
    owner_email = (
        admin.get("email")
        or branding.get("email")
        or (tenant_config.get("businessConfiguration") or {}).get("email")
        or (project.get("organization") or {}).get("email")
        or project.get("ownerEmail")
        or ""
    )
    if owner_email:
        owner_email = str(owner_email).strip().lower()
        config["adminOnboarding"] = {
            "email": owner_email,
            "username": admin.get("username") or owner_email,
            "defaultPassword": admin.get("password") or "Admin@123",
            "roleLabel": admin.get("roleLabel") or "Business owner / admin",
            "instructions": access.get("signInInstructions")
            or "Sign in with your business owner email, then update your password in Account settings.",
        }

    if extra:
        config.update(extra)
    return config
