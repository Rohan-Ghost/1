"""Validate SF2 v2 distributed Step Functions ASL wiring."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

ASL_PATH = Path(__file__).resolve().parents[1] / "infra" / "step-functions" / "sf2-production-deployment-v2.asl.json"
CFN_PATH = Path(__file__).resolve().parents[1] / "infra" / "cdk" / "sf2-distributed-platform.yaml"

REQUIRED_LAMBDAS = [
    "sf2-stage-planning",
    "sf2-qa-spec",
    "sf2-stage-ir",
    "sf2-stage-backend",
    "sf2-qa-backend",
    "sf2-stage-frontend",
    "sf2-qa-frontend",
    "sf2-stage-infra",
    "sf2-stage-deploy-web",
    "sf2-stage-deploy-mobile",
    "sf2-qa-production",
    "sf2-stage-finalize",
]


class TestSf2DistributedAsl(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ASL_PATH.open(encoding="utf-8") as handle:
            cls.asl = json.load(handle)

    def test_start_is_payment_gate(self):
        self.assertEqual(self.asl["StartAt"], "ValidatePaymentGate")

    def test_parallel_deploy_branches(self):
        parallel = self.asl["States"]["DeployParallel"]
        self.assertEqual(parallel["Type"], "Parallel")
        branch_names = [b["StartAt"] for b in parallel["Branches"]]
        self.assertIn("DeployWeb", branch_names)
        self.assertIn("DeployMobile", branch_names)

    def test_all_stage_lambdas_referenced(self):
        definition = json.dumps(self.asl)
        for fn in REQUIRED_LAMBDAS:
            self.assertIn(fn, definition)

    def test_qa_gates_have_choice_routing(self):
        for gate in ("QASpec", "QABackend", "QAFrontend", "QAProduction"):
            check_state = f"Check{gate}"
            self.assertIn(check_state, self.asl["States"])
            choices = self.asl["States"][check_state]["Choices"]
            self.assertTrue(any(c.get("Variable", "").endswith("success") for c in choices))

    def test_failure_state_exists(self):
        self.assertIn("MarkFailed", self.asl["States"])
        self.assertEqual(self.asl["States"]["MarkFailed"]["Type"], "Fail")

    def test_v2_must_not_use_hybrid_monolith(self):
        definition = json.dumps(self.asl)
        self.assertNotIn("sf2-hybrid-pipeline", definition)

    def test_distributed_role_can_lookup_cognito_users(self):
        cfn = CFN_PATH.read_text(encoding="utf-8")
        self.assertIn("cognito-idp:AdminGetUser", cfn)


if __name__ == "__main__":
    unittest.main()
