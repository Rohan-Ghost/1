"""Onboarding writes must include the table's partition key ``user_id``.

Regression for Step 10: "Missing the key user_id in the item" on PutItem to
zappora-onboarding (KeySchema: user_id HASH). All AWS calls are mocked.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

from botocore.exceptions import ClientError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from handlers import routes_deploy  # noqa: E402
from services import onboarding_service  # noqa: E402

_ENV = {"ONBOARDING_TABLE": "zappora-onboarding"}


def _onboarding_event(token: str | None = "unit-token") -> dict:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    body = {
        "workspace": {"workspaceName": "Glow Salon", "businessName": "Glow Salon"},
        "organization": {"companyName": "Glow Pvt Ltd"},
        "preview": {"previewUrl": "https://example.cloudfront.net/previews/x.html", "appName": "Glow"},
    }
    return {"httpMethod": "POST", "headers": headers, "body": json.dumps(body)}


class TestSaveOnboarding(unittest.TestCase):
    def _save(self, user_id: str | None, side_effect=None):
        table = MagicMock()
        table.put_item.side_effect = side_effect
        with patch.dict(os.environ, _ENV, clear=True), \
             patch.object(onboarding_service, "_table", return_value=table):
            written = onboarding_service.save_onboarding("ws_1", {"a": 1}, {"b": 2}, user_id=user_id)
        return table, written

    def test_item_includes_user_id_partition_key(self):
        table, written = self._save("cognito-sub-1")
        item = table.put_item.call_args.kwargs["Item"]
        self.assertTrue(written)
        self.assertEqual(item["user_id"], "cognito-sub-1")
        self.assertEqual(item["workspace_id"], "ws_1")

    def test_missing_user_falls_back_to_workspace_scoped_key(self):
        table, _ = self._save(None)
        self.assertEqual(table.put_item.call_args.kwargs["Item"]["user_id"], "workspace#ws_1")

    def test_dynamodb_error_is_logged_not_raised(self):
        error = ClientError({"Error": {"Code": "ValidationException", "Message": "x"}}, "PutItem")
        _, written = self._save("cognito-sub-1", side_effect=error)
        self.assertFalse(written)

    def test_no_table_configured_is_noop(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(onboarding_service.save_onboarding("ws_1", {}, {}))


class TestOnboardingRoute(unittest.TestCase):
    def _call(self, event: dict, claims=None, validate_error=None):
        table = MagicMock()
        validate = MagicMock(return_value=claims, side_effect=validate_error)
        with patch.dict(os.environ, _ENV, clear=True), \
             patch.object(onboarding_service, "_table", return_value=table), \
             patch("api.create_order._validate_token", validate):
            res = routes_deploy._handle_onboarding(event, None)
        return res, table

    def test_verified_sub_becomes_user_id(self):
        res, table = self._call(_onboarding_event(), claims={"sub": "cognito-sub-42"})
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(table.put_item.call_args.kwargs["Item"]["user_id"], "cognito-sub-42")

    def test_invalid_token_does_not_block_onboarding(self):
        res, table = self._call(_onboarding_event(), validate_error=ValueError("bad token"))
        self.assertEqual(res["statusCode"], 200)
        self.assertTrue(table.put_item.call_args.kwargs["Item"]["user_id"].startswith("workspace#ws_"))

    def test_put_item_failure_still_returns_workspace(self):
        table = MagicMock()
        table.put_item.side_effect = ClientError({"Error": {"Code": "ValidationException"}}, "PutItem")
        with patch.dict(os.environ, _ENV, clear=True), \
             patch.object(onboarding_service, "_table", return_value=table), \
             patch("api.create_order._validate_token", return_value={"sub": "s"}):
            res = routes_deploy._handle_onboarding(_onboarding_event(), None)
        self.assertEqual(res["statusCode"], 200)
        self.assertIn("workspaceId", json.loads(res["body"])["workspace"])


if __name__ == "__main__":
    unittest.main()
