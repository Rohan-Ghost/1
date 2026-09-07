"""Tests for Razorpay integration and feature quality gate."""

from __future__ import annotations

import sys
import os
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from sf2.feature_quality_gate import validate_tenant_features
from tenant_runtime.integrations import razorpay_client


class TestRazorpayClient(unittest.TestCase):
    def test_default_is_test_mode(self):
        with patch.dict(os.environ, {"RAZORPAY_MODE": "test"}, clear=False):
            import importlib
            import tenant_runtime.integrations.razorpay_client as rc
            importlib.reload(rc)
            self.assertTrue(rc.is_test_mode())

    def test_mock_order_in_test_mode(self):
        with patch.dict(os.environ, {"RAZORPAY_MODE": "test", "RAZORPAY_KEY_ID": "", "RAZORPAY_KEY_SECRET": ""}, clear=False):
            import importlib
            import tenant_runtime.integrations.razorpay_client as rc
            importlib.reload(rc)
            order = rc.create_order(amount_paise=10000, receipt="test_rcpt")
            self.assertTrue(str(order["orderId"]).startswith("order_test_"))
            self.assertEqual(order["mode"], "test")
            self.assertTrue(order.get("mock"))

    def test_checkout_signature_roundtrip(self):
        with patch.object(razorpay_client, "RAZORPAY_KEY_SECRET", "test_secret"):
            order_id = "order_Test123"
            payment_id = "pay_Test456"
            import hashlib
            import hmac

            sig = hmac.new(
                b"test_secret",
                f"{order_id}|{payment_id}".encode(),
                hashlib.sha256,
            ).hexdigest()
            self.assertTrue(razorpay_client.verify_checkout_signature(order_id, payment_id, sig))

    def test_checkout_signature_rejects_invalid(self):
        with patch.object(razorpay_client, "RAZORPAY_KEY_SECRET", "test_secret"):
            self.assertFalse(razorpay_client.verify_checkout_signature("order_a", "pay_b", "bad"))


class TestFeatureQualityGate(unittest.TestCase):
    def test_launch_plan_skips_payments_when_not_entitled(self):
        issues, warnings, checks = validate_tenant_features(
            "https://example.com/api/v1/apps/t1",
            "test-key",
            ir={"planId": "launch", "features": ["auth"], "apiModules": ["core", "auth"]},
            tenant_config={"features": ["auth"], "modules": {"auth": True, "core": True}},
        )
        self.assertEqual(checks["modules"].get("payments"), "skipped")
        self.assertEqual(issues, [])


if __name__ == "__main__":
    unittest.main()
