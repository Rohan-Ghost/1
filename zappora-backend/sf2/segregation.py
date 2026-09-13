"""Plan and feature segregation router."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from compliance.domain_packs import route_compliance
from services.plan_entitlements import normalize_plan_id, resolve_entitlements, ui_features_to_api_keys

SCHEMA_ROOT = Path(__file__).resolve().parents[1] / "schema"


def load_plans_catalog() -> Dict[str, Any]:
    plans_path = SCHEMA_ROOT / "plans.json"
    with plans_path.open(encoding="utf-8") as handle:
        return json.load(handle)


def get_plan_entitlements(plan_id: str) -> Dict[str, Any]:
    """Resolve plan entitlements from schema/plans.json."""
    catalog = load_plans_catalog()
    plans = catalog.get("plans", {})
    normalized = normalize_plan_id(plan_id)
    plan = plans.get(normalized)
    if not plan:
        raise ValueError(f"Unknown plan: {plan_id}")
    return dict(plan)


def segregate_by_plan_and_features(project: Dict[str, Any]) -> Dict[str, Any]:
    """
    Route project by plan entitlements and validate feature access.
    Launch, Growth, and Scale all include core ops (payments test, booking, maps, etc.).
    User-selected features beyond plan base are flagged as billable add-ons.
    """
    plan_id = project.get("planId") or project.get("plan_id") or "launch"
    plan = get_plan_entitlements(plan_id)

    requested_platforms = project.get("platforms") or plan["platforms"]
    allowed_platforms = set(plan["platforms"])
    platforms = [p for p in requested_platforms if p in allowed_platforms]
    if not platforms:
        platforms = list(plan["platforms"])

    ui_features = project.get("features") or []
    if ui_features and isinstance(ui_features[0], str) and ui_features[0][0].isupper():
        entitlement = resolve_entitlements(plan_id, ui_features)
    else:
        entitlement = resolve_entitlements(plan_id, [])
        if ui_features:
            entitlement["enabledFeatures"] = list(set(entitlement["enabledFeatures"]) | set(ui_features))

    enabled_features = entitlement["enabledFeatures"]

    prompt = project.get("prompt", "")
    category = project.get("businessCategory") or project.get("business_category", "")
    try:
        compliance = route_compliance(
            prompt,
            plan.get("maxComplianceZone", "A"),
            category,
            plan_id,
        )
    except Exception as exc:
        from compliance.domain_packs import VerticalNotSupportedError

        if isinstance(exc, VerticalNotSupportedError):
            compliance = {
                "vertical": exc.vertical,
                "zone": "unsupported",
                "error": exc.message,
                "packs": [],
                "controls": [],
            }
        else:
            raise

    return {
        "plan": plan,
        "platforms": platforms,
        "features": enabled_features,
        "includedFeatures": entitlement["includedFeatures"],
        "addons": entitlement["addons"],
        "addonMonthlyTotalInr": entitlement["addonMonthlyTotalInr"],
        "compliance": compliance,
        "uiTier": plan.get("uiTier"),
        "scaleProfile": plan.get("scaleProfile"),
        "signing": plan.get("signing"),
        "isolation": plan.get("isolation"),
    }
