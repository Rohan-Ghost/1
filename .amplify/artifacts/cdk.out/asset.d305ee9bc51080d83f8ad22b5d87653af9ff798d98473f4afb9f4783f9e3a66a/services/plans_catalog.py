"""
Authoritative subscription plan catalog.

Amounts are stored in the smallest currency unit (paise for INR).
The payment API must always resolve pricing from this catalog — never
trust client-supplied amounts.
"""

from typing import Any, Dict, Optional

PLANS: Dict[str, Dict[str, Any]] = {
    "launch_monthly": {
        "plan_id": "launch_monthly",
        "catalog_plan_id": "launch",
        "plan_name": "Launch",
        "amount": 149_900,  # ₹1,499.00
        "currency": "INR",
        "billing_period": "monthly",
        "trial_days": 14,
        "active": True,
    },
    "growth_monthly": {
        "plan_id": "growth_monthly",
        "catalog_plan_id": "growth",
        "plan_name": "Growth",
        "amount": 249_900,  # ₹2,499.00
        "currency": "INR",
        "billing_period": "monthly",
        "trial_days": 14,
        "active": True,
    },
    "scale_monthly": {
        "plan_id": "scale_monthly",
        "catalog_plan_id": "scale",
        "plan_name": "Scale",
        "amount": 499_900,  # ₹4,999.00
        "currency": "INR",
        "billing_period": "monthly",
        "trial_days": 14,
        "active": True,
    },
}

_CATALOG_ALIASES = {
    "launch": "launch_monthly",
    "growth": "growth_monthly",
    "scale": "scale_monthly",
}


def normalize_plan_id(plan_id: str) -> str:
    """Accept catalog ids (launch) or billing ids (launch_monthly)."""
    if not plan_id:
        return ""
    normalized = plan_id.strip().lower()
    if normalized in PLANS:
        return normalized
    if normalized in _CATALOG_ALIASES:
        return _CATALOG_ALIASES[normalized]
    if not normalized.endswith("_monthly"):
        candidate = f"{normalized}_monthly"
        if candidate in PLANS:
            return candidate
    return normalized


def get_plan(plan_id: str) -> Optional[Dict[str, Any]]:
    """Return a plan record or None if unknown/inactive."""
    normalized = normalize_plan_id(plan_id)
    plan = PLANS.get(normalized)
    if not plan or not plan.get("active", True):
        return None
    return dict(plan)


def list_active_plans() -> list:
    return [dict(plan) for plan in PLANS.values() if plan.get("active", True)]
