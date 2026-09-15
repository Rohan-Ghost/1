"""Tests for plan-tier architecture and deployment manifest."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from sf2.deployment_manifest import build_deployment_manifest
from sf2.plan_architecture import build_architecture_context, get_plan_architecture, normalize_plan_id
from tenant_runtime.plan_gate import check_route_access


class TestPlanArchitecture(unittest.TestCase):
    def test_launch_features(self):
        arch = get_plan_architecture("launch")
        self.assertEqual(arch["tier"], "launch")
        self.assertIn("auth", arch["features"])
        self.assertIn("payments", arch["features"])
        self.assertIn("booking", arch["features"])
        self.assertIn("whatsapp", arch["features"])
        self.assertIn("maps", arch["features"])
        self.assertIn("analytics", arch["features"])
        self.assertNotIn("inventory", arch["features"])

    def test_scale_features(self):
        arch = get_plan_architecture("scale")
        self.assertIn("inventory", arch["features"])
        self.assertIn("push", arch["features"])
        self.assertIn("white_label", arch["features"])

    def test_different_api_gateway_names(self):
        launch = get_plan_architecture("launch")
        growth = get_plan_architecture("growth")
        scale = get_plan_architecture("scale")
        self.assertNotEqual(launch["apiGateway"]["name"], growth["apiGateway"]["name"])
        self.assertNotEqual(growth["apiGateway"]["name"], scale["apiGateway"]["name"])

    def test_architecture_context_platforms(self):
        ctx = build_architecture_context("growth", ["web", "android"])
        self.assertEqual(ctx["platforms"], ["web", "android"])
        self.assertIn("booking", ctx["features"])

    def test_enterprise_maps_to_scale(self):
        self.assertEqual(normalize_plan_id("enterprise"), "scale")

    def test_config_path_exists(self):
        from sf2 import plan_architecture as pa

        path = pa._resolve_config_path()
        self.assertTrue(path.is_file(), f"missing {path}")


class TestPlanGate(unittest.TestCase):
    def test_launch_blocks_payments(self):
        tenant = {"plan_id": "launch", "features": ["auth", "analytics", "email"], "modules": {"auth": True}}
        allowed, error = check_route_access(tenant, "payments")
        self.assertFalse(allowed)
        self.assertIn("Upgrade", error or "")

    def test_growth_allows_payments(self):
        tenant = {
            "plan_id": "growth",
            "features": ["payments", "booking"],
            "modules": {"payments": True, "booking": True},
        }
        allowed, _ = check_route_access(tenant, "payments")
        self.assertTrue(allowed)

    def test_launch_allows_payments_when_entitled(self):
        tenant = {
            "plan_id": "launch",
            "features": ["payments", "booking", "whatsapp", "maps", "analytics"],
            "modules": {"payments": True, "booking": True, "whatsapp": True, "maps": True, "analytics": True},
        }
        allowed, _ = check_route_access(tenant, "payments")
        self.assertTrue(allowed)


class TestDeploymentManifest(unittest.TestCase):
    def test_manifest_includes_plan_and_backend(self):
        manifest = build_deployment_manifest(
            project_id="proj_test",
            ir={"appName": "Test App", "vertical": "beauty", "identity": {"shortId": "abc"}},
            plan_id="growth",
            platforms=["web", "android"],
            tenant_config={"tenantId": "t1", "apiUrl": "https://growth.example/api/v1/apps/t1", "modules": {}},
            web_deploy={"liveUrl": "https://branch.amplifyapp.com", "provider": "amplify"},
            mobile_artifacts={},
            backend={"apiUrl": "https://growth.example/api/v1/apps/t1"},
            infra={"zone": "A"},
            architecture=build_architecture_context("growth", ["web", "android"]),
        )
        self.assertEqual(manifest["plan"]["planId"], "growth")
        self.assertTrue(manifest["platforms"]["android"])
        self.assertIn("backend", manifest)
        self.assertIn("debugging", manifest)


if __name__ == "__main__":
    unittest.main()
