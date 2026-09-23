#!/usr/bin/env python3
"""Audit supported verticals: seeds, packages, domain-pack nav, and quality-gate validators."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "zappora-backend"
sys.path.insert(0, str(BACKEND))

from compliance.blocked_verticals import SUPPORTED_VERTICAL_LABELS, is_vertical_blocked
from compliance.domain_packs import classify_vertical
from sf2.vertical_quality_gate import VERTICAL_VALIDATORS
from tenant_runtime.seed_data import VERTICAL_PACKAGES, VERTICAL_SEEDS, seeds_for_vertical

DOMAIN_PACKS_JS = ROOT / "frontend" / "runtime" / "production-domain-packs.js"

LABEL_TO_KEY = {
    "Beauty & Wellness": "beauty",
    "Fitness": "fitness",
    "Food & Beverage": "food",
    "Retail": "retail",
    "Education": "education",
    "Field Services": "field",
    "Real Estate": "real_estate",
    "Professional Services": "business",
}


def _pack_ids_in_js() -> set[str]:
    text = DOMAIN_PACKS_JS.read_text(encoding="utf-8")
    ids = set(re.findall(r"\bid:\s*'([a-z_]+)'", text))
    return ids


def main() -> int:
    failures: list[str] = []
    warnings: list[str] = []

    for label in SUPPORTED_VERTICAL_LABELS:
        key = LABEL_TO_KEY.get(label, label.lower().replace(" ", "_"))
        if is_vertical_blocked(key):
            failures.append(f"{label} ({key}) is blocked but listed as supported")
            continue
        seeds = seeds_for_vertical(key, "Readiness Test", "owner@example.com")
        services = [s for s in seeds if s.get("entity_type") == "SERVICE"]
        packages = [s for s in seeds if s.get("entity_type") == "PACKAGE"]
        if not services and key not in VERTICAL_SEEDS:
            failures.append(f"{key}: no services in seeds_for_vertical")
        elif not services:
            failures.append(f"{key}: VERTICAL_SEEDS missing or empty services")
        if key in ("beauty", "fitness", "food", "retail", "education", "field", "real_estate", "business"):
            if not packages:
                failures.append(f"{key}: no PACKAGE entities in seed (membership/pricing)")
        classified = classify_vertical(f"{label} business app", label)
        if classified in ("allowed",) and key not in ("business",):
            warnings.append(f"{label}: classify_vertical returned 'allowed' — check category_map")
        validator_key = classified if classified in VERTICAL_VALIDATORS else key
        if validator_key not in VERTICAL_VALIDATORS and key not in VERTICAL_VALIDATORS:
            failures.append(f"{key}: no entry in VERTICAL_VALIDATORS (classified={classified})")

    pack_ids = _pack_ids_in_js()
    for label, key in LABEL_TO_KEY.items():
        if key not in pack_ids and key != "business":
            warnings.append(f"domain pack id '{key}' not found in production-domain-packs.js")

    for pkg_key in VERTICAL_PACKAGES:
        if pkg_key not in VERTICAL_SEEDS and pkg_key not in ("gym",):
            warnings.append(f"VERTICAL_PACKAGES has '{pkg_key}' but no matching VERTICAL_SEEDS key")

    report = {
        "supported": list(SUPPORTED_VERTICAL_LABELS),
        "validators": sorted(VERTICAL_VALIDATORS.keys()),
        "packageVerticals": sorted(VERTICAL_PACKAGES.keys()),
        "failures": failures,
        "warnings": warnings,
    }
    print(json.dumps(report, indent=2))
    if failures:
        print(f"\nFAILED ({len(failures)}):", file=sys.stderr)
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print("\nOK — all supported verticals have seeds, packages, and validators.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
