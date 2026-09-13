"""Per-vertical compliance governance — applied at deploy and runtime (supported verticals only)."""

from __future__ import annotations

from typing import Any, Dict, List

# Finance, government, and gaming are not supported on Zappora.
UNSUPPORTED_VERTICALS = frozenset({"finance", "government", "gaming", "legal"})

SUPPORTED_VERTICALS = frozenset(
    {
        "beauty",
        "fitness",
        "food",
        "retail",
        "education",
        "field",
        "business",
        "healthcare",
        "real_estate",
        "services",
        "allowed",
    }
)

VERTICAL_GOVERNANCE: Dict[str, Dict[str, Any]] = {
    "beauty": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "appointment-records"],
        "packs": ["SOC2", "GDPR", "consumer-protection"],
        "dataRetentionDays": 365,
    },
    "fitness": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "health-disclaimer"],
        "packs": ["SOC2", "GDPR"],
        "dataRetentionDays": 365,
    },
    "food": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "allergen-disclosure", "fssai-ready"],
        "packs": ["SOC2", "GDPR", "food-safety"],
        "dataRetentionDays": 180,
    },
    "retail": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "returns-policy"],
        "packs": ["SOC2", "GDPR", "consumer-protection"],
        "dataRetentionDays": 730,
    },
    "education": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "student-records"],
        "packs": ["SOC2", "GDPR"],
        "dataRetentionDays": 1095,
    },
    "field": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "job-site-access"],
        "packs": ["SOC2", "GDPR"],
        "dataRetentionDays": 365,
    },
    "business": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent"],
        "packs": ["SOC2", "GDPR"],
        "dataRetentionDays": 365,
    },
    "healthcare": {
        "controls": [
            "encryption-at-rest",
            "audit-logging",
            "cookie-consent",
            "minimum-necessary-access",
            "consent-capture",
            "phi-audit-trail",
        ],
        "packs": ["SOC2", "GDPR", "HIPAA-ready"],
        "dataRetentionDays": 2555,
        "requiresScalePlan": True,
    },
    "real_estate": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent", "kyc-ready"],
        "packs": ["SOC2", "GDPR", "rera-ready"],
        "dataRetentionDays": 1095,
    },
    "allowed": {
        "controls": ["encryption-at-rest", "audit-logging", "cookie-consent"],
        "packs": ["SOC2", "GDPR"],
        "dataRetentionDays": 365,
    },
}


def governance_for_vertical(vertical: str) -> Dict[str, Any]:
    key = (vertical or "allowed").lower()
    if key in UNSUPPORTED_VERTICALS:
        return {}
    return VERTICAL_GOVERNANCE.get(key, VERTICAL_GOVERNANCE["allowed"])


def apply_vertical_governance(compliance: Dict[str, Any], plan_id: str = "launch") -> Dict[str, Any]:
    """Merge domain-specific controls into compliance routing result."""
    vertical = (compliance.get("vertical") or "allowed").lower()
    gov = governance_for_vertical(vertical)
    if not gov:
        return compliance
    merged = dict(compliance)
    merged["controls"] = list(dict.fromkeys(list(compliance.get("controls") or []) + gov.get("controls", [])))
    merged["packs"] = list(dict.fromkeys(list(compliance.get("packs") or []) + gov.get("packs", [])))
    merged["governance"] = {
        "dataRetentionDays": gov.get("dataRetentionDays", 365),
        "requiresScalePlan": gov.get("requiresScalePlan", False),
    }
    if gov.get("requiresScalePlan") and plan_id.lower() in ("launch", "growth"):
        merged["healthcarePlanNote"] = "Healthcare apps require Scale plan for HIPAA-ready controls."
    return merged
