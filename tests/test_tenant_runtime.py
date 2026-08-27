"""Tests for tenant runtime provisioning and API dispatch."""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from tenant_runtime.api import dispatch_tenant_request
from tenant_runtime.seed_data import seeds_for_vertical


class TestTenantSeeds(unittest.TestCase):
    def test_beauty_vertical_has_services(self):
        seeds = seeds_for_vertical("beauty", "Salon")
        self.assertGreaterEqual(len(seeds), 3)
        self.assertEqual(seeds[0]["entity_type"], "SERVICE")


class TestTenantApiDispatch(unittest.TestCase):
    @patch("tenant_runtime.api.get_tenant")
    def test_health_is_public(self, mock_get_tenant):
        mock_get_tenant.return_value = {"status": "live", "api_key": "secret"}
        status, body = dispatch_tenant_request("tenant_test", "GET", "health", {}, {})
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    @patch("tenant_runtime.api.list_entities")
    @patch("tenant_runtime.api.get_tenant")
    def test_services_public_read(self, mock_get_tenant, mock_list):
        mock_get_tenant.return_value = {"status": "live", "app_name": "Test"}
        mock_list.return_value = [{"entity_id": "1", "entity_type": "SERVICE", "name": "Cut", "price": 100}]
        status, body = dispatch_tenant_request("tenant_test", "GET", "services", {}, {})
        self.assertEqual(status, 200)
        self.assertIn("services", body)

    @patch("tenant_runtime.api.get_tenant")
    def test_bookings_require_auth(self, mock_get_tenant):
        mock_get_tenant.return_value = {"status": "live", "api_key": "secret"}
        status, body = dispatch_tenant_request("tenant_test", "GET", "bookings", {}, {})
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
