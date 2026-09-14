"""Tests for platform-wide blocked verticals."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from compliance.blocked_verticals import BLOCKED_VERTICALS, is_vertical_blocked
from compliance.domain_packs import VerticalNotSupportedError, assert_vertical_supported, check_plan_upgrade_required


class TestBlockedVerticals(unittest.TestCase):
    def test_healthcare_is_blocked(self):
        self.assertTrue(is_vertical_blocked("healthcare"))
        self.assertTrue(is_vertical_blocked("clinic"))

    def test_finance_government_gaming_legal_blocked(self):
        for v in ("finance", "government", "gaming", "legal"):
            self.assertIn(v, BLOCKED_VERTICALS)
            with self.assertRaises(VerticalNotSupportedError):
                assert_vertical_supported(v)

    def test_beauty_not_blocked(self):
        self.assertFalse(is_vertical_blocked("beauty"))
        assert_vertical_supported("beauty")

    def test_healthcare_prompt_rejected(self):
        upgrade, details = check_plan_upgrade_required(
            "Hospital patient portal",
            "scale",
            "A",
            "Healthcare",
        )
        self.assertTrue(upgrade)
        self.assertEqual(details.get("error"), "vertical_not_supported")


if __name__ == "__main__":
    unittest.main()
