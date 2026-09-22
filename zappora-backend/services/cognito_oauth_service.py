"""Platform Cognito OAuth — plan groups, tenant callback registration, Well-Architected RBAC."""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import urlparse

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

COGNITO_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.environ.get("COGNITO_APP_CLIENT_ID", "")
COGNITO_REGION = os.environ.get("COGNITO_REGION") or os.environ.get("AWS_REGION", "us-east-1")
PLATFORM_DOMAIN = os.environ.get("ZAPPORA_PLATFORM_DOMAIN", "zappora.co")

PLAN_GROUPS: Dict[str, str] = {
    "launch": "zappora-plan-launch",
    "growth": "zappora-plan-growth",
    "scale": "zappora-plan-scale",
}

PLATFORM_OAUTH_CALLBACK = f"https://{PLATFORM_DOMAIN}/auth/tenant-oauth-callback.html"
PLATFORM_LOGOUT_URLS = [
    f"https://{PLATFORM_DOMAIN}",
    f"https://www.{PLATFORM_DOMAIN}",
    f"https://{PLATFORM_DOMAIN}/home",
    f"https://www.{PLATFORM_DOMAIN}/home",
]
MAX_CALLBACK_URLS = 100

REQUIRED_PASSWORD_AUTH_FLOWS = (
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
    "ALLOW_USER_SRP_AUTH",
)


def _password_auth_flows(existing: Optional[List[str]] = None) -> List[str]:
    """Merge required production sign-in flows with any already configured on the client."""
    merged: List[str] = []
    for flow in list(existing or []) + list(REQUIRED_PASSWORD_AUTH_FLOWS):
        if flow and flow not in merged:
            merged.append(flow)
    return merged


def _oauth_client_settings(current: Dict[str, Any]) -> Dict[str, Any]:
    """Preserve OAuth + password auth settings when updating the shared app client."""
    providers = list(current.get("SupportedIdentityProviders") or ["COGNITO", "Google"])
    if "COGNITO" not in providers:
        providers.insert(0, "COGNITO")
    if "Google" not in providers:
        providers.append("Google")
    return {
        "ExplicitAuthFlows": _password_auth_flows(current.get("ExplicitAuthFlows")),
        "SupportedIdentityProviders": providers,
        "AllowedOAuthFlows": list(current.get("AllowedOAuthFlows") or ["code"]),
        "AllowedOAuthScopes": list(current.get("AllowedOAuthScopes") or ["openid", "email", "profile"]),
        "AllowedOAuthFlowsUserPoolClient": True,
    }


def ensure_password_auth_flows(
    *,
    pool_id: str = "",
    client_id: str = "",
) -> Dict[str, Any]:
    """
    Ensure Cognito app client supports USER_PASSWORD_AUTH for tenant /auth/signin and SF2 QA.
    Idempotent — safe to call before every OAuth callback registration.
    """
    pool = pool_id or COGNITO_POOL_ID
    client_id = client_id or COGNITO_CLIENT_ID
    if not pool or not client_id:
        return {"skipped": True, "reason": "cognito not configured"}

    client = _client()
    try:
        current = client.describe_user_pool_client(UserPoolId=pool, ClientId=client_id)["UserPoolClient"]
    except ClientError as exc:
        logger.warning("describe_user_pool_client failed: %s", exc)
        return {"skipped": True, "error": str(exc)}

    settings = _oauth_client_settings(current)
    flows = settings["ExplicitAuthFlows"]
    if (
        set(REQUIRED_PASSWORD_AUTH_FLOWS).issubset(set(flows))
        and current.get("SupportedIdentityProviders")
        and "Google" in (current.get("SupportedIdentityProviders") or [])
    ):
        return {"updated": False, "explicitAuthFlows": flows}

    try:
        client.update_user_pool_client(
            UserPoolId=pool,
            ClientId=client_id,
            **settings,
        )
    except ClientError as exc:
        logger.warning("ensure_password_auth_flows failed: %s", exc)
        return {"skipped": True, "error": str(exc)}

    return {"updated": True, "explicitAuthFlows": flows}


def normalize_cognito_domain(raw: str) -> str:
    """Return Cognito hosted UI prefix (not full URL)."""
    value = (raw or "").strip().rstrip("/")
    if not value:
        return ""
    if value.startswith("http://") or value.startswith("https://"):
        host = value.replace("https://", "").replace("http://", "")
        if ".auth." in host:
            return host.split(".auth.")[0]
        return host.split("/")[0]
    return value


def hosted_ui_base(domain_prefix: str) -> str:
    prefix = normalize_cognito_domain(domain_prefix)
    if not prefix:
        return ""
    return f"https://{prefix}.auth.{COGNITO_REGION}.amazoncognito.com"


def _client():
    return boto3.client("cognito-idp", region_name=COGNITO_REGION)


def _normalize_plan_id(plan_id: str) -> str:
    raw = (plan_id or "launch").lower()
    for key in PLAN_GROUPS:
        if key in raw:
            return key
    return "launch"


def ensure_plan_groups() -> Dict[str, Any]:
    """Create Cognito groups for plan-tier segregation (launch / growth / scale)."""
    if not COGNITO_POOL_ID:
        return {"skipped": True, "reason": "no pool"}
    client = _client()
    created: List[str] = []
    existing: List[str] = []
    for plan_key, group_name in PLAN_GROUPS.items():
        try:
            client.get_group(GroupName=group_name, UserPoolId=COGNITO_POOL_ID)
            existing.append(group_name)
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceNotFoundException":
                logger.warning("Cognito group lookup failed for %s: %s", group_name, exc)
                continue
            try:
                client.create_group(
                    GroupName=group_name,
                    UserPoolId=COGNITO_POOL_ID,
                    Description=f"Zappora {plan_key.title()} plan tier — platform RBAC",
                    Precedence=10 if plan_key == "scale" else 20 if plan_key == "growth" else 30,
                )
                created.append(group_name)
            except ClientError as create_exc:
                logger.warning("Cognito group create failed for %s: %s", group_name, create_exc)
    return {"created": created, "existing": existing}


def assign_user_plan_group(username: str, plan_id: str) -> None:
    """Add user to plan-tier Cognito group (idempotent)."""
    if not COGNITO_POOL_ID or not username:
        return
    plan_key = _normalize_plan_id(plan_id)
    group_name = PLAN_GROUPS.get(plan_key, PLAN_GROUPS["launch"])
    client = _client()
    try:
        client.admin_add_user_to_group(
            UserPoolId=COGNITO_POOL_ID,
            Username=username,
            GroupName=group_name,
        )
    except ClientError as exc:
        logger.debug("Plan group assign skipped for %s: %s", username, exc)


def _url_variants(url: str) -> Set[str]:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if not parsed.scheme or not parsed.netloc:
        return set()
    origin = f"{parsed.scheme}://{parsed.netloc}"
    path = parsed.path or "/"
    if not path.endswith("/"):
        path_slash = f"{path}/"
    else:
        path_slash = path
        path = path.rstrip("/") or "/"
    return {origin, f"{origin}/", f"{origin}{path}", f"{origin}{path_slash}"}


def _merge_urls(existing: List[str], additions: Set[str]) -> List[str]:
    merged: List[str] = []
    seen: Set[str] = set()
    for item in list(existing or []) + sorted(additions):
        normalized = (item or "").strip()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        merged.append(normalized)
    return merged[:MAX_CALLBACK_URLS]


def register_tenant_oauth_urls(
    *,
    live_url: str,
    custom_domain: str = "",
    tenant_id: str = "",
) -> Dict[str, Any]:
    """
    Register tenant Amplify/custom URLs on the shared Cognito app client.
    Always retains platform OAuth relay + zappora.co URLs.
    """
    if not COGNITO_POOL_ID or not COGNITO_CLIENT_ID:
        return {"skipped": True, "reason": "cognito not configured"}

    additions: Set[str] = {PLATFORM_OAUTH_CALLBACK}
    additions.update(PLATFORM_LOGOUT_URLS)
    additions.add(f"https://{PLATFORM_DOMAIN}/auth/callback.html")

    for candidate in (live_url, custom_domain):
        if candidate:
            additions.update(_url_variants(candidate))

    client = _client()
    try:
        current = client.describe_user_pool_client(
            UserPoolId=COGNITO_POOL_ID,
            ClientId=COGNITO_CLIENT_ID,
        )["UserPoolClient"]
    except ClientError as exc:
        logger.warning("describe_user_pool_client failed: %s", exc)
        return {"skipped": True, "error": str(exc)}

    callbacks = _merge_urls(current.get("CallbackURLs") or [], additions)
    logouts = _merge_urls(current.get("LogoutURLs") or [], additions)
    oauth_settings = _oauth_client_settings(current)

    try:
        client.update_user_pool_client(
            UserPoolId=COGNITO_POOL_ID,
            ClientId=COGNITO_CLIENT_ID,
            CallbackURLs=callbacks,
            LogoutURLs=logouts,
            **oauth_settings,
        )
    except ClientError as exc:
        logger.warning("update_user_pool_client failed for tenant %s: %s", tenant_id, exc)
        return {"skipped": True, "error": str(exc)}

    return {
        "registered": True,
        "tenantId": tenant_id,
        "liveUrl": live_url,
        "callbackCount": len(callbacks),
        "platformCallback": PLATFORM_OAUTH_CALLBACK,
    }


def sync_tenant_oauth_rbac(
    *,
    tenant_id: str,
    plan_id: str,
    users: Optional[List[Dict[str, Any]]] = None,
    live_url: str = "",
    custom_domain: str = "",
) -> Dict[str, Any]:
    """Plan groups + OAuth callback URLs for a tenant deploy."""
    groups = ensure_plan_groups()
    oauth = register_tenant_oauth_urls(
        live_url=live_url,
        custom_domain=custom_domain,
        tenant_id=tenant_id,
    )
    assigned = 0
    for user in users or []:
        email = (user.get("email") or "").strip().lower()
        if email:
            assign_user_plan_group(email, plan_id)
            assigned += 1
    return {"planGroups": groups, "oauth": oauth, "usersInPlanGroup": assigned}


def cognito_domain_prefix() -> str:
    """Resolved domain prefix for Lambdas and runtime config."""
    raw = os.environ.get("COGNITO_DOMAIN", "")
    if raw:
        return normalize_cognito_domain(raw)
    try:
        import json
        from pathlib import Path

        for candidate in (
            Path("/var/task/config/aws-production.json"),
            Path(__file__).resolve().parents[2] / "config" / "aws-production.json",
        ):
            if candidate.exists():
                data = json.loads(candidate.read_text(encoding="utf-8-sig"))
                domain = (data.get("cognito") or {}).get("domain", "")
                return normalize_cognito_domain(domain)
    except Exception:
        pass
    return "us-east-1qv5rdasn8"
