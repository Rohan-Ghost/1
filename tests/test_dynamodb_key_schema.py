"""Every DynamoDB writer must include the table's key attributes.

Key schemas come from config/aws-production.json (dynamodb.keySchemas), which
scripts/check_dynamodb_key_schema.py verifies against the live tables before
deploy. A writer that drops a key (Step 10: onboarding without ``user_id``)
fails here instead of in production. All AWS calls are mocked.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from typing import Any, Callable, Dict
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "zappora-backend"))

from services import deployments_service, dynamodb_service, onboarding_service, payment_store  # noqa: E402
from tenant_runtime import repository  # noqa: E402

KEY_SCHEMAS: Dict[str, list] = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))["dynamodb"]["keySchemas"]


def _captured_item(target: Any, attr: str, call: Callable[[], Any], env: Dict[str, str] | None = None) -> Dict[str, Any]:
    table = MagicMock()
    with patch.dict(os.environ, env or {}, clear=False), patch.object(target, attr, return_value=table):
        call()
    table.put_item.assert_called_once()
    return table.put_item.call_args.kwargs["Item"]


class TestWritersIncludeKeySchema(unittest.TestCase):
    def assert_keys(self, table: str, item: Dict[str, Any]) -> None:
        for key in KEY_SCHEMAS[table]:
            self.assertTrue(item.get(key), f"{table} item missing key attribute {key!r}: {sorted(item)}")

    def test_onboarding(self):
        item = _captured_item(
            onboarding_service, "_table",
            lambda: onboarding_service.save_onboarding("ws_1", {}, {}, user_id="sub-1"),
            {"ONBOARDING_TABLE": "zappora-onboarding"},
        )
        self.assert_keys("zappora-onboarding", item)

    def test_onboarding_without_user(self):
        item = _captured_item(
            onboarding_service, "_table",
            lambda: onboarding_service.save_onboarding("ws_1", {}, {}),
            {"ONBOARDING_TABLE": "zappora-onboarding"},
        )
        self.assert_keys("zappora-onboarding", item)

    def test_deployments(self):
        item = _captured_item(
            deployments_service, "_table",
            lambda: deployments_service.save_deployment("pay-abc", {"status": "queued"}, {}),
            {"DEPLOYMENTS_TABLE": "zappora-deployments"},
        )
        self.assert_keys("zappora-deployments", item)

    def test_payments(self):
        item = _captured_item(payment_store, "_table", lambda: payment_store.put_payment({"payment_id": "pay_1"}))
        self.assert_keys("zappora-payments", item)

    def test_projects(self):
        item = _captured_item(dynamodb_service, "_table", lambda: dynamodb_service.put_project("u1", "p1", {}))
        self.assert_keys("zappora-projects", item)

    def test_tenants(self):
        item = _captured_item(repository, "_tenants_table", lambda: repository.put_tenant({"tenant_id": "t1"}))
        self.assert_keys("zappora-tenants", item)

    def test_tenant_data(self):
        item = _captured_item(repository, "_data_table", lambda: repository.put_entity("t1", "USER", {"email": "a@b.c"}))
        self.assert_keys("zappora-tenant-data", item)

    def test_tenant_data_types_do_not_collide(self):
        """USER#owner and STAFF#owner must be distinct items (sort key carries the type)."""
        table = MagicMock()
        with patch.object(repository, "_data_table", return_value=table):
            repository.put_entity("t1", "USER", {}, entity_id="owner")
            repository.put_entity("t1", "STAFF", {}, entity_id="owner")
        keys = {tuple(c.kwargs["Item"][k] for k in KEY_SCHEMAS["zappora-tenant-data"]) for c in table.put_item.call_args_list}
        self.assertEqual(len(keys), 2)

    def test_every_documented_table_has_keys(self):
        for table, keys in KEY_SCHEMAS.items():
            self.assertTrue(keys and all(isinstance(k, str) and k for k in keys), table)


GSIS: Dict[str, Dict[str, list]] = {
    k: v
    for k, v in json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))["dynamodb"]
    .get("globalSecondaryIndexes", {})
    .items()
    if not k.startswith("_")
}


class TestReadersMatchKeySchema(unittest.TestCase):
    """r3 failed: list_entities queried GSI by-type and get_entity keyed entity_sk on a table that had neither."""

    def test_get_entity_uses_table_key(self):
        table = MagicMock()
        table.get_item.return_value = {}
        with patch.object(repository, "_data_table", return_value=table):
            repository.get_entity("t1", "USER#owner")
        self.assertEqual(sorted(table.get_item.call_args.kwargs["Key"]), sorted(KEY_SCHEMAS["zappora-tenant-data"]))

    def test_list_entities_uses_documented_gsi(self):
        table = MagicMock()
        table.query.return_value = {"Items": []}
        with patch.object(repository, "_data_table", return_value=table):
            repository.list_entities("t1", "SERVICE")
        index = table.query.call_args.kwargs["IndexName"]
        self.assertIn(index, GSIS.get("zappora-tenant-data", {}), "IndexName not in config globalSecondaryIndexes")
        self.assertEqual(GSIS["zappora-tenant-data"][index], ["tenant_id", "entity_type"])


if __name__ == "__main__":
    unittest.main()
