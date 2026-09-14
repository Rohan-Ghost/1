"""Tests for tenant auth RBAC and signup policy."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from tenant_runtime.auth_rbac import normalize_role, role_allows
from tenant_runtime.seed_data import seeds_for_vertical


class TestAuthRBAC(unittest.TestCase):
    def test_customer_cannot_access_analytics(self):
        ok, err = role_allows("analytics", "GET", "customer")
        self.assertFalse(ok)
        self.assertIn("analytics", err or "")

    def test_admin_can_access_analytics(self):
        ok, _ = role_allows("analytics", "GET", "admin")
        self.assertTrue(ok)

    def test_stylist_maps_to_trainer(self):
        self.assertEqual(normalize_role("stylist"), "trainer")

    def test_beauty_seeds_use_client_email(self):
        seeds = seeds_for_vertical("beauty", "LumiereSalon")
        users = [s for s in seeds if s["entity_type"] == "USER"]
        customer = next(u for u in users if u["data"]["role"] == "customer")
        self.assertTrue(customer["data"]["email"].startswith("client@"))

    def test_customer_can_read_orders(self):
        ok, _ = role_allows("orders", "GET", "customer")
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
