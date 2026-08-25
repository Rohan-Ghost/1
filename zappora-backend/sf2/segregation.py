"""Plan and feature segregation router."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from compliance.domain_packs import route_compliance

SCHEMA_ROOT = Path(__file__).resolve().parents[1] / "schema"


def load_plans_catalog() -> Dict[str, Any]:
    plans_path = SCHEMA_ROOT / "plans.json"
    with plans_path.open(encoding="utf-8") as handle:
        return json.load(handle)


def get_plan_entitlements(plan_id: str) -> Dict[str, Any]:
    """Resolve plan entitlements from schema/plans.json."""
    catalog = load_plans_catalog()
    plans = catalog.get("plans", {})
    normalized = plan_id.lower().replace("_monthly", "")
    plan = plans.get(normalized)
    if not plan:
        raise ValueError(f"Unknown plan: {plan_id}")
    return dict(plan)


def segregate_by_plan_and_features(project: Dict[str, Any]) -> Dict[str, Any]:
    """
    Route project by plan entitlements and validate feature access.
    Launch and Growth both support web, ios, android.
    """
    plan_id = project.get("planId") or project.get("plan_id") or "launch"
    plan = get_plan_entitlements(plan_id)

    requested_platforms = project.get("platforms") or plan["platforms"]
    allowed_platforms = set(plan["platforms"])
    platforms = [p for p in requested_platforms if p in allowed_platforms]
    if not platforms:
        platforms = list(plan["platforms"])

    requested_features = project.get("features") or []
    plan_features = plan.get("features") or []
    if "all" in plan_features:
        enabled_features = requested_features or plan_features
    else:
        plan_feature_set = {f.lower() for f in plan_features}
        enabled_features = [f for f in requested_features if f.lower() in plan_feature_set]
        if not enabled_features:
            enabled_features = list(plan_features)

    prompt = project.get("prompt", "")
    category = project.get("businessCategory") or project.get("business_category", "")
    compliance = route_compliance(
        prompt,
        plan.get("maxComplianceZone", "A"),
        category,
    )

    return {
        "plan": plan,
        "platforms": platforms,
        "features": enabled_features,
        "compliance": compliance,
        "uiTier": plan.get("uiTier"),
        "scaleProfile": plan.get("scaleProfile"),
        "signing": plan.get("signing"),
        "isolation": plan.get("isolation"),
    }
