"""
Policy engine — compliance zone classification (no hard blocks).

Re-exports compliance routing for backward compatibility with preview routes.
"""

from compliance.domain_packs import (
    UpgradeRequiredError,
    check_plan_upgrade_required,
    classify_vertical,
    route_compliance,
    zone_for_vertical,
)


def classify_domain(prompt: str) -> str:
    """Legacy classifier — returns vertical name for preview routes."""
    return classify_vertical(prompt)


def classify_compliance(prompt: str, plan_max_zone: str = "A", business_category: str = "") -> dict:
    """Route to compliance zone without blocking."""
    return route_compliance(prompt, plan_max_zone, business_category)
