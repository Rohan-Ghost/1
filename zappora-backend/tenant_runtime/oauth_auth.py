"""Cognito Hosted UI / OAuth — Google, Apple, and social sign-in for tenant apps."""

from __future__ import annotations

import base64
import json
import logging
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

from tenant_runtime.auth_rbac import normalize_role

logger = logging.getLogger(__name__)

COGNITO_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.environ.get("COGNITO_APP_CLIENT_ID", "")
COGNITO_CLIENT_SECRET = os.environ.get("COGNITO_APP_CLIENT_SECRET", "")
from services.cognito_oauth_service import (
    PLATFORM_OAUTH_CALLBACK,
    cognito_domain_prefix,
    hosted_ui_base,
    normalize_cognito_domain,
)

COGNITO_DOMAIN = normalize_cognito_domain(os.environ.get("COGNITO_DOMAIN", "") or cognito_domain_prefix())
COGNITO_REGION = os.environ.get("COGNITO_REGION") or os.environ.get("AWS_REGION", "us-east-1")


def _oauth_enabled() -> bool:
    return bool(COGNITO_DOMAIN and COGNITO_CLIENT_ID)


def _configured_providers() -> List[str]:
    providers: List[str] = []
    if os.environ.get("COGNITO_GOOGLE_ENABLED", "true").lower() in ("1", "true", "yes"):
        providers.append("Google")
    if os.environ.get("COGNITO_APPLE_ENABLED", "true").lower() in ("1", "true", "yes"):
        providers.append("SignInWithApple")
    return providers


def oauth_public_config(tenant_id: str, redirect_uri: str) -> Dict[str, Any]:
    """Browser-safe OAuth configuration (no secrets)."""
    if not _oauth_enabled():
        return {"enabled": False, "providers": [], "reason": "OAuth not configured on platform"}
    platform_callback = PLATFORM_OAUTH_CALLBACK
    return {
        "enabled": True,
        "domain": COGNITO_DOMAIN,
        "region": COGNITO_REGION,
        "clientId": COGNITO_CLIENT_ID,
        "redirectUri": redirect_uri,
        "platformCallback": platform_callback,
        "scopes": ["openid", "email", "profile"],
        "providers": _configured_providers(),
        "tenantId": tenant_id,
    }


def _token_endpoint() -> str:
    base = hosted_ui_base(COGNITO_DOMAIN)
    return f"{base}/oauth2/token" if base else ""


def _authorize_endpoint() -> str:
    base = hosted_ui_base(COGNITO_DOMAIN)
    return f"{base}/oauth2/authorize" if base else ""


def build_authorize_url(
    *,
    redirect_uri: str,
    tenant_id: str,
    provider: Optional[str] = None,
    state_extra: Optional[Dict[str, Any]] = None,
) -> str:
    if not _oauth_enabled():
        raise ValueError("OAuth is not configured.")
    state_payload = {"tenantId": tenant_id, **(state_extra or {})}
    state = base64.urlsafe_b64encode(json.dumps(state_payload).encode()).decode().rstrip("=")
    params = {
        "client_id": COGNITO_CLIENT_ID,
        "response_type": "code",
        "scope": "openid email profile",
        "redirect_uri": redirect_uri,
        "state": state,
    }
    if provider:
        params["identity_provider"] = provider
    return f"{_authorize_endpoint()}?{urllib.parse.urlencode(params)}"


def exchange_authorization_code(code: str, redirect_uri: str) -> Dict[str, Any]:
    """Exchange OAuth authorization code for Cognito tokens (server-side)."""
    if not _oauth_enabled():
        raise ValueError("OAuth is not configured.")
    body = {
        "grant_type": "authorization_code",
        "client_id": COGNITO_CLIENT_ID,
        "code": code,
        "redirect_uri": redirect_uri,
    }
    if COGNITO_CLIENT_SECRET:
        body["client_secret"] = COGNITO_CLIENT_SECRET
    data = urllib.parse.urlencode(body).encode()
    request = urllib.request.Request(
        _token_endpoint(),
        data=data,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="replace")
        logger.warning("Cognito token exchange failed: %s", detail[:500])
        raise ValueError("OAuth sign-in failed. Please try again.") from exc

    access_token = payload.get("access_token") or ""
    id_token = payload.get("id_token") or ""
    if not access_token:
        raise ValueError("OAuth response missing access token.")

    from tenant_runtime.cognito_tokens import resolve_user_from_cognito_tokens

    profile = resolve_user_from_cognito_tokens(
        access_token=access_token,
        id_token=id_token,
        region=COGNITO_REGION,
        domain=COGNITO_DOMAIN,
    )
    email = profile.get("email") or ""
    if not email:
        raise ValueError("OAuth sign-in did not return an email address.")
    name = profile.get("name") or email.split("@")[0]
    role = normalize_role(profile.get("role") or "customer")
    return {
        "accessToken": access_token,
        "idToken": id_token,
        "refreshToken": payload.get("refresh_token"),
        "expiresIn": payload.get("expires_in", 3600),
        "email": email,
        "name": name,
        "role": role,
        "userSub": profile.get("userSub") or email,
        "mode": "cognito_oauth",
    }


def ensure_oauth_user_tenant(
    tenant_id: str,
    email: str,
    name: str,
    role: str = "customer",
    plan_id: str = "launch",
) -> None:
    """Tag federated users with tenant + seeded role when attributes are missing."""
    if not COGNITO_POOL_ID or not email:
        return
    try:
        from tenant_runtime.repository import list_entities

        for item in list_entities(tenant_id, "USER", limit=50):
            if (item.get("email") or "").lower() == email.lower():
                role = item.get("role") or role
                name = item.get("name") or name
                break
    except Exception:
        pass
    client = boto3.client("cognito-idp", region_name=COGNITO_REGION)
    try:
        client.admin_update_user_attributes(
            UserPoolId=COGNITO_POOL_ID,
            Username=email,
            UserAttributes=[
                {"Name": "custom:tenant_id", "Value": tenant_id},
                {"Name": "custom:role", "Value": normalize_role(role)},
                {"Name": "name", "Value": name or email.split("@")[0]},
            ],
        )
        from services.cognito_oauth_service import assign_user_plan_group

        assign_user_plan_group(email, plan_id)
    except ClientError as exc:
        logger.debug("OAuth user attribute sync skipped for %s: %s", email, exc)
