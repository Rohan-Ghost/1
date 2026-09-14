"""Verticals blocked from deploy — regulated or not yet offered."""

from __future__ import annotations

from typing import FrozenSet

# Finance, government, gaming, legal practice, and healthcare are blocked platform-wide.
# Healthcare may reopen on Enterprise after legal/compliance review (see docs/ZAPPORA_90_DAY_EXECUTION.md).
BLOCKED_VERTICALS: FrozenSet[str] = frozenset(
    {
        "finance",
        "fintech",
        "government",
        "gaming",
        "legal",
        "healthcare",
        "clinic",
        "medical",
    }
)

SUPPORTED_VERTICAL_LABELS = (
    "Beauty & Wellness",
    "Fitness",
    "Food & Beverage",
    "Retail",
    "Education",
    "Field Services",
    "Real Estate",
    "Professional Services",
)


def blocked_vertical_message(vertical: str) -> str:
    v = (vertical or "unknown").replace("_", " ")
    return (
        f"The '{v}' category is not available on Zappora. "
        f"Supported categories: {', '.join(SUPPORTED_VERTICAL_LABELS)}. "
        "Healthcare, finance, government, gaming, and legal apps are blocked until a future Enterprise release."
    )


def is_vertical_blocked(vertical: str) -> bool:
    return (vertical or "").lower().strip() in BLOCKED_VERTICALS
