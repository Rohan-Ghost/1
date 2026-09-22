"""Production E2E readiness — tenant app auth, CORS, OAuth, and live shell config."""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse


def _origin(url: str) -> str:
    parsed = urlparse(url if "://" in url else f"https://{url}")
    if not parsed.scheme or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}"


def validate_tenant_cors(api_url: str, live_url: str) -> Tuple[List[str], List[str]]:
    """OPTIONS preflight from the tenant Amplify origin must succeed (browser auth depends on this)."""
    issues: List[str] = []
    warnings: List[str] = []
    if not api_url or not live_url:
        return issues, warnings
    origin = _origin(live_url)
    if not origin:
        warnings.append("Live URL origin could not be parsed for CORS check")
        return issues, warnings
    signin_url = api_url.rstrip("/") + "/auth/signin"
    req = urllib.request.Request(
        signin_url,
        method="OPTIONS",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            allow_origin = resp.headers.get("Access-Control-Allow-Origin", "")
            if resp.status not in (200, 204):
                issues.append(f"Tenant API CORS preflight returned HTTP {resp.status}")
            elif allow_origin not in ("*", origin):
                issues.append(
                    f"Tenant API CORS blocks Amplify origin ({origin}); got Allow-Origin={allow_origin or 'missing'}"
                )
    except urllib.error.HTTPError as exc:
        allow_origin = exc.headers.get("Access-Control-Allow-Origin", "") if exc.headers else ""
        if allow_origin not in ("*", origin):
            issues.append(
                f"Tenant API CORS preflight failed (HTTP {exc.code}) for origin {origin} — login will show NetworkError"
            )
    except Exception as exc:
        issues.append(f"Tenant API CORS preflight failed: {exc}")
    return issues, warnings


def validate_live_production_shell(live_url: str, tenant_config: Dict[str, Any] | None = None) -> Tuple[List[str], List[str]]:
    """Live Amplify HTML must inject production runtime config for auth."""
    issues: List[str] = []
    warnings: List[str] = []
    if not live_url or not live_url.startswith("http"):
        return issues, warnings
    try:
        with urllib.request.urlopen(live_url, timeout=12) as resp:
            html = resp.read().decode("utf-8", errors="replace")
    except Exception as exc:
        issues.append(f"Could not load live app HTML for auth shell check: {exc}")
        return issues, warnings

    if "__ZAPPORA_PRODUCTION_CONFIG__" not in html:
        issues.append("Live app missing __ZAPPORA_PRODUCTION_CONFIG__ — auth shell cannot initialize")
        return issues, warnings

    match = re.search(r"__ZAPPORA_PRODUCTION_CONFIG__\s*=\s*(\{.*?\});", html)
    if not match:
        warnings.append("Production config blob present but could not be parsed from live HTML")
        return issues, warnings
    try:
        injected = json.loads(match.group(1))
    except json.JSONDecodeError:
        warnings.append("Production config JSON in live HTML is malformed")
        return issues, warnings

    api_url = injected.get("apiUrl") or (tenant_config or {}).get("apiUrl") or ""
    if not api_url:
        issues.append("Live app production config missing apiUrl")
    try:
        from services.web_deploy_service import PRODUCTION_RUNTIME_VERSION

        if PRODUCTION_RUNTIME_VERSION not in html:
            issues.append(
                f"Live app runtime loader version mismatch — expected {PRODUCTION_RUNTIME_VERSION} in HTML"
            )
    except Exception:
        pass

    if not injected.get("cognitoClientId"):
        issues.append("Live app production config missing cognitoClientId — OAuth disabled")
    if not injected.get("cognitoDomain"):
        issues.append("Live app production config missing cognitoDomain — OAuth disabled")
    oauth_providers = injected.get("oauthProviders") or []
    if not oauth_providers:
        issues.append("Live app production config missing oauthProviders — Google/Apple sign-in buttons hidden")
    if injected.get("adminOnboarding", {}).get("email"):
        warnings.append(f"Provisioned admin: {injected['adminOnboarding']['email']}")
    return issues, warnings


def validate_oauth_authorize(api_url: str, live_url: str) -> Tuple[List[str], List[str]]:
    """OAuth authorize endpoint must return a Cognito hosted UI URL."""
    issues: List[str] = []
    warnings: List[str] = []
    if not api_url or not live_url:
        return issues, warnings
    payload = json.dumps(
        {
            "provider": "google",
            "redirectUri": "https://zappora.co/auth/tenant-oauth-callback.html",
            "returnUrl": live_url,
            "apiUrl": api_url,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        api_url.rstrip("/") + "/auth/oauth/authorize",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            authorize_url = body.get("authorizeUrl") or ""
            if not authorize_url.startswith("http"):
                issues.append("OAuth authorize did not return authorizeUrl")
            elif "amazoncognito.com" not in authorize_url:
                issues.append("OAuth authorizeUrl is not a Cognito hosted UI URL")
    except Exception as exc:
        issues.append(f"OAuth authorize smoke test failed: {exc}")
    return issues, warnings


def run_production_e2e_gate(
    *,
    api_url: str,
    live_url: str,
    tenant_config: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    issues: List[str] = []
    warnings: List[str] = []
    checks: Dict[str, Any] = {}

    cors_issues, cors_warnings = validate_tenant_cors(api_url, live_url)
    issues.extend(cors_issues)
    warnings.extend(cors_warnings)
    checks["tenantCors"] = len(cors_issues) == 0

    shell_issues, shell_warnings = validate_live_production_shell(live_url, tenant_config)
    issues.extend(shell_issues)
    warnings.extend(shell_warnings)
    checks["liveAuthShell"] = len(shell_issues) == 0

    oauth_issues, oauth_warnings = validate_oauth_authorize(api_url, live_url)
    issues.extend(oauth_issues)
    warnings.extend(oauth_warnings)
    checks["oauthAuthorize"] = len(oauth_issues) == 0

    admin = (tenant_config or {}).get("provisionedAccess", {}).get("admin", {})
    admin_signin_ok = True
    if admin.get("email") and admin.get("password"):
        signin_url = api_url.rstrip("/") + "/auth/signin"
        payload = json.dumps({"email": admin["email"], "password": admin["password"]}).encode("utf-8")
        req = urllib.request.Request(
            signin_url,
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=12) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                if not body.get("accessToken"):
                    admin_signin_ok = False
                    issues.append("Provisioned admin sign-in did not return accessToken")
                elif body.get("role") not in ("admin", "owner", "trainer", "customer"):
                    warnings.append(f"Admin sign-in returned unexpected role: {body.get('role')}")
        except Exception as exc:
            admin_signin_ok = False
            issues.append(f"Provisioned admin sign-in smoke test failed: {exc}")
    checks["adminPasswordSignIn"] = admin_signin_ok

    return {
        "passed": len(issues) == 0,
        "gate": "ProductionE2EGate",
        "issues": issues,
        "warnings": warnings,
        "checks": checks,
        "agent": "production_e2e_validator",
    }
