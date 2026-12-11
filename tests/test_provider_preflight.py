"""Provider preflight: SF2 must fail at Planning, in seconds, when an entitled provider cannot work.

Regression for execution pay-y_UApUFXlAFlNoul (2026-12-11): every stage passed, then
ProductionQA failed after ~8 minutes of Bedrock and Amplify work because SES rejected
the unverified sender noreply@zappora.co and WhatsApp had no credentials. All AWS calls
are mocked.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "zappora-backend"))
os.environ.setdefault("PLAN_ARCHITECTURE_CONFIG", str(ROOT / "config" / "plan-architecture.json"))

from sf2 import provider_preflight as pp  # noqa: E402
from tenant_runtime import api as tenant_api  # noqa: E402
from tenant_runtime.integrations import email_service  # noqa: E402

LAUNCH_FEATURES = ["analytics", "auth", "booking", "crm", "email", "maps", "payments", "whatsapp"]


def _client_error(code: str, message: str = "x") -> ClientError:
    return ClientError({"Error": {"Code": code, "Message": message}}, "Op")


def _ses_client(statuses: dict) -> MagicMock:
    client = MagicMock()
    client.get_identity_verification_attributes.return_value = {
        "VerificationAttributes": {k: {"VerificationStatus": v} for k, v in statuses.items()}
    }
    return client


class TestSenderIdentityStatus(unittest.TestCase):
    def setUp(self) -> None:
        patcher = patch.object(email_service, "SES_FROM_EMAIL", "noreply@zappora.co")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_domain_verified_counts_as_verified(self) -> None:
        client = _ses_client({"noreply@zappora.co": "Failed", "zappora.co": "Success"})
        with patch.object(email_service.boto3, "client", return_value=client):
            self.assertEqual(email_service.sender_identity_status(), "verified")
        client.get_identity_verification_attributes.assert_called_once_with(
            Identities=["noreply@zappora.co", "zappora.co"]
        )

    def test_pending_domain_is_unverified(self) -> None:
        client = _ses_client({"noreply@zappora.co": "Failed", "zappora.co": "Pending"})
        with patch.object(email_service.boto3, "client", return_value=client):
            self.assertEqual(email_service.sender_identity_status(), "unverified")

    def test_access_denied_is_unknown(self) -> None:
        client = MagicMock()
        client.get_identity_verification_attributes.side_effect = _client_error("AccessDenied")
        with patch.object(email_service.boto3, "client", return_value=client):
            self.assertEqual(email_service.sender_identity_status(), "unknown")

    def test_unconfigured_sender(self) -> None:
        with patch.object(email_service, "SES_FROM_EMAIL", ""):
            self.assertEqual(email_service.sender_identity_status(), "unconfigured")


class TestProviderPreflight(unittest.TestCase):
    def _run(self, *, email: str, whatsapp: bool, strict: bool = True, bypass: bool = False) -> dict:
        env = {
            "SF2_QUALITY_GATE_STRICT": "true" if strict else "false",
            "SF2_BYPASS_WHATSAPP_GATE": "true" if bypass else "false",
        }
        with patch.dict(os.environ, env), \
                patch.object(pp.email_service, "sender_identity_status", return_value=email), \
                patch.object(pp.whatsapp_service, "is_configured", return_value=whatsapp):
            return pp.check_provider_readiness(LAUNCH_FEATURES)

    def test_observed_failure_is_caught_at_preflight(self) -> None:
        result = self._run(email="unverified", whatsapp=False)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["issues"]), 2)
        self.assertIn("SES", result["issues"][0])
        self.assertIn("WhatsApp", result["issues"][1])

    def test_all_ready_passes(self) -> None:
        result = self._run(email="verified", whatsapp=True)
        self.assertEqual(result, {"passed": True, "issues": [], "warnings": []})

    def test_whatsapp_bypass_becomes_warning(self) -> None:
        result = self._run(email="verified", whatsapp=False, bypass=True)
        self.assertTrue(result["passed"])
        self.assertTrue(result["warnings"][0].startswith("[deferred bypass]"))

    def test_unknown_email_status_does_not_block(self) -> None:
        result = self._run(email="unknown", whatsapp=True)
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["warnings"]), 1)

    def test_non_strict_mode_only_warns(self) -> None:
        result = self._run(email="unverified", whatsapp=False, strict=False)
        self.assertTrue(result["passed"])
        self.assertEqual(len(result["warnings"]), 2)

    def test_features_without_email_or_whatsapp_skip_checks(self) -> None:
        with patch.object(pp.email_service, "sender_identity_status") as status:
            result = pp.check_provider_readiness(["booking", "payments"])
        status.assert_not_called()
        self.assertTrue(result["passed"])

    def test_enforce_raises_with_every_issue(self) -> None:
        failing = {"passed": False, "issues": ["a", "b"], "warnings": []}
        with patch.object(pp, "check_provider_readiness", return_value=failing):
            with self.assertRaisesRegex(pp.ProviderPreflightError, "a; b"):
                pp.enforce_provider_readiness(LAUNCH_FEATURES)


class TestPlanningRunsPreflightBeforeBedrock(unittest.TestCase):
    def test_preflight_failure_stops_before_kiro_and_swarm(self) -> None:
        from sf2.stages import planning

        with patch.object(planning, "enforce_provider_readiness",
                          side_effect=pp.ProviderPreflightError("Provider preflight failed: x")), \
                patch.object(planning, "run_kiro_spec_pipeline") as kiro, \
                patch.object(planning, "run_production_swarm") as swarm:
            with self.assertRaises(pp.ProviderPreflightError):
                planning.run_planning({"planId": "launch", "prompt": "salon", "businessCategory": "Beauty"})
        kiro.assert_not_called()
        swarm.assert_not_called()


class TestEmailProviderErrors(unittest.TestCase):
    def test_message_rejected_raises_provider_unavailable(self) -> None:
        client = MagicMock()
        client.send_email.side_effect = _client_error("MessageRejected", "Email address is not verified.")
        with patch.object(email_service, "SES_FROM_EMAIL", "noreply@zappora.co"), \
                patch.object(email_service.boto3, "client", return_value=client):
            with self.assertRaises(email_service.EmailProviderUnavailable):
                email_service.send_email(to="a@b.co", subject="s", body_text="b")

    def test_other_ses_errors_stay_runtime_error(self) -> None:
        client = MagicMock()
        client.send_email.side_effect = _client_error("Throttling")
        with patch.object(email_service, "SES_FROM_EMAIL", "noreply@zappora.co"), \
                patch.object(email_service.boto3, "client", return_value=client):
            with self.assertRaises(RuntimeError) as ctx:
                email_service.send_email(to="a@b.co", subject="s", body_text="b")
        self.assertNotIsInstance(ctx.exception, email_service.EmailProviderUnavailable)

    def test_email_route_returns_503_without_ses_details(self) -> None:
        with patch.object(tenant_api.extended_api, "send_email",
                          side_effect=email_service.EmailProviderUnavailable("noreply@zappora.co not verified")):
            status, body = tenant_api._send_email_response("tenant_x", {"to": "a@b.co"})
        self.assertEqual(status, 503)
        self.assertNotIn("zappora.co", body["error"])


if __name__ == "__main__":
    unittest.main()
