"""Cumulative plan entitlements and add-on pricing (Launch ⊂ Growth ⊂ Scale)."""

from __future__ import annotations

from typing import Any, Dict, List, Set, Tuple

# API feature keys included in each tier (cumulative: Scale includes Growth includes Launch)
PLAN_BASE_FEATURES: Dict[str, List[str]] = {
    "launch": [
        "auth",
        "analytics",
        "email",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
    ],
    "growth": [
        "auth",
        "analytics",
        "email",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
        "ai_assistant",
        "role_management",
    ],
    "scale": [
        "auth",
        "analytics",
        "email",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
        "inventory",
        "push",
        "api_access",
        "white_label",
        "ai_assistant",
        "role_management",
    ],
}

PLAN_API_MODULES: Dict[str, List[str]] = {
    "launch": [
        "core",
        "auth",
        "analytics",
        "email",
        "services",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
    ],
    "growth": [
        "core",
        "auth",
        "analytics",
        "email",
        "services",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
        "ai_assistant",
        "role_management",
    ],
    "scale": [
        "core",
        "auth",
        "analytics",
        "email",
        "services",
        "payments",
        "booking",
        "crm",
        "whatsapp",
        "maps",
        "inventory",
        "push",
        "white_label",
        "api_access",
    ],
}

# Onboarding UI label → API feature key
UI_FEATURE_MAP: Dict[str, str] = {
    "ai assistant": "ai_assistant",
    "crm": "crm",
    "analytics": "analytics",
    "inventory": "inventory",
    "booking": "booking",
    "payments": "payments",
    "whatsapp": "whatsapp",
    "email": "email",
    "marketing": "crm",
    "maps": "maps",
    "push notifications": "push",
    "role management": "role_management",
}

# Monthly add-on price (INR) when user selects beyond plan entitlement
ADDON_MONTHLY_INR: Dict[str, int] = {
    "inventory": 499,
    "push": 399,
    "api_access": 999,
    "white_label": 1499,
    "marketing": 299,
    "ai_assistant": 199,
    "role_management": 149,
}

UI_ADDON_LABELS: Dict[str, str] = {
    "inventory": "Inventory",
    "push": "Push Notifications",
    "api_access": "API Access",
    "white_label": "White Label",
    "marketing": "Marketing",
    "ai_assistant": "AI Assistant",
    "role_management": "Role Management",
}


def normalize_plan_id(plan_id: str) -> str:
    key = (plan_id or "launch").lower().replace("_monthly", "")
    if key in PLAN_BASE_FEATURES:
        return key
    if key == "enterprise":
        return "scale"
    return "launch"


def plan_included_features(plan_id: str) -> List[str]:
    return list(PLAN_BASE_FEATURES.get(normalize_plan_id(plan_id), PLAN_BASE_FEATURES["launch"]))


def plan_api_modules(plan_id: str) -> List[str]:
    return list(PLAN_API_MODULES.get(normalize_plan_id(plan_id), PLAN_API_MODULES["launch"]))


def ui_features_to_api_keys(ui_features: List[str]) -> List[str]:
    keys: List[str] = []
    for label in ui_features or []:
        mapped = UI_FEATURE_MAP.get(str(label).strip().lower())
        if mapped and mapped not in keys:
            keys.append(mapped)
    return keys


def resolve_entitlements(
    plan_id: str,
    selected_ui_features: List[str] | None = None,
) -> Dict[str, Any]:
    """Merge plan base + user selections; flag paid add-ons."""
    plan = normalize_plan_id(plan_id)
    included = set(plan_included_features(plan))
    selected_keys = set(ui_features_to_api_keys(selected_ui_features or []))
    enabled = included | selected_keys
    addons: List[Dict[str, Any]] = []
    for key in sorted(selected_keys - included):
        price = ADDON_MONTHLY_INR.get(key, 199)
        addons.append(
            {
                "feature": key,
                "label": UI_ADDON_LABELS.get(key, key.replace("_", " ").title()),
                "monthlyInr": price,
                "reason": "Not included in base plan — billed as add-on",
            }
        )
    return {
        "planId": plan,
        "includedFeatures": sorted(included),
        "enabledFeatures": sorted(enabled),
        "addons": addons,
        "addonMonthlyTotalInr": sum(a["monthlyInr"] for a in addons),
        "apiModules": plan_api_modules(plan),
    }


def addon_warnings(selected_ui_features: List[str], plan_id: str) -> List[str]:
    ent = resolve_entitlements(plan_id, selected_ui_features)
    warnings: List[str] = []
    for addon in ent["addons"]:
        warnings.append(
            f"{addon['label']}: +₹{addon['monthlyInr']}/mo (extra — not in {normalize_plan_id(plan_id).title()} plan)"
        )
    return warnings
