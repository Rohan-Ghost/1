"""Tests for SF2 Lambda runtime budget helpers."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from sf2.runtime_budget import bind_lambda_context, clear_budget, effective_wait_seconds, remaining_seconds


class TestRuntimeBudget(unittest.TestCase):
    def tearDown(self) -> None:
        clear_budget()

    def test_effective_wait_without_context_uses_default(self) -> None:
        self.assertEqual(effective_wait_seconds(240), 240)

    def test_effective_wait_skips_when_budget_too_low(self) -> None:
        bind_lambda_context(SimpleNamespace(get_remaining_time_in_millis=lambda: 45_000))
        self.assertEqual(effective_wait_seconds(240, minimum_seconds=60), 0)
        self.assertLess(remaining_seconds() or 0, 20)

    def test_effective_wait_caps_to_remaining_budget(self) -> None:
        bind_lambda_context(SimpleNamespace(get_remaining_time_in_millis=lambda: 120_000))
        wait = effective_wait_seconds(240, minimum_seconds=60)
        self.assertGreaterEqual(wait, 85)
        self.assertLessEqual(wait, 90)


if __name__ == "__main__":
    unittest.main()
