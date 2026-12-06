"""Tests for the SF1 preview pipeline input shape, generator and deployer event handling."""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from handlers import routes_preview  # noqa: E402
from sf1 import preview_deploy_handler, preview_generate_handler  # noqa: E402


class TestStartPayloadShape(unittest.TestCase):
    def test_sf1_input_is_a_single_object(self):
        started = {"jobId": "job-1", "executionArn": "arn", "startDate": "now", "deploymentId": "job-1"}
        with patch.object(routes_preview, "check_plan_upgrade_required", return_value=(False, {})), \
             patch.object(routes_preview, "start_preview_pipeline", return_value=started) as start:
            result = routes_preview._handle_preview_generate_sf1(
                {"prompt": "salon booking app", "appName": "Glow", "messageId": "job-1"}
            )
        payload = start.call_args.args[0]
        self.assertIsInstance(payload, dict)
        self.assertEqual(payload["messageId"], "job-1")
        self.assertEqual(result["jobId"], "job-1")
        self.assertEqual(result["businessConfiguration"]["businessCategory"], payload["category"])


class TestGenerateHandler(unittest.TestCase):
    def test_returns_event_with_html_and_passes_app_details(self):
        fake = {"previewHtml": "<!DOCTYPE html><html></html>", "appSpec": {"vertical": "beauty"}, "vertical": "beauty"}
        event = {"messageId": "job-1", "prompt": "salon app", "appName": "Glow", "color": "#8a3293"}
        with patch.object(preview_generate_handler, "run_supervisor", return_value=fake) as run:
            out = preview_generate_handler.handler(event, None)
        self.assertEqual(out["html"], fake["previewHtml"])
        self.assertEqual(out["messageId"], "job-1")
        sent_prompt = run.call_args.args[0]
        self.assertIn("Glow", sent_prompt)
        self.assertIn("#8a3293", sent_prompt)

    def test_raises_when_no_html_so_step_functions_fails_cleanly(self):
        fake = {"preview": {"html": "", "generated": False, "error": "throttled"}}
        with patch.object(preview_generate_handler, "run_supervisor", return_value=fake):
            with self.assertRaises(RuntimeError) as ctx:
                preview_generate_handler.handler({"messageId": "job-1", "prompt": "x"}, None)
        self.assertNotIn("throttled", str(ctx.exception))

    def test_execution_budget_is_large_enough_for_a_full_page(self):
        from agents import supervisor
        self.assertGreaterEqual(supervisor.EXECUTION_MAX_TOKENS, 32000)
        self.assertIn("</html>", supervisor.EXECUTION_SYSTEM)

    def test_rejects_list_input(self):
        with self.assertRaises(ValueError):
            preview_generate_handler.handler([{"messageId": "job-1"}], None)


class TestDeployEventNormalization(unittest.TestCase):
    def test_reads_html_from_generation_payload(self):
        event = {
            "messageId": "job-1",
            "appName": "Glow",
            "generation": {"StatusCode": 200, "Payload": {"messageId": "job-1", "html": "<html>ok</html>"}},
        }
        fields = preview_deploy_handler._normalize_deploy_event(event)
        self.assertEqual(fields["html"], "<html>ok</html>")
        self.assertEqual(fields["messageId"], "job-1")
        self.assertEqual(fields["appName"], "Glow")

    def test_reads_html_from_generation_result(self):
        """Shape produced by the deployed state machine (ResultSelector into $.generation.result)."""
        event = {
            "messageId": "job-1",
            "category": "Beauty & Wellness",
            "generation": {"result": {"messageId": "job-1", "html": "<html>live</html>", "appName": "Glow"}},
        }
        fields = preview_deploy_handler._normalize_deploy_event(event)
        self.assertEqual(fields["html"], "<html>live</html>")
        self.assertEqual(fields["appName"], "Glow")
        self.assertEqual(fields["category"], "Beauty & Wellness")

    def test_top_level_html_still_supported(self):
        fields = preview_deploy_handler._normalize_deploy_event({"messageId": "job-2", "html": "<html>x</html>"})
        self.assertEqual(fields["html"], "<html>x</html>")


class TestStatusReadsDeployResult(unittest.TestCase):
    def _status(self, output: dict) -> dict:
        from services import preview_job_service
        execution = {"executionArn": "arn:job-1", "status": "SUCCEEDED", "output": json.dumps(output)}
        with patch.object(preview_job_service, "_client") as client:
            client.return_value.get_execution_history.return_value = {"events": []}
            return preview_job_service._result_from_execution("job-1", execution)

    def test_preview_url_from_deploy_result(self):
        url = "https://bucket.s3.us-east-1.amazonaws.com/previews/job-1.html"
        result = self._status({"messageId": "job-1", "deploy": {"result": {"previewUrl": url}}})
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["previewUrl"], url)

    def test_preview_url_from_deploy_payload(self):
        url = "https://bucket.s3.us-east-1.amazonaws.com/previews/job-1.html"
        result = self._status({"deploy": {"Payload": {"previewUrl": url}}})
        self.assertEqual(result["previewUrl"], url)


if __name__ == "__main__":
    unittest.main()
