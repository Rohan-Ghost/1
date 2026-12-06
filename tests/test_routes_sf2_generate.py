"""Tests for the /generate route delegating to the async SF1 preview pipeline."""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from handlers import routes_sf2  # noqa: E402


def _event(body: dict) -> dict:
    return {"body": json.dumps(body), "headers": {}}


class TestGenerateRoute(unittest.TestCase):
    def test_default_uses_async_sf1_and_returns_job_id(self):
        sf1 = {"jobId": "job-1", "status": "processing"}
        with patch.dict(os.environ, {"USE_SYNC_GENERATE": "false"}), \
             patch.object(routes_sf2, "_handle_preview_generate_sf1", return_value=sf1) as m, \
             patch.object(routes_sf2, "generate_project") as sync:
            res = routes_sf2._handle_generate(_event({"prompt": "gym app"}), None)
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(json.loads(res["body"])["jobId"], "job-1")
        m.assert_called_once()
        sync.assert_not_called()

    def test_upgrade_required_returns_402_without_status_code_key(self):
        sf1 = {"error": "upgrade", "upgradeRequired": True, "status_code": 402}
        with patch.object(routes_sf2, "_handle_preview_generate_sf1", return_value=sf1):
            res = routes_sf2._handle_generate(_event({"prompt": "x"}), None)
        self.assertEqual(res["statusCode"], 402)
        self.assertNotIn("status_code", json.loads(res["body"]))

    def test_sync_flag_uses_generate_project(self):
        with patch.dict(os.environ, {"USE_SYNC_GENERATE": "true"}), \
             patch.object(routes_sf2, "generate_project", return_value={"success": True}) as sync, \
             patch.object(routes_sf2, "_handle_preview_generate_sf1") as sf1:
            res = routes_sf2._handle_generate(_event({"prompt": "x"}), None)
        self.assertEqual(res["statusCode"], 200)
        sync.assert_called_once()
        sf1.assert_not_called()

    def test_exception_returns_500_without_internal_details(self):
        with patch.object(routes_sf2, "_handle_preview_generate_sf1", side_effect=RuntimeError("secret detail")):
            res = routes_sf2._handle_generate(_event({"prompt": "x"}), None)
        self.assertEqual(res["statusCode"], 500)
        self.assertNotIn("secret detail", res["body"])


if __name__ == "__main__":
    unittest.main()
