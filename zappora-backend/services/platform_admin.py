"""Zappora platform admin — email allowlist and real-time BI aggregates."""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import boto3
from botocore.exceptions import ClientError

CONFIG_PATHS = [
    Path(__file__).resolve().parents[1] / "config" / "zappora-platform-admin.json",
    Path(__file__).resolve().parents[2] / "config" / "zappora-platform-admin.json",
    Path(__file__).resolve().parents[2] / "config" / "aws-production.json",
]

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

SUCCESS_DEPLOY_STATUSES = {"ready", "live", "completed", "succeeded"}
FAILED_DEPLOY_STATUSES = {"failed", "error", "cancelled", "canceled"}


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
    for key in ("email", "username", "cognito:username", "preferred_username"):
        value = str(claims.get(key) or "").strip().lower()
        if value and "@" in value:
            return value
    return None


def _lookup_email_by_sub(sub: str) -> Optional[str]:
    pool_id = os.environ.get("COGNITO_USER_POOL_ID", "")
    if not sub or not pool_id:
        return None
    try:
        client = boto3.client("cognito-idp")
        response = client.list_users(
            UserPoolId=pool_id,
            Filter=f'sub = "{sub}"',
            Limit=1,
        )
        users = response.get("Users") or []
        if not users:
            return None
        attrs = {item["Name"]: item["Value"] for item in users[0].get("Attributes", [])}
        email = (attrs.get("email") or "").strip().lower()
        return email or None
    except ClientError:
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
        email = _normalize_claim_email(claims)
        if email:
            return email
        sub = str(claims.get("sub") or "").strip()
        if sub:
            return _lookup_email_by_sub(sub)
        return None
    except Exception:
        return None


def _bearer_token(event: Dict[str, Any]) -> Optional[str]:
    headers = event.get("headers") or {}
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:].strip()
    return token or None


def _email_from_event(event: Dict[str, Any]) -> Optional[str]:
    token = _bearer_token(event)
    if not token:
        return None

    # Cognito ID tokens carry email claims and are used by the rest of the platform API.
    email = _email_from_jwt_claims(token)
    if email:
        return email

    try:
        client = boto3.client("cognito-idp")
        response = client.get_user(AccessToken=token)
        attrs = {a["Name"]: a["Value"] for a in response.get("UserAttributes", [])}
        email = (attrs.get("email") or "").strip().lower()
        if email:
            return email
    except ClientError:
        pass
    return None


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


def _to_number(value: Any, default: float = 0) -> float:
    if value is None:
        return default
    if isinstance(value, Decimal):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _scan_table(table_name: str, limit: int = 300) -> List[Dict[str, Any]]:
    if not table_name:
        return []
    try:
        table = boto3.resource("dynamodb").Table(table_name)
    except Exception:
        return []
    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {"Limit": min(limit, 100)}
    try:
        while len(items) < limit:
            response = table.scan(**kwargs)
            items.extend(response.get("Items", []))
            if "LastEvaluatedKey" not in response:
                break
            kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
    except ClientError:
        return items
    return items[:limit]


def _parse_iso(value: Any) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _normalize_plan(plan_id: Any) -> str:
    plan = str(plan_id or "launch").lower().replace("_monthly", "")
    return plan or "launch"


def _tenant_web_url(tenant: Dict[str, Any]) -> str:
    identity = tenant.get("identity") or {}
    if isinstance(identity, dict):
        return str(identity.get("webUrl") or identity.get("webSubdomain") or "")
    return ""


def _summarize_payments(payments: List[Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    month_ago = now - timedelta(days=30)
    status_counts = Counter()
    plan_counts = Counter()
    captured_total_paise = 0
    captured_30d_paise = 0
    captured_count = 0
    recent: List[Dict[str, Any]] = []

    for payment in payments:
        status = str(payment.get("status") or "unknown").lower()
        status_counts[status] += 1
        plan = _normalize_plan(payment.get("plan_id") or payment.get("planId"))
        if status == "captured":
            plan_counts[plan] += 1
            amount = int(_to_number(payment.get("amount_paise") or payment.get("amountPaise")))
            captured_total_paise += amount
            captured_count += 1
            captured_at = _parse_iso(payment.get("captured_at") or payment.get("created_at"))
            if captured_at and captured_at >= month_ago:
                captured_30d_paise += amount

        recent.append(
            {
                "paymentId": payment.get("payment_id") or payment.get("paymentId"),
                "deploymentId": payment.get("deployment_id") or payment.get("deploymentId"),
                "planId": payment.get("plan_id") or payment.get("planId"),
                "planName": payment.get("plan_name") or payment.get("planName"),
                "amountInr": round(_to_number(payment.get("amount_paise") or payment.get("amountPaise")) / 100),
                "status": status,
                "provider": payment.get("provider") or "razorpay",
                "capturedAt": payment.get("captured_at") or payment.get("created_at"),
            }
        )

    recent.sort(key=lambda row: row.get("capturedAt") or "", reverse=True)
    return {
        "kpis": {
            "totalPayments": len(payments),
            "capturedPayments": captured_count,
            "capturedRevenueInr": round(captured_total_paise / 100),
            "capturedRevenue30dInr": round(captured_30d_paise / 100),
        },
        "status": [{"status": k, "count": v} for k, v in status_counts.most_common()],
        "plans": [{"planId": k, "count": v} for k, v in plan_counts.most_common()],
        "recentPayments": recent[:10],
    }


def _summarize_tenants(tenants: List[Dict[str, Any]]) -> Dict[str, Any]:
    live_tenants = [t for t in tenants if str(t.get("status") or "").lower() == "live"]
    plan_counts = Counter()
    vertical_counts = Counter()
    estimated_mrr = 0
    recent: List[Dict[str, Any]] = []

    for tenant in live_tenants:
        plan = _normalize_plan(tenant.get("plan_id") or tenant.get("planId"))
        plan_counts[plan] += 1
        vertical = tenant.get("vertical") or tenant.get("business_category") or "unknown"
        vertical_counts[str(vertical)] += 1
        estimated_mrr += PLAN_MRR_INR.get(plan, PLAN_MRR_INR.get(f"{plan}_monthly", 1499))

    for tenant in tenants:
        recent.append(
            {
                "tenantId": tenant.get("tenant_id") or tenant.get("tenantId"),
                "appName": tenant.get("app_name") or tenant.get("appName") or "—",
                "planId": tenant.get("plan_id") or tenant.get("planId") or "launch",
                "vertical": tenant.get("vertical") or tenant.get("business_category") or "unknown",
                "status": tenant.get("status") or "unknown",
                "webUrl": _tenant_web_url(tenant),
                "updatedAt": tenant.get("updated_at") or tenant.get("updatedAt") or tenant.get("created_at"),
            }
        )

    recent.sort(key=lambda row: row.get("updatedAt") or "", reverse=True)
    return {
        "liveCount": len(live_tenants),
        "totalCount": len(tenants),
        "estimatedMrrInr": estimated_mrr,
        "plans": [{"planId": k, "count": v} for k, v in plan_counts.most_common()],
        "verticals": [{"vertical": k, "count": v} for k, v in vertical_counts.most_common(8)],
        "recentTenants": recent[:10],
    }


def _summarize_deployments(deployments: List[Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    day_ago = now - timedelta(hours=24)
    week_ago = now - timedelta(days=7)
    deploy_status = Counter()
    deploys_24h = 0
    deploys_7d = 0
    recent: List[Dict[str, Any]] = []

    for dep in deployments:
        status = str(dep.get("status") or "unknown").lower()
        deploy_status[status] += 1
        created = _parse_iso(dep.get("created_at") or dep.get("updated_at") or dep.get("updatedAt"))
        if created and created >= day_ago:
            deploys_24h += 1
        if created and created >= week_ago:
            deploys_7d += 1
        recent.append(
            {
                "deploymentId": dep.get("deployment_id") or dep.get("deploymentId"),
                "status": dep.get("status"),
                "percent": int(_to_number(dep.get("percent"), 0)),
                "tenantId": dep.get("tenant_id") or dep.get("tenantId", ""),
                "updatedAt": dep.get("updated_at") or dep.get("updatedAt"),
            }
        )

    recent.sort(key=lambda row: row.get("updatedAt") or "", reverse=True)
    success = sum(deploy_status.get(s, 0) for s in SUCCESS_DEPLOY_STATUSES)
    failed = sum(deploy_status.get(s, 0) for s in FAILED_DEPLOY_STATUSES)
    total_finished = success + failed
    success_rate = round((success / total_finished) * 100, 1) if total_finished else 100.0

    return {
        "total": len(deployments),
        "deployments24h": deploys_24h,
        "deployments7d": deploys_7d,
        "successRate": success_rate,
        "status": [{"status": k, "count": v} for k, v in deploy_status.most_common()],
        "recentDeployments": recent[:12],
    }


def _platform_health() -> Dict[str, Any]:
    return {
        "region": os.environ.get("AWS_REGION", "us-east-1"),
        "apiGatewayId": os.environ.get("API_GATEWAY_ID", "umb7hbo965"),
        "amplifyAppId": os.environ.get("AMPLIFY_APP_ID", "d20kfrefzf4l9a"),
        "productionUrl": os.environ.get("ZAPPORA_PRODUCTION_URL", "https://zappora.co"),
        "stepFunction": os.environ.get("PRODUCTION_STATE_MACHINE_NAME")
        or os.environ.get("SF2_STATE_MACHINE_NAME", "sf2-production-deployment-v2"),
        "accountId": os.environ.get("AWS_ACCOUNT_ID", "343665659284"),
    }


def get_platform_bi_summary() -> Dict[str, Any]:
    return get_platform_ops_catalog()["summary"]


def _normalize_tenant_full(tenant: Dict[str, Any]) -> Dict[str, Any]:
    features = tenant.get("features") or []
    if isinstance(features, list):
        features = [str(item) for item in features]
    identity = tenant.get("identity") if isinstance(tenant.get("identity"), dict) else {}
    modules = tenant.get("modules") if isinstance(tenant.get("modules"), dict) else {}
    return {
        "tenantId": tenant.get("tenant_id") or tenant.get("tenantId"),
        "appName": tenant.get("app_name") or tenant.get("appName") or "—",
        "planId": tenant.get("plan_id") or tenant.get("planId") or "launch",
        "vertical": tenant.get("vertical") or tenant.get("business_category") or "unknown",
        "status": tenant.get("status") or "unknown",
        "webUrl": _tenant_web_url(tenant),
        "apiUrl": tenant.get("api_url") or tenant.get("apiUrl") or "",
        "projectId": tenant.get("project_id") or tenant.get("projectId") or "",
        "features": features,
        "scaleProfile": tenant.get("scale_profile") or tenant.get("scaleProfile") or "",
        "complianceZone": tenant.get("compliance_zone") or tenant.get("complianceZone") or "",
        "createdAt": tenant.get("created_at") or tenant.get("createdAt"),
        "updatedAt": tenant.get("updated_at") or tenant.get("updatedAt") or tenant.get("created_at"),
        "identity": {
            "appSlug": identity.get("appSlug") or identity.get("app_slug") or "",
            "shortId": identity.get("shortId") or identity.get("short_id") or "",
            "webSubdomain": identity.get("webSubdomain") or identity.get("web_subdomain") or "",
        },
        "modules": list(modules.keys()) if modules else [],
    }


def _normalize_deployment_full(dep: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "deploymentId": dep.get("deployment_id") or dep.get("deploymentId"),
        "tenantId": dep.get("tenant_id") or dep.get("tenantId") or "",
        "status": dep.get("status") or "unknown",
        "percent": int(_to_number(dep.get("percent"), 0)),
        "createdAt": dep.get("created_at") or dep.get("createdAt"),
        "updatedAt": dep.get("updated_at") or dep.get("updatedAt"),
        "executionArn": dep.get("execution_arn") or dep.get("executionArn") or "",
        "errorMessage": dep.get("error") or dep.get("error_message") or dep.get("message") or "",
    }


def _normalize_payment_full(payment: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "paymentId": payment.get("payment_id") or payment.get("paymentId"),
        "deploymentId": payment.get("deployment_id") or payment.get("deploymentId") or "",
        "userId": payment.get("user_id") or payment.get("userId") or "",
        "planId": payment.get("plan_id") or payment.get("planId") or "",
        "planName": payment.get("plan_name") or payment.get("planName") or "",
        "amountInr": round(_to_number(payment.get("amount_paise") or payment.get("amountPaise")) / 100),
        "currency": payment.get("currency") or "INR",
        "status": str(payment.get("status") or "unknown").lower(),
        "provider": payment.get("provider") or "razorpay",
        "razorpayOrderId": payment.get("razorpay_order_id") or payment.get("razorpayOrderId") or "",
        "razorpayPaymentId": payment.get("razorpay_payment_id") or payment.get("razorpayPaymentId") or "",
        "receipt": payment.get("receipt") or "",
        "capturedAt": payment.get("captured_at") or payment.get("created_at"),
        "createdAt": payment.get("created_at") or payment.get("createdAt"),
        "executionArn": payment.get("execution_arn") or payment.get("executionArn") or "",
    }


def _normalize_onboarding_full(record: Dict[str, Any]) -> Dict[str, Any]:
    workspace_id = record.get("workspace_id") or record.get("workspaceId") or ""
    app_name = workspace_id.replace("ws_", "").replace("-", " ").title()
    try:
        payload = json.loads(record.get("payload") or "{}")
        app_name = (
            payload.get("workspace", {}).get("businessName")
            or payload.get("preview", {}).get("appName")
            or app_name
        )
    except (json.JSONDecodeError, TypeError, AttributeError):
        pass
    return {
        "workspaceId": workspace_id,
        "appName": app_name,
        "createdAt": record.get("created_at") or record.get("createdAt"),
        "updatedAt": record.get("updated_at") or record.get("updatedAt"),
    }


def get_platform_ops_catalog() -> Dict[str, Any]:
    tenants_table = os.environ.get("TENANTS_TABLE_NAME", "zappora-tenants")
    deployments_table = os.environ.get("DEPLOYMENTS_TABLE", "zappora-deployments")
    payments_table = os.environ.get("PAYMENTS_TABLE", "zappora-payments")
    onboarding_table = os.environ.get("ONBOARDING_TABLE", "zappora-onboarding")
    projects_table = os.environ.get("PROJECTS_TABLE", "zappora-projects")

    now = datetime.now(timezone.utc)
    tenants_raw = _scan_table(tenants_table, 500)
    deployments_raw = _scan_table(deployments_table, 500)
    payments_raw = _scan_table(payments_table, 500)
    onboarding_raw = _scan_table(onboarding_table, 300)
    projects_raw = _scan_table(projects_table, 300)

    tenant_summary = _summarize_tenants(tenants_raw)
    deployment_summary = _summarize_deployments(deployments_raw, now)
    payment_summary = _summarize_payments(payments_raw, now)

    tenants = sorted(
        [_normalize_tenant_full(t) for t in tenants_raw],
        key=lambda row: row.get("updatedAt") or "",
        reverse=True,
    )
    deployments = sorted(
        [_normalize_deployment_full(d) for d in deployments_raw],
        key=lambda row: row.get("updatedAt") or "",
        reverse=True,
    )
    payments = sorted(
        [_normalize_payment_full(p) for p in payments_raw],
        key=lambda row: row.get("capturedAt") or "",
        reverse=True,
    )
    onboarding = sorted(
        [_normalize_onboarding_full(o) for o in onboarding_raw],
        key=lambda row: row.get("updatedAt") or "",
        reverse=True,
    )

    summary = {
        "updatedAt": _now_iso(),
        "kpis": {
            "totalTenants": tenant_summary["totalCount"],
            "liveTenants": tenant_summary["liveCount"],
            "deploymentsTotal": deployment_summary["total"],
            "deployments24h": deployment_summary["deployments24h"],
            "deployments7d": deployment_summary["deployments7d"],
            "estimatedMrrInr": tenant_summary["estimatedMrrInr"],
            "deploymentSuccessRate": deployment_summary["successRate"],
            "totalPayments": payment_summary["kpis"]["totalPayments"],
            "capturedPayments": payment_summary["kpis"]["capturedPayments"],
            "capturedRevenueInr": payment_summary["kpis"]["capturedRevenueInr"],
            "capturedRevenue30dInr": payment_summary["kpis"]["capturedRevenue30dInr"],
            "onboardingRecords": len(onboarding_raw),
            "projectRecords": len(projects_raw),
        },
        "plans": tenant_summary["plans"],
        "verticals": tenant_summary["verticals"],
        "deploymentStatus": deployment_summary["status"],
        "paymentStatus": payment_summary["status"],
        "paymentPlans": payment_summary["plans"],
        "recentDeployments": deployment_summary["recentDeployments"],
        "recentTenants": tenant_summary["recentTenants"],
        "recentPayments": payment_summary["recentPayments"],
        "platformHealth": _platform_health(),
        "dataSources": {
            "tenants": {"table": tenants_table, "count": len(tenants_raw)},
            "deployments": {"table": deployments_table, "count": len(deployments_raw)},
            "payments": {"table": payments_table, "count": len(payments_raw)},
            "onboarding": {"table": onboarding_table, "count": len(onboarding_raw)},
            "projects": {"table": projects_table, "count": len(projects_raw)},
        },
        "biEnabled": True,
    }

    return {
        "updatedAt": summary["updatedAt"],
        "summary": summary,
        "tenants": tenants,
        "deployments": deployments,
        "payments": payments,
        "onboarding": onboarding,
    }
