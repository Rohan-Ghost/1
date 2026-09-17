"""Tests for web deploy artifact normalization and Amplify naming."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))

from services.amplify_hosting_service import amplify_app_resource_name
from sf2.web_deploy_state import normalize_web_deploy_artifact


class TestWebDeployState(unittest.TestCase):
    def test_unwraps_nested_web_deploy_json(self):
        doc = {
            "web_compile": {"platform": "web"},
            "web_deploy": {"liveUrl": "https://main.d123.amplifyapp.com", "provider": "amplify"},
            "live_url": "https://main.d123.amplifyapp.com",
        }
        deploy, live = normalize_web_deploy_artifact(doc)
        self.assertEqual(deploy["provider"], "amplify")
        self.assertEqual(live, "https://main.d123.amplifyapp.com")

    def test_amplify_app_name_uses_app_label(self):
        name = amplify_app_resource_name("Purple Jerry", "app_05431aa64578")
        self.assertIn("purple-jerry", name)
        self.assertIn("05431aa6", name)
        self.assertTrue(name.startswith("zappora-"))


if __name__ == "__main__":
    unittest.main()
