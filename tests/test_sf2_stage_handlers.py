"""SF2 stage Lambdas must run their stage handler, never the HTTP router.

Regression for execution pay-y_UA0sD85lFJ2y0l: zappora-sf2-stage-planning ran
index.handler, returned an HTTP 404 body, and CheckPlanning crashed on
$.stage.result.success (States.Runtime). All AWS calls are mocked.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "zappora-backend"))

STAGE_HANDLERS = {
    k: v
    for k, v in json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))["sf2StageHandlers"].items()
    if not k.startswith("_")
}
# Functions the live zappora-sf2-production-v2 state machine invokes (verified 2026-12-09).
LIVE_STATE_MACHINE_FUNCTIONS = {
    "zappora-sf2-stage-planning",
    "zappora-sf2-stage-ir",
    "zappora-sf2-stage-backend",
    "zappora-sf2-stage-frontend",
    "zappora-sf2-stage-deploy-web",
    "zappora-sf2-production-qa",
}


class TestStageHandlerMapping(unittest.TestCase):
    def test_live_state_machine_functions_are_mapped(self):
        self.assertFalse(LIVE_STATE_MACHINE_FUNCTIONS - set(STAGE_HANDLERS))

    def test_no_stage_uses_http_router(self):
        for fn, handler in STAGE_HANDLERS.items():
            self.assertNotIn(handler, ("index.handler", "handlers.unified_handler.handler"), fn)

    def test_every_handler_imports_and_is_callable(self):
        for fn, dotted in STAGE_HANDLERS.items():
            module_name, attr = dotted.rsplit(".", 1)
            with self.subTest(fn=fn):
                module = importlib.import_module(module_name)
                self.assertTrue(callable(getattr(module, attr, None)), dotted)

    def test_build_ships_every_handler_module(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import build_lambda_package as blp  # noqa: E402

        for dotted in STAGE_HANDLERS.values():
            top = dotted.split(".", 1)[0]
            self.assertIn(top, blp.SOURCE_DIRS, dotted)


class TestUnifiedHandlerGuard(unittest.TestCase):
    def setUp(self):
        from handlers import unified_handler

        self.uh = unified_handler

    def test_step_functions_payload_fails_explicitly(self):
        res = self.uh.handler({"pipelineVersion": "v2", "deploymentId": "pay-x", "project": {}}, None)
        self.assertIs(res["success"], False)
        self.assertIn("sf2StageHandlers", res["error"])

    def test_http_event_still_routed(self):
        event = {"requestContext": {"http": {"method": "GET"}}, "rawPath": "/no-such-route", "headers": {}}
        with patch("services.metrics_service.emit_request_metric"):
            res = self.uh.handler(event, None)
        self.assertEqual(res["statusCode"], 404)


if __name__ == "__main__":
    unittest.main()
