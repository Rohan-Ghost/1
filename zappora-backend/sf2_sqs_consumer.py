"""
SQS consumer — processes sf2 deploy jobs with idempotency via payment record state.

Messages are enqueued after payment capture (API or webhook). DLQ receives messages
after maxReceiveCount failures.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List

from services.payment_store import get_by_payment_id_internal
from services.sf2_trigger_service import trigger_sf2_for_payment
from services.sqs_service import parse_sf2_message


def _process_message(body: Dict[str, Any]) -> Dict[str, Any]:
    payment_id = body.get("payment_id")
    if not payment_id:
        raise ValueError("SQS message missing payment_id")

    record = get_by_payment_id_internal(payment_id)
    if not record:
        raise ValueError(f"Payment record not found: {payment_id}")

    if record.get("execution_arn") or record.get("sf_triggered_at"):
        return {
            "skipped": True,
            "reason": "already_triggered",
            "payment_id": payment_id,
            "deployment_id": record.get("deployment_id"),
        }

    trigger = body.get("trigger") or "sqs_consumer"
    execution = trigger_sf2_for_payment(record, trigger=trigger)
    if not execution:
        raise RuntimeError(f"sf2 trigger returned no execution for payment {payment_id}")

    return {
        "success": True,
        "payment_id": payment_id,
        "deploymentId": execution.get("deploymentId"),
        "executionArn": execution.get("executionArn"),
        "trigger": execution.get("trigger", trigger),
    }


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    records: List[Dict[str, Any]] = event.get("Records") or []
    results = []
    failures = []

    for record in records:
        message_id = record.get("messageId", "")
        try:
            body = parse_sf2_message(record)
            outcome = _process_message(body)
            results.append({"messageId": message_id, **outcome})
            print(json.dumps({"level": "info", "message": "SF2_SQS_PROCESSED", **outcome}))
        except Exception as exc:
            print(
                json.dumps(
                    {
                        "level": "error",
                        "message": "SF2_SQS_FAILED",
                        "messageId": message_id,
                        "error": str(exc),
                    }
                )
            )
            failures.append({"itemIdentifier": message_id})

    if failures:
        return {"batchItemFailures": failures}

    return {"success": True, "processed": len(results), "results": results}
