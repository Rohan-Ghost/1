"""Tests for SF2 Architecture 2 — TypeScript monorepo codegen."""

from __future__ import annotations

import io
import os
import sys
import unittest
import zipfile
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault(
    "PLAN_ARCHITECTURE_CONFIG",
    str(BACKEND_ROOT.parent / "config" / "plan-architecture.json"),
)

from compilers.ir_builder import compile_mobile, compile_web, finalize_production_ir
from sf2.monorepo_codegen import generate_monorepo
from sf2.plan_architecture import build_architecture_context, is_architecture_v2, resolve_client_stack


class TestArchitecture2ClientStack(unittest.TestCase):
    def test_default_client_stack_is_v2(self):
        stack = resolve_client_stack()
        self.assertEqual(stack["architectureVersion"], 2)
        self.assertEqual(stack["web"]["framework"], "nextjs")
        self.assertEqual(stack["mobile"]["framework"], "react-native")
        self.assertEqual(stack["language"], "typescript")

    def test_plan_architecture_includes_client_stack(self):
        ctx = build_architecture_context("launch", ["web", "android"])
        self.assertTrue(is_architecture_v2(ctx))
        self.assertIn("clientStack", ctx)
        self.assertEqual(ctx["clientStack"]["mobile"]["toolchain"], "expo")

    def test_compile_web_returns_nextjs(self):
        plan_arch = build_architecture_context("growth", ["web"])
        ir = finalize_production_ir(
            {"projectId": "t1", "appName": "Test Salon", "platforms": ["web"], "features": ["booking"]},
            {"planId": "growth", "features": ["booking"], "uiTier": "basic"},
            {"vertical": "beauty", "zone": "A"},
            {"webUrl": "https://test.zappora.app", "appSlug": "test-salon"},
        )
        ir["planArchitecture"] = plan_arch
        web = compile_web(ir, {"compiledScreens": []})
        self.assertEqual(web["framework"], "nextjs")
        self.assertEqual(web["language"], "typescript")
        self.assertEqual(web["architectureVersion"], 2)

    def test_compile_mobile_returns_react_native(self):
        plan_arch = build_architecture_context("launch", ["android"])
        ir = finalize_production_ir(
            {"projectId": "t1", "appName": "Test Gym", "platforms": ["android"]},
            {"planId": "launch"},
            {"vertical": "fitness"},
            {"androidPackageName": "app.zappora.testgym"},
        )
        ir["planArchitecture"] = plan_arch
        mobile = compile_mobile(ir, {"compiledScreens": []}, "android")
        self.assertEqual(mobile["framework"], "react-native")
        self.assertEqual(mobile["buildTool"], "expo-eas")


class TestMonorepoCodegen(unittest.TestCase):
    def test_generates_turborepo_structure(self):
        ir = {
            "projectId": "proj-123",
            "appName": "Glow Salon",
            "vertical": "beauty",
            "screens": ["home", "services", "booking"],
            "designTokens": {"colors": {"primary": "#7c3aed"}},
            "identity": {"appSlug": "glow-salon", "iosBundleId": "com.zappora.glow", "androidPackageName": "app.zappora.glow"},
        }
        tenant = {"apiUrl": "https://api.example.com/v1/apps/t1", "apiKey": "key-abc", "tenantId": "t1"}
        result = generate_monorepo(ir, tenant, {"color": "#7c3aed"})

        self.assertEqual(result["architectureVersion"], 2)
        self.assertEqual(result["webFramework"], "nextjs")
        self.assertEqual(result["mobileFramework"], "react-native")
        self.assertGreater(result["fileCount"], 10)
        self.assertTrue(result["mobileAppTsx"].startswith("import"))
        self.assertIn("@zappora/domain", result["mobileAppTsx"])

        with zipfile.ZipFile(io.BytesIO(result["sourceZip"])) as archive:
            names = archive.namelist()
            self.assertIn("apps/web/app/page.tsx", names)
            self.assertIn("apps/mobile/App.tsx", names)
            self.assertIn("packages/domain/src/pack.ts", names)
            self.assertIn("packages/ui/src/theme.ts", names)
            self.assertIn("turbo.json", names)

        with zipfile.ZipFile(io.BytesIO(result["staticWebZip"])) as archive:
            self.assertIn("index.html", archive.namelist())


if __name__ == "__main__":
    unittest.main()
