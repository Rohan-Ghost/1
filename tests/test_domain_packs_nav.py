"""Domain pack navigation and vertical seed alignment tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from tenant_runtime.auth_rbac import normalize_role, role_allows
from tenant_runtime.seed_data import seeds_for_vertical
from tenant_runtime.vertical_modules import list_orders


class TestDomainPackNav(unittest.TestCase):
    def test_food_seeds_use_guest_and_host_emails(self):
        seeds = seeds_for_vertical("food", "SpiceRoute")
        users = [s for s in seeds if s["entity_type"] == "USER"]
        emails = {u["data"]["email"] for u in users}
        self.assertTrue(any(e.startswith("guest@") for e in emails))
        self.assertTrue(any(e.startswith("host@") for e in emails))

    def test_retail_seeds_use_shopper_and_staff_emails(self):
        seeds = seeds_for_vertical("retail", "UrbanMart")
        users = [s for s in seeds if s["entity_type"] == "USER"]
        emails = {u["data"]["email"] for u in users}
        self.assertTrue(any(e.startswith("shopper@") for e in emails))
        self.assertTrue(any(e.startswith("staff@") for e in emails))

    def test_customer_can_read_orders_not_create(self):
        ok_get, _ = role_allows("orders", "GET", "customer")
        ok_post, err = role_allows("orders", "POST", "customer")
        self.assertTrue(ok_get)
        self.assertFalse(ok_post)
        self.assertIn("orders", err or "")

    def test_guest_and_shopper_normalize_to_customer(self):
        self.assertEqual(normalize_role("guest"), "customer")
        self.assertEqual(normalize_role("shopper"), "customer")

    def test_associate_and_host_normalize_to_trainer(self):
        self.assertEqual(normalize_role("associate"), "trainer")
        self.assertEqual(normalize_role("host"), "trainer")

    def test_list_orders_filters_by_customer(self):
        import os
        os.environ.setdefault("AWS_DEFAULT_REGION", "us-east-1")
        tenant_id = "tenant_nav_test_local"
        from tenant_runtime.repository import put_entity

        put_entity(
            tenant_id,
            "ORDER",
            {
                "orderId": "ord_a",
                "type": "retail",
                "items": [],
                "total": 100,
                "status": "confirmed",
                "customerId": "shopper@urbanmart.in",
                "customerEmail": "shopper@urbanmart.in",
            },
            entity_id="ord_a",
        )
        put_entity(
            tenant_id,
            "ORDER",
            {
                "orderId": "ord_b",
                "type": "retail",
                "items": [],
                "total": 200,
                "status": "confirmed",
                "customerId": "other@urbanmart.in",
                "customerEmail": "other@urbanmart.in",
            },
            entity_id="ord_b",
        )
        scoped = list_orders(tenant_id, customer_id="shopper@urbanmart.in")
        ids = {o.get("orderId") for o in scoped}
        self.assertEqual(ids, {"ord_a"})


if __name__ == "__main__":
    unittest.main()
