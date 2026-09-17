import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

BACKEND_ROOT = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND_ROOT))

from tenant_runtime.provisioner import provision_tenant_runtime


class TestProvisionerDuplicate(unittest.TestCase):
    @patch("tenant_runtime.provisioner.ensure_cognito_users_for_app")
    @patch("tenant_runtime.provisioner.put_tenant")
    @patch("tenant_runtime.provisioner.get_tenant")
    @patch("tenant_runtime.provisioner.get_plan_architecture")
    @patch("tenant_runtime.provisioner.plan_features")
    def test_duplicate_tenant_merges_inventory_module(
        self,
        mock_plan_features,
        mock_get_plan_arch,
        mock_get_tenant,
        mock_put_tenant,
        mock_ensure_cognito,
    ):
        mock_ensure_cognito.return_value = {"provisioned": 0, "skipped": 3, "mode": "cognito"}
        mock_get_tenant.return_value = {
            "tenant_id": "tenant_test",
            "project_id": "app_1",
            "status": "live",
            "api_url": "https://api.example/apps/tenant_test",
            "api_key": "key-123",
            "modules": {"core": True, "auth": {"provider": "cognito"}},
            "features": ["auth", "booking"],
        }
        mock_plan_features.return_value = ["auth", "booking", "inventory"]
        mock_get_plan_arch.return_value = {"apiModules": ["core", "auth", "inventory"]}

        result = provision_tenant_runtime(
            project={},
            ir={"projectId": "app_1", "planId": "launch", "appName": "Salon", "vertical": "beauty"},
            features=["inventory"],
            compliance_zone="A",
            scale_profile="SP-100K",
        )

        self.assertTrue(result.get("duplicate"))
        self.assertIn("inventory", result.get("modules", {}))
        self.assertIn("inventory", result.get("features", []))
        self.assertEqual(result.get("cognitoUsers", {}).get("skipped"), 3)
        mock_put_tenant.assert_called_once()
        mock_ensure_cognito.assert_called_once()


if __name__ == "__main__":
    unittest.main()
