"""Zappora platform admin — email allowlist and real-time BI aggregates."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import boto3
from botocore.exceptions import ClientError

CONFIG_PATHS = [
    Path(__file__).resolve().parents[1] / "config" / "zappora-platform-admin.json",
    Path(__file__).resolve().parents[2] / "config" / "zappora-platform-admin.json",
]

# Bundled fallback when config file is missing on Lambda
DEFAULT_ALLOWED_EMAILS = {
    "payghanrohan@gmail.com",
    "rohanpayghan@gmail.com",
    "zappora.dev@gmail.com",
}

PLAN_MRR_INR = {
    "launch": 1499,
    "launch_monthly": 1499,
    "growth": 2499,
    "growth_monthly": 2499,
    "scale": 4999,
    "scale_monthly": 4999,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_allowed_emails() -> Set[str]:
    allowed: Set[str] = set(DEFAULT_ALLOWED_EMAILS)
    env = os.environ.get("ZAPPORA_ADMIN_EMAILS", "")
    if env.strip():
        allowed.update(e.strip().lower() for e in env.split(",") if e.strip())
        return allowed
    for path in CONFIG_PATHS:
        try:
            with path.open(encoding="utf-8") as handle:
                data = json.load(handle)
            for email in data.get("allowedEmails") or []:
                if email:
                    allowed.add(str(email).strip().lower())
            break
        except OSError:
            continue
    return allowed


def _normalize_claim_email(claims: Dict[str, Any]) -> Optional[str]:
    """Resolve operator email from Cognito ID or access token claims."""
    for key in ("email", "username", "cognito:username"):
        value = str(claims.get(key) or "").strip().lower()
        if value and "@" in value:
            return value
    return None


def _email_from_jwt_claims(token: str) -> Optional[str]:
    try:
        from api.create_order import _validate_token

        claims = _validate_token(
            token,
            {
                "COGNITO_REGION": os.environ.get("COGNITO_REGION", "us-east-1"),
                "COGNITO_USER_POOL_ID": os.environ.get("COGNITO_USER_POOL_ID", ""),
                "COGNITO_APP_CLIENT_ID": os.environ.get("COGNITO_APP_CLIENT_ID", ""),
            },
        )
        return _normalize_claim_email(claims)
    except Exception:
        return None


def _email_from_event(event: Dict[str, Any]) -> Optional[str]:
    headers = event.get("headers") or {}
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    if not token:
        return None
    try:
        client = boto3.client("cognito-idp")
        response = client.get_user(AccessToken=token)
        attrs = {a["Name"]: a["Value"] for a in response.get("UserAttributes", [])}
        email = (attrs.get("email") or "").strip().lower()
        if email:
            return email
    except ClientError:
        pass
    return _email_from_jwt_claims(token)


def assert_platform_admin(event: Dict[str, Any]) -> Dict[str, Any]:
    email = _email_from_event(event)
    if not email:
        raise PermissionError("Sign in required.")
    allowed = _load_allowed_emails()
    if not allowed:
        raise PermissionError("Platform admin allowlist is not configured.")
    if email not in allowed:
        raise PermissionError("This account is not authorized for Zappora platform admin.")
    return {"email": email, "role": "platform_admin"}


def _scan_table(table_name: str, limit: int = 300) -> List[Dict[str, Any]]:
    if not table_name:
        return []
    table = boto3.resource("dynamodb").Table(table_name)
    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {"Limit": min(limit, 100)}
    while len(items) < limit:
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        if "LastEvaluatedKey" not in response:
            break
        kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
    return items[:limit]


def _parse_iso(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def get_platform_bi_summary() -> Dict[str, Any]:
    tenants_table = os.environ.get("TENANTS_TABLE_NAME", "zappora-tenants")
    deployments_table = os.environ.get("DEPLOYMENTS_TABLE", "zappora-deployments")

    tenants = _scan_table(tenants_table, 500)
    deployments = _scan_table(deployments_table, 500)

    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)

    live_tenants = [t for t in tenants if (t.get("status") or "").lower() == "live"]
    plan_counts = Counter()
    vertical_counts = Counter()
    estimated_mrr = 0

    for tenant in live_tenants:
        plan = (tenant.get("plan_id") or tenant.get("planId") or "launch").lower().replace("_monthly", "")
        plan_counts[plan] += 1
        vertical = tenant.get("vertical") or tenant.get("business_category") or "unknown"
        vertical_counts[str(vertical)] += 1
        estimated_mrr += PLAN_MRR_INR.get(plan, PLAN_MRR_INR.get(f"{plan}_monthly", 1499))

    deploy_status = Counter((d.get("status") or "unknown").lower() for d in deployments)
    deploys_24h = 0
    deploys_7d = 0
    recent_deployments: List[Dict[str, Any]] = []

    for dep in deployments:
        created = _parse_iso(dep.get("created_at") or dep.get("updated_at"))
        if created and created >= day_ago:
            deploys_24h += 1
        if created and created >= week_ago:
            deploys_7d += 1
        recent_deployments.append(
            {
                "deploymentId": dep.get("deployment_id") or dep.get("deploymentId"),
                "status": dep.get("status"),
                "percent": dep.get("percent", 0),
                "tenantId": dep.get("tenant_id") or dep.get("tenantId", ""),
                "updatedAt": dep.get("updated_at") or dep.get("updatedAt"),
            }
        )

    recent_deployments.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)

    success = deploy_status.get("ready", 0) + deploy_status.get("live", 0)
    failed = deploy_status.get("failed", 0) + deploy_status.get("error", 0)
    total_finished = success + failed
    success_rate = round((success / total_finished) * 100, 1) if total_finished else 100.0

    return {
        "updatedAt": _now_iso(),
        "kpis": {
            "totalTenants": len(tenants),
            "liveTenants": len(live_tenants),
            "deploymentsTotal": len(deployments),
            "deployments24h": deploys_24h,
            "deployments7d": deploys_7d,
            "estimatedMrrInr": estimated_mrr,
            "deploymentSuccessRate": success_rate,
        },
        "plans": [{"planId": k, "count": v} for k, v in plan_counts.most_common()],
        "verticals": [{"vertical": k, "count": v} for k, v in vertical_counts.most_common(8)],
        "deploymentStatus": [{"status": k, "count": v} for k, v in deploy_status.most_common()],
        "recentDeployments": recent_deployments[:12],
        "biEnabled": True,
    }
