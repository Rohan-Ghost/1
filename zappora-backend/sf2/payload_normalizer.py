"""Normalize legacy onboarding deploy payloads for SF2 pipeline."""

from __future__ import annotations

from typing import Any, Dict, List

FEATURE_ALIASES = {
    "ai assistant": "ai_assistant",
    "ai": "ai_assistant",
    "analytics": "analytics",
    "payments": "payments",
    "email": "email",
    "booking": "booking",
    "inventory": "inventory",
    "whatsapp": "whatsapp",
    "crm": "crm",
    "maps": "maps",
    "marketing": "marketing",
    "push notifications": "push",
    "push": "push",
    "role management": "role_management",
    "api access": "api_access",
    "white-label": "white_label",
    "white label": "white_label",
}


def normalize_features(features: List[str]) -> List[str]:
    normalized: List[str] = []
    for feature in features or []:
        key = str(feature).strip().lower()
        mapped = FEATURE_ALIASES.get(key, key.replace(" ", "_"))
        if mapped and mapped not in normalized:
            normalized.append(mapped)
    return normalized


def normalize_deploy_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Map onboarding / api_deploy payload shape to SF2 project config."""
    plan_obj = payload.get("plan") or {}
    workspace = payload.get("workspace") or {}
    preview = payload.get("preview") or {}
    primary_app = workspace.get("primaryApp") or {}

    plan_id = (
        payload.get("planId")
        or plan_obj.get("catalogPlanId")
        or str(plan_obj.get("planId", "")).replace("_monthly", "")
        or "launch"
    )

    app_name = (
        payload.get("appName")
        or preview.get("appName")
        or primary_app.get("name")
        or workspace.get("workspaceName")
        or workspace.get("businessName")
        or "App"
    )

    prompt = (
        payload.get("prompt")
        or preview.get("prompt")
        or primary_app.get("prompt")
        or ""
    )

    platforms = list(payload.get("platforms") or ["web"])
    features = normalize_features(payload.get("features") or [])

    payment = payload.get("payment") or payload.get("billing") or {}
    payment_verified = bool(
        payload.get("paymentVerified")
        or payload.get("source") in ("api_deploy", "razorpay_webhook", "billing_webhook", "project_record")
        or str(payment.get("paymentStatus", "")).lower() in ("completed", "captured", "paid", "success")
    )

    org = dict(payload.get("organization") or {})
    biz_cfg = preview.get("businessConfiguration") or workspace.get("businessConfiguration") or {}
    owner_email = (
        org.get("email")
        or payload.get("ownerEmail")
        or workspace.get("ownerEmail")
        or workspace.get("email")
        or biz_cfg.get("email")
        or (payload.get("user") or {}).get("email")
        or ""
    )
    if owner_email:
        org["email"] = str(owner_email).strip().lower()
    if biz_cfg and not payload.get("businessConfiguration"):
        payload = {**payload, "businessConfiguration": biz_cfg}

    return {
        **payload,
        "paymentVerified": payment_verified,
        "planId": plan_id,
        "appName": app_name,
        "prompt": prompt,
        "platforms": platforms,
        "features": features,
        "workspace": workspace,
        "organization": org,
        "ownerEmail": org.get("email") or payload.get("ownerEmail"),
        "domain": payload.get("domain") or {},
        "preview": preview,
        "developerAccounts": payload.get("developerAccounts") or {},
        "businessCategory": (
            workspace.get("businessCategory")
            or preview.get("businessConfiguration", {}).get("businessCategory")
            or ""
        ),
        "project_id": payload.get("project_id") or primary_app.get("appId") or workspace.get("workspaceId"),
        "user_id": payload.get("user_id") or workspace.get("tenantId") or workspace.get("workspaceId"),
    }
