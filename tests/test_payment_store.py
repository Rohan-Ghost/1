"""Tests for services.payment_store against the live zappora-payments schema.

The live table is keyed by pk (HASH) + sk (RANGE) with GSIs order-id-index and
payment-id-index. After payment confirmation the platform publishes an
SF2DeploymentRequested event to EventBridge (bus -> SQS -> consumer -> SF2).

All AWS calls are mocked. No real Razorpay credentials are used.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import unittest
from typing import Any, Dict
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

from api import payment_confirm  # noqa: E402
from services import payment_store  # noqa: E402
from services import sf2_trigger_service  # noqa: E402

BUS_NAME = "zappora-sf2-trigger"
QUEUE_URL = "https://sqs.us-east-1.amazonaws.com/343665659284/zappora-sf2-deploy-queue"
TEST_SECRET = "unit-test-secret-not-real"


def _table() -> MagicMock:
    table = MagicMock()
    table.query.return_value = {"Items": []}
    table.scan.return_value = {"Items": []}
    table.get_item.return_value = {}
    return table


def _events_client() -> MagicMock:
    events = MagicMock()
    events.put_events.return_value = {"FailedEntryCount": 0, "Entries": [{"EventId": "evt-1"}]}
    return events


def _sqs_client() -> MagicMock:
    sqs = MagicMock()
    sqs.send_message.return_value = {"MessageId": "msg-1"}
    return sqs


def _deploy_payload() -> Dict[str, Any]:
    return {"projectId": "proj_1", "planId": "growth", "workspace": {"workspaceId": "ws_1"}}


class TestBugConditionExploration(unittest.TestCase):
    """Property 1 and 2 (bug condition). These fail on the unfixed code."""

    def test_save_pending_payment_writes_pk_and_sk(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.save_pending_payment(
                "user_1", {"plan_id": "growth"}, "order_1", 100000, "INR", "rcpt_1", payment_id="pay_abc"
            )
        item = table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item.get("pk"), "PAYMENT#pay_abc")
        self.assertEqual(item.get("sk"), "PAYMENT")
        self.assertEqual(item["payment_id"], "pay_abc")

    def test_put_payment_writes_pk_and_sk(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.put_payment({"payment_id": "pay_xyz", "status": "captured"})
        item = table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item.get("pk"), "PAYMENT#pay_xyz")
        self.assertEqual(item.get("sk"), "PAYMENT")
        self.assertEqual(item["payment_id"], "pay_xyz")

    def test_update_payment_uses_pk_sk_key(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.update_payment("pay_abc", {"status": "verified"})
        self.assertEqual(table.update_item.call_args.kwargs["Key"], {"pk": "PAYMENT#pay_abc", "sk": "PAYMENT"})

    def test_get_by_payment_id_internal_uses_pk_sk_key(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.get_by_payment_id_internal("pay_abc")
        self.assertEqual(table.get_item.call_args.kwargs["Key"], {"pk": "PAYMENT#pay_abc", "sk": "PAYMENT"})

    def test_get_by_order_id_uses_live_index(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.get_by_order_id("order_1")
        self.assertEqual(table.query.call_args.kwargs["IndexName"], "order-id-index")

    def test_get_by_razorpay_payment_id_uses_live_index(self) -> None:
        table = _table()
        with patch.object(payment_store, "_table", return_value=table):
            payment_store.get_by_razorpay_payment_id("pay_rzp_1")
        self.assertEqual(table.query.call_args.kwargs["IndexName"], "payment-id-index")

    def _assert_one_sf2_event(self, events: MagicMock, payment_id: str, razorpay_payment_id: str) -> None:
        events.put_events.assert_called_once()
        entry = events.put_events.call_args.kwargs["Entries"][0]
        self.assertEqual(entry["Source"], "zappora.payments")
        self.assertEqual(entry["DetailType"], "SF2DeploymentRequested")
        self.assertEqual(entry["EventBusName"], BUS_NAME)
        detail = json.loads(entry["Detail"])
        self.assertEqual(detail["paymentId"], payment_id)
        self.assertEqual(detail["razorpayPaymentId"], razorpay_payment_id)
        self.assertEqual(detail["executionName"], f"pay-{razorpay_payment_id[-16:]}")

    def test_checkout_confirm_publishes_event_and_no_fabricated_arn(self) -> None:
        table, events, sqs = _table(), _events_client(), _sqs_client()
        env = {"SF2_TRIGGER_BUS_NAME": BUS_NAME, "SF2_DEPLOY_QUEUE_URL": QUEUE_URL}
        with patch.dict(os.environ, env), \
             patch.object(payment_store, "_table", return_value=table), \
             patch("services.eventbridge_service._client", return_value=events), \
             patch("services.sqs_service._client", return_value=sqs), \
             patch.object(sf2_trigger_service, "trigger_sf2_for_payment", return_value=None):
            result = payment_store.confirm_and_queue_deploy("order_1", "pay_RzpTestPayment123456", _deploy_payload())
        self._assert_one_sf2_event(events, result["payment_id"], "pay_RzpTestPayment123456")
        self.assertIsNone(result["execution_arn"])
        self.assertEqual(result["deployment_id"], f"pay-{'pay_RzpTestPayment123456'[-16:]}")

    def test_webhook_capture_publishes_event(self) -> None:
        table, events, sqs = _table(), _events_client(), _sqs_client()
        env = {"SF2_TRIGGER_BUS_NAME": BUS_NAME, "SF2_DEPLOY_QUEUE_URL": QUEUE_URL}
        with patch.dict(os.environ, env), \
             patch.object(payment_store, "_table", return_value=table), \
             patch("services.eventbridge_service._client", return_value=events), \
             patch("services.sqs_service._client", return_value=sqs), \
             patch.object(sf2_trigger_service, "trigger_sf2_for_payment", return_value=None):
            record = payment_store.capture_with_deploy_payload("order_2", "pay_WebhookPayment0001", _deploy_payload())
        self._assert_one_sf2_event(events, record["payment_id"], "pay_WebhookPayment0001")


class TestPreservation(unittest.TestCase):
    """Property 4 (preservation). These pass on both the unfixed and fixed code."""

    def test_normalize_record_fields(self) -> None:
        item = {
            "payment_id": "pay_1",
            "status": "captured",
            "amount_paise": 100000,
            "plan_id": "growth",
            "user_id": "user_1",
            "razorpay_order_id": "order_1",
            "razorpay_payment_id": "pay_rzp_1",
            "deployment_id": "pay-rzp_1",
            "execution_arn": "arn:aws:states:us-east-1:111111111111:execution:sm:pay-rzp_1",
        }
        normalized = payment_store._normalize_record(item)
        for key, value in item.items():
            self.assertEqual(normalized[key], value)

    def test_build_pending_payment_record_shape(self) -> None:
        record = payment_store.build_pending_payment_record(
            "pay_1", "order_1", "user_1", {"plan_id": "growth", "plan_name": "Growth"}, 100000, "INR", "rcpt_1"
        )
        self.assertEqual(
            set(record),
            {
                "payment_id", "status", "amount_paise", "currency", "plan_id", "plan_name",
                "user_id", "razorpay_order_id", "receipt", "provider", "created_at", "updated_at",
            },
        )
        self.assertEqual(record["status"], "pending")
        self.assertEqual(record["provider"], "razorpay")

    def _run_checkout_without_bus(self) -> tuple[MagicMock, MagicMock, Dict[str, Any]]:
        table = _table()
        env = {k: v for k, v in os.environ.items() if k not in ("SF2_TRIGGER_BUS_NAME", "SF2_DEPLOY_QUEUE_URL")}
        with patch.dict(os.environ, env, clear=True), \
             patch.object(payment_store, "_table", return_value=table), \
             patch.object(sf2_trigger_service, "trigger_sf2_for_payment", return_value=None) as direct:
            result = payment_store.confirm_and_queue_deploy("order_1", "pay_LocalDevPayment001", _deploy_payload())
        return table, direct, result

    def test_captured_item_keeps_trigger_fields(self) -> None:
        table, _, result = self._run_checkout_without_bus()
        item = table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["payment_id"], result["payment_id"])
        self.assertEqual(item["status"], "captured")
        self.assertEqual(item["razorpay_order_id"], "order_1")
        self.assertEqual(item["razorpay_payment_id"], "pay_LocalDevPayment001")
        self.assertEqual(json.loads(item["deploy_payload"]), _deploy_payload())

    def test_local_dev_without_bus_starts_sf2_directly(self) -> None:
        _, direct, _ = self._run_checkout_without_bus()
        direct.assert_called_once()

    def test_trigger_returns_existing_execution(self) -> None:
        record = {
            "payment_id": "pay_1",
            "razorpay_payment_id": "pay_rzp_1",
            "deployment_id": "pay-pay_rzp_1",
            "execution_arn": "arn:aws:states:us-east-1:111111111111:execution:sm:pay-pay_rzp_1",
            "status": "captured",
            "deploy_payload": "{}",
        }
        with patch.object(sf2_trigger_service, "start_production_deployment") as start:
            result = sf2_trigger_service.trigger_sf2_for_payment(record)
        start.assert_not_called()
        self.assertEqual(result["trigger"], "existing")
        self.assertEqual(result["executionArn"], record["execution_arn"])

    def test_valid_checkout_signature_is_accepted(self) -> None:
        digest = hmac.new(TEST_SECRET.encode(), b"order_1|pay_1", hashlib.sha256).hexdigest()
        self.assertTrue(payment_confirm.verify_checkout_signature("order_1", "pay_1", digest, TEST_SECRET))
        self.assertFalse(payment_confirm.verify_checkout_signature("order_1", "pay_1", "bad", TEST_SECRET))

    def test_invalid_signature_rejected_before_any_write_or_event(self) -> None:
        table, events = _table(), _events_client()
        payload = {"razorpayOrderId": "order_1", "razorpayPaymentId": "pay_1", "razorpaySignature": "bad"}
        with patch.dict(os.environ, {"RAZORPAY_KEY_SECRET": TEST_SECRET, "SF2_TRIGGER_BUS_NAME": BUS_NAME}), \
             patch.object(payment_store, "_table", return_value=table), \
             patch("services.eventbridge_service._client", return_value=events):
            with self.assertRaises(ValueError):
                payment_confirm.confirm_and_queue_deploy_from_checkout(payload, _deploy_payload())
        table.put_item.assert_not_called()
        table.update_item.assert_not_called()
        events.put_events.assert_not_called()


if __name__ == "__main__":
    unittest.main()
