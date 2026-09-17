"""Tests for SF2 v2 state machine routing."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))

os.environ.setdefault(
    "PLAN_ARCHITECTURE_CONFIG",
    str(BACKEND.parent / "config" / "plan-architecture.json"),
)

from services.aws_resources import production_state_machine_arn, state_machine_arn


class TestSf2Routing(unittest.TestCase):
    def test_v2_default_when_legacy_env_points_to_v1(self):
        """PRODUCTION_STATE_MACHINE_ARN=v1 must not override v2 pipeline."""
        with patch.dict(
            os.environ,
            {
                "SF2_PIPELINE_VERSION": "v2",
                "PRODUCTION_STATE_MACHINE_ARN": "arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment",
            },
            clear=False,
        ):
            arn = state_machine_arn("production_v2")
            self.assertTrue(arn.endswith("stateMachine:sf2-production-deployment-v2"))

    def test_v1_explicit(self):
        with patch.dict(os.environ, {"SF2_PIPELINE_VERSION": "v1"}, clear=False):
            arn = state_machine_arn("production")
            self.assertIn("sf2-production-deployment", arn)
            self.assertNotIn("-v2", arn)

    def test_production_helper_uses_v2(self):
        with patch.dict(os.environ, {"SF2_PIPELINE_VERSION": "v2"}, clear=False):
            arn = production_state_machine_arn()
            self.assertIn("sf2-production-deployment-v2", arn)


if __name__ == "__main__":
    unittest.main()
