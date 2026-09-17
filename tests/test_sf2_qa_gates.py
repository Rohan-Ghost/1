"""Unit tests for SF2 distributed QA gates."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault(
    "PLAN_ARCHITECTURE_CONFIG",
    str(BACKEND.parent / "config" / "plan-architecture.json"),
)

from sf2.qa_gates import run_qa_backend, run_qa_frontend, run_qa_spec


class TestQAGates(unittest.TestCase):
    def test_qa_spec_passes_valid_planning(self):
        state = {
            "compliance": {"vertical": "beauty", "zone": "A"},
            "segregation": {"platforms": ["web"]},
            "plan_architecture": {"planId": "launch", "features": ["auth"]},
            "supervisor_plan": {"plan": {}},
        }
        report = run_qa_spec(state)
        self.assertTrue(report["passed"])
        self.assertEqual(report["gate"], "spec")

    def test_qa_spec_fails_empty_platforms(self):
        state = {
            "compliance": {"vertical": "beauty", "zone": "A"},
            "segregation": {"platforms": []},
            "plan_architecture": {"planId": "launch", "features": ["auth"]},
        }
        report = run_qa_spec(state)
        self.assertFalse(report["passed"])

    def test_qa_backend_fails_missing_api(self):
        report = run_qa_backend({"backend": {}, "tenant_config": {}})
        self.assertFalse(report["passed"])

    def test_qa_backend_fails_cognito_provisioning_errors(self):
        from unittest.mock import patch

        with patch(
            "sf2.qa_gates.ensure_cognito_users_for_app",
            return_value={"provisioned": 0, "skipped": 0, "errors": ["admin@demo.in: AccessDenied"], "mode": "cognito"},
        ):
            report = run_qa_backend(
            {
                "backend": {"apiUrl": "https://example.com/api/v1/apps/t1"},
                "tenant_config": {
                    "tenantId": "tenant_t1",
                    "cognitoUsers": {
                        "provisioned": 0,
                        "errors": ["admin@demo.in: not authorized to perform cognito-idp:AdminGetUser"],
                    },
                },
            }
            )
        self.assertFalse(report["passed"])
        self.assertTrue(any("Cognito provisioning failed" in issue for issue in report["issues"]))

    def test_qa_backend_repairs_missing_cognito_on_duplicate_tenant(self):
        from unittest.mock import patch

        with patch(
            "sf2.qa_gates.ensure_cognito_users_for_app",
            return_value={"provisioned": 0, "skipped": 3, "mode": "cognito"},
        ), patch("sf2.qa_gates.validate_tenant_api", return_value=([], [])):
            report = run_qa_backend(
                {
                    "backend": {
                        "apiUrl": "https://example.com/api/v1/apps/t1",
                        "tenantId": "tenant_t1",
                        "tenant": {"tenantId": "tenant_t1", "duplicate": True, "vertical": "beauty"},
                    },
                    "ir": {"appName": "ZARY-SF-V2", "vertical": "beauty"},
                    "tenant_config": {"tenantId": "tenant_t1", "duplicate": True, "vertical": "beauty"},
                }
            )
        self.assertTrue(report["passed"])

    def test_qa_frontend_blocks_agent_review(self):
        state = {
            "production_html": "<!DOCTYPE html><html><body>" + "x" * 600 + "</body></html>",
            "agent_review": {"blocked": True, "blockReason": "security"},
            "plan_architecture": {"clientStack": {"architectureVersion": 2}},
        }
        report = run_qa_frontend(state)
        self.assertFalse(report["passed"])


if __name__ == "__main__":
    unittest.main()
