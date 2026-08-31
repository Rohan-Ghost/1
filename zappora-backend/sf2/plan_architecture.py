"""Plan-tier production architecture — Launch, Growth, Scale."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

CONFIG_PATH = Path(__file__).resolve().parents[2] / "config" / "plan-architecture.json"


@lru_cache(maxsize=1)
def load_plan_architecture_catalog() -> Dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        return json.load(handle)


def normalize_plan_id(plan_id: str) -> str:
    key = (plan_id or "launch").lower().replace("_monthly", "")
    if key in ("launch", "growth", "scale"):
        return key
    if key == "enterprise":
        return "scale"
    return "launch"


def get_plan_architecture(plan_id: str) -> Dict[str, Any]:
    """Return full architecture profile for launch | growth | scale."""
    catalog = load_plan_architecture_catalog()
    key = normalize_plan_id(plan_id)
    plan = dict(catalog["plans"][key])
    plan["_catalog"] = {
        "region": catalog.get("region"),
        "accountId": catalog.get("accountId"),
        "platformApiId": catalog.get("platformApiId"),
        "platformApiBaseUrl": catalog.get("platformApiBaseUrl"),
    }
    plan["tenantApiBaseUrl"] = resolve_tenant_api_base_url(plan)
    plan["hostingConfig"] = resolve_hosting_config(plan)
    return plan


def resolve_tenant_api_base_url(plan_arch: Dict[str, Any]) -> str:
    """Plan-specific tenant API Gateway base URL (not platform billing API)."""
    api_gw = plan_arch.get("apiGateway") or {}
    env_key = api_gw.get("envVar", "")
    if env_key:
        from_env = os.environ.get(env_key, "").strip().rstrip("/")
        if from_env:
            return from_env
    api_id = api_gw.get("apiId") or os.environ.get(f"{plan_arch['tier'].upper()}_TENANT_API_ID", "")
    if api_id:
        region = os.environ.get("AWS_REGION", "us-east-1")
        return f"https://{api_id}.execute-api.{region}.amazonaws.com/api/v1/apps"
    return (api_gw.get("defaultBaseUrl") or "").rstrip("/")


def resolve_hosting_config(plan_arch: Dict[str, Any]) -> Dict[str, Any]:
    hosting = dict(plan_arch.get("hosting") or {})
    hosting["amplifyAppId"] = (
        os.environ.get(f"{plan_arch['tier'].upper()}_AMPLIFY_APP_ID")
        or os.environ.get("AMPLIFY_APP_ID")
        or hosting.get("amplifyAppId", "")
    )
    return hosting


def plan_supports_module(plan_arch: Dict[str, Any], module: str) -> bool:
    modules = {m.lower() for m in plan_arch.get("apiModules") or []}
    return module.lower() in modules


def plan_features(plan_arch: Dict[str, Any]) -> List[str]:
    return list(plan_arch.get("features") or [])


def build_architecture_context(plan_id: str, platforms: List[str]) -> Dict[str, Any]:
    arch = get_plan_architecture(plan_id)
    selected = [p.lower() for p in platforms or arch.get("platforms", ["web"])]
    return {
        "planId": arch["planId"],
        "tier": arch["tier"],
        "displayName": arch["displayName"],
        "scaleProfile": arch["scaleProfile"],
        "complianceZone": arch["complianceZone"],
        "isolation": arch["isolation"],
        "platforms": selected,
        "features": plan_features(arch),
        "apiModules": arch.get("apiModules", []),
        "tenantApiBaseUrl": arch["tenantApiBaseUrl"],
        "apiGateway": arch.get("apiGateway", {}),
        "hosting": arch.get("hostingConfig", {}),
        "dynamodb": arch.get("dynamodb", {}),
        "mobile": arch.get("mobile", {}),
        "observability": arch.get("observability", {}),
        "catalog": arch.get("_catalog", {}),
    }
