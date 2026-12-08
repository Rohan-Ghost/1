"""Tests for sf2_queue_consumer (EventBridge → SQS → consumer → sf2).

All AWS calls are mocked.
"""

from __future__ import annotations

import json
import os
import sys
import unittest
from typing import Any, Dict, List
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "zappora-backend"))

import sf2_queue_consumer as consumer  # noqa: E402
from services import sf2_trigger_service  # noqa: E402


def _eventbridge_body(payment_id: str) -> str:
    """Body as delivered by an EventBridge rule SQS target."""
    return json.dumps({
        "version": "0",
        "id": "evt-1",
        "detail-type": "SF2DeploymentRequested",
        "source": "zappora.payments",
        "detail": {
            "paymentId": payment_id,
            "razorpayPaymentId": "pay_RzpTestPayment123456",
            "executionName": "pay-estPayment123456",
        },
    })


def _event(bodies: List[str]) -> Dict[str, Any]:
    return {"Records": [{"messageId": f"m{i}", "body": body} for i, body in enumerate(bodies)]}


def _captured(payment_id: str) -> Dict[str, Any]:
    return {
        "payment_id": payment_id,
        "status": "captured",
        "razorpay_payment_id": "pay_RzpTestPayment123456",
        "deploy_payload": json.dumps({"projectId": "proj_1"}),
    }


class TestSf2QueueConsumer(unittest.TestCase):
    """Property 2: a captured payment produces exactly one sf2 execution."""

    def test_eventbridge_message_starts_sf2_once(self) -> None:
        execution = {"deploymentId": "pay-estPayment123456", "executionArn": "arn:x", "trigger": "eventbridge_sqs"}
        with patch.object(consumer, "get_by_payment_id_internal", return_value=_captured("pay_1")) as get, \
             patch.object(consumer, "trigger_sf2_for_payment", return_value=execution) as trigger:
            result = consumer.handler(_event([_eventbridge_body("pay_1")]), None)
        self.assertEqual(result, {"batchItemFailures": []})
        get.assert_called_once_with("pay_1")
        trigger.assert_called_once()
        self.assertEqual(trigger.call_args.kwargs["trigger"], "eventbridge_sqs")

    def test_duplicate_messages_start_only_one_execution(self) -> None:
        """Real trigger_sf2_for_payment: second delivery finds the running execution."""
        started: Dict[str, Any] = {}

        def fake_already_running(name: str):
            return {"deploymentId": name, "executionArn": f"arn:exec:{name}"} if name in started else None

        def fake_start(payload, execution_name, pipeline_version):
            started[execution_name] = True
            return {"deploymentId": execution_name, "executionArn": f"arn:exec:{execution_name}"}

        with patch.object(consumer, "get_by_payment_id_internal", side_effect=lambda pid: _captured(pid)), \
             patch.object(sf2_trigger_service, "_execution_already_running", side_effect=fake_already_running), \
             patch.object(sf2_trigger_service, "start_production_deployment", side_effect=fake_start) as start, \
             patch.object(sf2_trigger_service, "normalize_deploy_payload", side_effect=lambda p: p), \
             patch("services.payment_store.link_deployment"):
            result = consumer.handler(_event([_eventbridge_body("pay_1"), _eventbridge_body("pay_1")]), None)
        self.assertEqual(result, {"batchItemFailures": []})
        start.assert_called_once()

    def test_partial_batch_failure_reports_only_failed_message(self) -> None:
        execution = {"deploymentId": "pay-x", "executionArn": "arn:x"}

        def trigger(record, trigger):
            if record["payment_id"] == "pay_bad":
                raise RuntimeError("StartExecution throttled")
            return execution

        with patch.object(consumer, "get_by_payment_id_internal", side_effect=lambda pid: _captured(pid)), \
             patch.object(consumer, "trigger_sf2_for_payment", side_effect=trigger):
            result = consumer.handler(_event([_eventbridge_body("pay_ok"), _eventbridge_body("pay_bad")]), None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "m1"}]})

    def test_missing_record_is_retried(self) -> None:
        with patch.object(consumer, "get_by_payment_id_internal", return_value=None), \
             patch.object(consumer, "trigger_sf2_for_payment") as trigger:
            result = consumer.handler(_event([_eventbridge_body("pay_1")]), None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "m0"}]})
        trigger.assert_not_called()

    def test_not_startable_record_is_retried(self) -> None:
        with patch.object(consumer, "get_by_payment_id_internal", return_value=_captured("pay_1")), \
             patch.object(consumer, "trigger_sf2_for_payment", return_value=None):
            result = consumer.handler(_event([_eventbridge_body("pay_1")]), None)
        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "m0"}]})

    def test_malformed_body_is_dropped_not_retried(self) -> None:
        get = MagicMock()
        with patch.object(consumer, "get_by_payment_id_internal", get):
            result = consumer.handler(_event(["not json", json.dumps({"detail": {}})]), None)
        self.assertEqual(result, {"batchItemFailures": []})
        get.assert_not_called()

    def test_legacy_sqs_message_shape_is_accepted(self) -> None:
        self.assertEqual(consumer.parse_payment_id(json.dumps({"payment_id": "pay_legacy"})), "pay_legacy")


if __name__ == "__main__":
    unittest.main()
