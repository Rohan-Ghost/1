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
from services.step_functions_service import start_production_deployment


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

    def test_start_production_deployment_never_uses_v1_when_legacy_env_set(self):
        """SQS consumer path must not start v1 when PRODUCTION_STATE_MACHINE_ARN points at v1."""
        with patch.dict(
            os.environ,
            {
                "SF2_PIPELINE_VERSION": "v2",
                "PRODUCTION_STATE_MACHINE_ARN": "arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment",
            },
            clear=False,
        ):
            with patch("services.step_functions_service._client") as mock_client:
                mock_client.return_value.start_execution.return_value = {
                    "executionArn": "arn:aws:states:us-east-1:386441242657:execution:sf2-production-deployment-v2:test",
                    "startDate": __import__("datetime").datetime.now(__import__("datetime").timezone.utc),
                }
                result = start_production_deployment({"projectId": "p1"}, pipeline_version="v2")
                sm_arn = mock_client.return_value.start_execution.call_args.kwargs["stateMachineArn"]
                self.assertIn("sf2-production-deployment-v2", sm_arn)
                self.assertIn("sf2-production-deployment-v2", result["stateMachineArn"])


if __name__ == "__main__":
    unittest.main()
