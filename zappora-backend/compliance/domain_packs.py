"""Compliance zone routing — supported verticals only (finance/government/gaming removed)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Tuple

from compliance.vertical_governance import (
    UNSUPPORTED_VERTICALS,
    apply_vertical_governance,
    governance_for_vertical,
)

ZONE_ORDER = {"A": 1, "B": 2}

# Supported verticals — Zone A default; healthcare requires Scale plan (Zone B controls).
DOMAIN_ZONE_MAP = {
    "retail": "A",
    "fitness": "A",
    "beauty": "A",
    "food": "A",
    "services": "A",
    "business": "A",
    "education": "A",
    "field": "A",
    "real_estate": "A",
    "allowed": "A",
    "healthcare": "B",
}

ZONE_PACKS = {
    "A": ["SOC2", "GDPR"],
    "B": ["SOC2", "GDPR", "HIPAA-ready"],
}

ZONE_CONTROLS = {
    "A": ["encryption-at-rest", "audit-logging", "cookie-consent"],
    "B": ["encryption-at-rest", "audit-logging", "cookie-consent", "minimum-necessary-access", "consent-capture"],
}


def classify_vertical(prompt: str, business_category: str = "") -> str:
    """Classify business vertical from prompt and category."""
    text = f"{prompt} {business_category}".lower()

    # Unsupported — detect early for clear rejection
    if any(x in text for x in ["government", "gov", "public sector", "municipal", "federal", "sovereign"]):
        return "government"
    if any(x in text for x in ["betting", "casino", "gambling", "gaming", "lottery"]):
        return "gaming"
    if any(x in text for x in ["trading", "stock", "crypto", "loan", "bank", "finance", "fintech", "insurance broker"]):
        return "finance"
    if any(x in text for x in ["law firm", "legal practice", "attorney", "litigation"]):
        return "legal"

    if any(x in text for x in ["hospital", "clinic", "healthcare", "medical", "patient", "doctor", "diagnostic"]):
        return "healthcare"
    if any(x in text for x in ["real estate", "property", "realtor", "brokerage", "rera"]):
        return "real_estate"
    if any(x in text for x in ["salon", "spa", "beauty", "cosmetic", "wellness"]):
        return "beauty"
    if any(x in text for x in ["gym", "fitness", "yoga", "workout", "crossfit"]):
        return "fitness"
    if any(x in text for x in ["restaurant", "food", "cafe", "bakery", "kitchen", "catering"]):
        return "food"
    if any(x in text for x in ["shop", "store", "retail", "ecommerce", "catalog"]):
        return "retail"
    if any(x in text for x in ["school", "education", "coaching", "academy", "course", "lms"]):
        return "education"
    if any(x in text for x in ["plumber", "hvac", "technician", "field service", "dispatch", "repair crew"]):
        return "field"
    if any(x in text for x in ["consulting", "professional service", "b2b", "agency"]):
        return "business"

    category = business_category.lower().strip()
    category_map = {
        "beauty & wellness": "beauty",
        "food & beverage": "food",
        "professional services": "business",
        "real estate": "real_estate",
        "field services": "field",
    }
    if category in category_map:
        return category_map[category]
    if category in DOMAIN_ZONE_MAP:
        return category
    return "allowed"


def zone_for_vertical(vertical: str) -> str:
    if vertical in UNSUPPORTED_VERTICALS:
        return "unsupported"
    return DOMAIN_ZONE_MAP.get(vertical, "A")


def assert_vertical_supported(vertical: str) -> None:
    vertical = (vertical or "allowed").lower()
    if vertical in UNSUPPORTED_VERTICALS:
        raise VerticalNotSupportedError(
            vertical,
            (
                f"The '{vertical}' category is not supported on Zappora. "
                "Choose Beauty, Fitness, Food, Retail, Education, Field Services, "
                "Healthcare, Real Estate, or Professional Services."
            ),
        )


def route_compliance(
    prompt: str,
    plan_max_zone: str,
    business_category: str = "",
    plan_id: str = "",
) -> Dict[str, Any]:
    """
    Route domain to compliance zone. Rejects unsupported verticals.
    Healthcare requires Scale (Zone B); all others deploy on Launch/Growth (Zone A).
    """
    vertical = classify_vertical(prompt, business_category)
    assert_vertical_supported(vertical)

    required_zone = zone_for_vertical(vertical)
    plan_zone_rank = ZONE_ORDER.get(plan_max_zone.upper(), 1)
    required_rank = ZONE_ORDER.get(required_zone, 1)

    if required_rank > plan_zone_rank:
        raise UpgradeRequiredError(
            vertical=vertical,
            required_zone=required_zone,
            plan_max_zone=plan_max_zone,
            message=(
                f"Domain '{vertical}' requires compliance Zone {required_zone}. "
                f"Your plan supports up to Zone {plan_max_zone}. Please upgrade to Scale."
            ),
        )

    gov = governance_for_vertical(vertical)
    packs = list(dict.fromkeys(ZONE_PACKS.get(required_zone, ZONE_PACKS["A"]) + gov.get("packs", [])))
    controls = list(dict.fromkeys(ZONE_CONTROLS.get(required_zone, ZONE_CONTROLS["A"]) + gov.get("controls", [])))

    result = {
        "vertical": vertical,
        "zone": required_zone,
        "packs": packs,
        "controls": controls,
        "governance": {
            "dataRetentionDays": gov.get("dataRetentionDays", 365),
        },
    }
    return apply_vertical_governance(result, plan_id or "launch")


def check_plan_upgrade_required(
    prompt: str,
    plan_id: str,
    plan_max_zone: str,
    business_category: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    """Returns (upgrade_required, details) for SF1 pre-payment checks."""
    vertical = classify_vertical(prompt, business_category)
    try:
        assert_vertical_supported(vertical)
    except VerticalNotSupportedError as exc:
        return True, {
            "error": "vertical_not_supported",
            "message": exc.message,
            "vertical": exc.vertical,
        }

    try:
        compliance = route_compliance(prompt, plan_max_zone, business_category, plan_id)
        return False, compliance
    except UpgradeRequiredError as exc:
        return True, {
            "error": "upgrade_required",
            "message": exc.message,
            "vertical": exc.vertical,
            "requiredZone": exc.required_zone,
            "planMaxZone": exc.plan_max_zone,
            "suggestedPlan": _suggest_plan_for_zone(exc.required_zone),
        }


def _suggest_plan_for_zone(zone: str) -> str:
    if zone == "B":
        return "scale"
    return "growth"


class UpgradeRequiredError(Exception):
    def __init__(self, vertical: str, required_zone: str, plan_max_zone: str, message: str):
        self.vertical = vertical
        self.required_zone = required_zone
        self.plan_max_zone = plan_max_zone
        self.message = message
        super().__init__(message)


class VerticalNotSupportedError(Exception):
    def __init__(self, vertical: str, message: str):
        self.vertical = vertical
        self.message = message
        super().__init__(message)


class ComplianceNotImplementedError(Exception):
    """Legacy — retained for orchestrator compatibility; no longer blocks supported verticals."""

    def __init__(self, vertical: str, zone: str, message: str):
        self.vertical = vertical
        self.zone = zone
        self.message = message
        super().__init__(message)


def assert_vertical_deployable(vertical: str, zone: str) -> None:
    """All supported verticals are deployable when plan zone requirements are met."""
    vertical = (vertical or "allowed").lower()
    assert_vertical_supported(vertical)
    # Healthcare deploys with in-platform HIPAA-ready controls (audit, consent) — no external flag required.
    if vertical == "healthcare" and os.environ.get("SF2_HEALTHCARE_DISABLED", "").lower() in ("1", "true", "yes"):
        raise ComplianceNotImplementedError(
            vertical,
            zone,
            "Healthcare deployments are temporarily disabled on this environment.",
        )
