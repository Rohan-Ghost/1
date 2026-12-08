"""
SQS consumer that starts sf2 for verified, captured payments.

Flow: platform API publishes SF2DeploymentRequested to EventBridge → rule
delivers the event to SQS (zappora-sf2-deploy-queue) → this Lambda starts the
sf2 Step Function through trigger_sf2_for_payment (idempotent per payment).

The event only identifies the payment. The Step Functions input is the
deploy_payload stored on the payment record in DynamoDB.

Failure handling (ReportBatchItemFailures):
  - malformed body          → logged and dropped (retrying cannot fix it)
  - record missing / not
    startable / AWS error   → reported as a batch item failure and retried;
                              after maxReceiveCount the message goes to the DLQ
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

from services.payment_store import get_by_payment_id_internal
from services.sf2_trigger_service import trigger_sf2_for_payment

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

TRIGGER_NAME = "eventbridge_sqs"


class MalformedMessage(ValueError):
    """The SQS body cannot identify a payment; retrying will not help."""


def _log(level: int, message: str, **fields: Any) -> None:
    logger.log(level, json.dumps({"message": message, **fields}, default=str))


def parse_payment_id(body: Any) -> str:
    """Extract the payment id from an EventBridge envelope or a legacy SQS message."""
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError as exc:
            raise MalformedMessage("Body is not valid JSON.") from exc
    if not isinstance(body, dict):
        raise MalformedMessage("Body is not a JSON object.")

    detail = body.get("detail")
    if isinstance(detail, str):
        try:
            detail = json.loads(detail)
        except json.JSONDecodeError as exc:
            raise MalformedMessage("Event detail is not valid JSON.") from exc

    payment_id = (detail or {}).get("paymentId") if isinstance(detail, dict) else None
    payment_id = payment_id or body.get("payment_id")
    if not payment_id or not isinstance(payment_id, str):
        raise MalformedMessage("Message has no paymentId.")
    return payment_id


def process_payment(payment_id: str) -> Dict[str, Any]:
    """Start (or find) the sf2 execution for one payment. Raises to request a retry."""
    record = get_by_payment_id_internal(payment_id)
    if not record:
        raise LookupError(f"Payment record {payment_id} not found yet.")

    execution: Optional[Dict[str, Any]] = trigger_sf2_for_payment(record, trigger=TRIGGER_NAME)
    if not execution:
        raise RuntimeError(f"Payment {payment_id} is not ready to start sf2 (status={record.get('status')}).")
    return execution


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    failures: List[Dict[str, str]] = []
    for record in event.get("Records") or []:
        message_id = record.get("messageId", "")
        try:
            payment_id = parse_payment_id(record.get("body"))
        except MalformedMessage as exc:
            _log(logging.ERROR, "SF2_QUEUE_MESSAGE_DROPPED", message_id=message_id, reason=str(exc))
            continue

        try:
            execution = process_payment(payment_id)
        except Exception as exc:  # noqa: BLE001 - any failure should be retried via SQS
            _log(
                logging.WARNING,
                "SF2_QUEUE_RETRY",
                message_id=message_id,
                payment_id=payment_id,
                error_type=type(exc).__name__,
                error=str(exc)[:300],
            )
            failures.append({"itemIdentifier": message_id})
            continue

        _log(
            logging.INFO,
            "SF2_QUEUE_STARTED",
            message_id=message_id,
            payment_id=payment_id,
            execution_name=execution.get("deploymentId"),
            execution_arn=execution.get("executionArn"),
            trigger=execution.get("trigger"),
        )

    return {"batchItemFailures": failures}
