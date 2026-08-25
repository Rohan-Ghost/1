"""Compliance zone routing — routes domains to Zone A/B/C without blocking."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

ZONE_ORDER = {"A": 1, "B": 2, "C": 3}

DOMAIN_ZONE_MAP = {
    "retail": "A",
    "fitness": "A",
    "beauty": "A",
    "food": "A",
    "services": "A",
    "allowed": "A",
    "finance": "B",
    "gaming": "B",
    "healthcare": "B",
    "government": "C",
}

ZONE_PACKS = {
    "A": ["SOC2", "GDPR"],
    "B": ["PCI-DSS", "HIPAA", "responsible-gaming"],
    "C": ["FedRAMP", "data-residency", "sovereign-cloud"],
}

ZONE_CONTROLS = {
    "A": ["encryption-at-rest", "audit-logging", "cookie-consent"],
    "B": ["encryption-at-rest", "audit-logging", "pci-tokenization", "hipaa-baa-ready"],
    "C": ["encryption-at-rest", "dedicated-kms", "cross-border-restrictions", "fedramp-controls"],
}


def classify_vertical(prompt: str, business_category: str = "") -> str:
    """Classify business vertical from prompt and category."""
    text = f"{prompt} {business_category}".lower()

    if any(x in text for x in ["government", "gov", "public sector", "municipal", "federal"]):
        return "government"
    if any(x in text for x in ["hospital", "clinic", "healthcare", "medical", "patient", "hipaa"]):
        return "healthcare"
    if any(x in text for x in ["betting", "casino", "gambling", "gaming"]):
        return "gaming"
    if any(x in text for x in ["trading", "stock", "crypto", "loan", "bank", "finance", "fintech"]):
        return "finance"
    if any(x in text for x in ["salon", "spa", "beauty", "cosmetic"]):
        return "beauty"
    if any(x in text for x in ["gym", "fitness", "yoga", "workout"]):
        return "fitness"
    if any(x in text for x in ["restaurant", "food", "cafe", "bakery"]):
        return "food"
    if any(x in text for x in ["shop", "store", "retail", "ecommerce"]):
        return "retail"

    category = business_category.lower().strip()
    if category in DOMAIN_ZONE_MAP:
        return category
    return "allowed"


def zone_for_vertical(vertical: str) -> str:
    return DOMAIN_ZONE_MAP.get(vertical, "A")


def route_compliance(
    prompt: str,
    plan_max_zone: str,
    business_category: str = "",
) -> Dict[str, Any]:
    """
    Route domain to compliance zone. Does NOT block — returns zone assignment.
    If vertical requires higher zone than plan allows, raises UpgradeRequiredError.
    """
    vertical = classify_vertical(prompt, business_category)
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
                f"Your plan supports up to Zone {plan_max_zone}. Please upgrade."
            ),
        )

    effective_zone = required_zone
    packs = list(ZONE_PACKS.get(effective_zone, ZONE_PACKS["A"]))
    if vertical == "healthcare" and "HIPAA" not in packs:
        packs.append("HIPAA")
    if vertical == "gaming" and "responsible-gaming" not in packs:
        packs.append("responsible-gaming")

    return {
        "vertical": vertical,
        "zone": effective_zone,
        "packs": packs,
        "controls": ZONE_CONTROLS.get(effective_zone, ZONE_CONTROLS["A"]),
    }


def check_plan_upgrade_required(
    prompt: str,
    plan_id: str,
    plan_max_zone: str,
    business_category: str = "",
) -> Tuple[bool, Dict[str, Any]]:
    """Returns (upgrade_required, details) for SF1 pre-payment checks."""
    try:
        compliance = route_compliance(prompt, plan_max_zone, business_category)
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
    if zone == "C":
        return "enterprise"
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
