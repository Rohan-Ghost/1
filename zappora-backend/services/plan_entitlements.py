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

# All valid API feature keys (plan base + paid add-ons)
ALL_API_FEATURE_KEYS: Set[str] = set(ADDON_MONTHLY_INR.keys())
for _plan_feats in PLAN_BASE_FEATURES.values():
    ALL_API_FEATURE_KEYS.update(_plan_feats)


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
    """Map onboarding UI labels or raw API feature keys to canonical feature keys."""
    keys: List[str] = []
    for label in ui_features or []:
        raw = str(label).strip().lower().replace(" ", "_")
        mapped = UI_FEATURE_MAP.get(str(label).strip().lower()) or UI_FEATURE_MAP.get(raw.replace("_", " "))
        candidate = mapped or raw
        if candidate in ALL_API_FEATURE_KEYS and candidate not in keys:
            keys.append(candidate)
    return keys


def addon_features_from_project(project: Dict[str, Any]) -> List[str]:
    """Extract paid add-on feature keys from checkout payload."""
    extras: List[str] = []
    for addon in project.get("addons") or []:
        if not isinstance(addon, dict):
            continue
        label = str(addon.get("feature") or addon.get("label") or "").strip()
        if not label:
            continue
        mapped = UI_FEATURE_MAP.get(label.lower()) or label.lower().replace(" ", "_")
        if mapped in ALL_API_FEATURE_KEYS and mapped not in extras:
            extras.append(mapped)
    return extras


def merge_project_features(project: Dict[str, Any], ir_features: List[str] | None = None) -> List[str]:
    """Combine IR/features[] with add-ons so paid modules are entitled at provision time."""
    combined: List[str] = []
    for source in (project.get("features") or [], ir_features or [], addon_features_from_project(project)):
        for item in source:
            key = ui_features_to_api_keys([item])
            for k in key:
                if k not in combined:
                    combined.append(k)
    return combined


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
    api_modules = set(plan_api_modules(plan))
    feature_module_map = {
        "push": "push",
        "role_management": "role_management",
        "inventory": "inventory",
        "ai_assistant": "ai_assistant",
        "api_access": "api_access",
        "white_label": "white_label",
    }
    for key in enabled:
        module = feature_module_map.get(key)
        if module:
            api_modules.add(module)

    return {
        "planId": plan,
        "includedFeatures": sorted(included),
        "enabledFeatures": sorted(enabled),
        "addons": addons,
        "addonMonthlyTotalInr": sum(a["monthlyInr"] for a in addons),
        "apiModules": sorted(api_modules),
    }


def addon_warnings(selected_ui_features: List[str], plan_id: str) -> List[str]:
    ent = resolve_entitlements(plan_id, selected_ui_features)
    warnings: List[str] = []
    for addon in ent["addons"]:
        warnings.append(
            f"{addon['label']}: +₹{addon['monthlyInr']}/mo (extra — not in {normalize_plan_id(plan_id).title()} plan)"
        )
    return warnings
