"""Vertical L3 nav parity — customer roles must not borrow gym/salon nav."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKS_FILE = ROOT / "frontend" / "runtime" / "production-domain-packs.js"


def _pack_block(vertical_key: str) -> str:
    text = PACKS_FILE.read_text(encoding="utf-8")
    pattern = rf"{re.escape(vertical_key)}:\s*\{{"
    match = re.search(pattern, text)
    if not match:
        raise AssertionError(f"Pack block not found: {vertical_key}")
    start = match.start()
    depth = 0
    for i in range(match.end() - 1, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start : i + 1]
    raise AssertionError(f"Unclosed pack block: {vertical_key}")


class TestVerticalNavParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PACKS_FILE.exists():
            raise unittest.SkipTest("production-domain-packs.js missing")

    def test_food_customer_not_beauty_nav(self):
        block = _pack_block("'Food & Beverage'")
        self.assertIn("customer: FOOD_CUSTOMER_NAV", block)
        self.assertNotIn("customer: BEAUTY_CUSTOMER_NAV", block)

    def test_retail_customer_not_gym_nav(self):
        block = _pack_block("Retail")
        self.assertIn("customer: RETAIL_CUSTOMER_NAV", block)
        self.assertNotIn("customer: CUSTOMER_NAV", block)

    def test_education_customer_dedicated_nav(self):
        block = _pack_block("Education")
        self.assertIn("customer: EDUCATION_CUSTOMER_NAV", block)
        self.assertNotIn("customer: CUSTOMER_NAV", block)

    def test_field_customer_dedicated_nav(self):
        block = _pack_block("'Field Services'")
        self.assertIn("customer: FIELD_CUSTOMER_NAV", block)

    def test_real_estate_customer_dedicated_nav(self):
        block = _pack_block("'Real Estate'")
        self.assertIn("customer: REAL_ESTATE_CUSTOMER_NAV", block)

    def test_healthcare_marked_blocked_in_pack(self):
        block = _pack_block("Healthcare")
        self.assertIn("blocked: true", block)


if __name__ == "__main__":
    unittest.main()
