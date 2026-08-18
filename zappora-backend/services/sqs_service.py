"""
SQS queue for sf2 production deployment jobs.

Provides backpressure, DLQ routing, and idempotent enqueue via FIFO deduplication.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError


def _queue_url() -> Optional[str]:
    return os.environ.get("SF2_DEPLOY_QUEUE_URL") or None


def _client():
    return boto3.client("sqs")


def enqueue_sf2_deploy(
    *,
    payment_id: str,
    razorpay_payment_id: str,
    trigger: str = "api_deploy",
    deploy_payload: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Enqueue an sf2 deployment job. Returns immediately after SQS accept.

    Idempotency: FIFO MessageDeduplicationId = payment_id (5-minute window).
    When SF2_DEPLOY_QUEUE_URL is unset, returns queued=False so callers can
    fall back to direct sf2 trigger (local dev / legacy path).
    """
    queue_url = _queue_url()
    if not queue_url:
        return {"queued": False, "reason": "SF2_DEPLOY_QUEUE_URL not configured"}

    if not payment_id:
        raise ValueError("payment_id is required to enqueue sf2 deploy.")

    body = {
        "payment_id": payment_id,
        "razorpay_payment_id": razorpay_payment_id,
        "trigger": trigger,
        "idempotency_key": payment_id,
    }
    if deploy_payload is not None:
        body["deploy_payload"] = deploy_payload

    params: Dict[str, Any] = {
        "QueueUrl": queue_url,
        "MessageBody": json.dumps(body, default=str),
    }

    if queue_url.endswith(".fifo"):
        params["MessageGroupId"] = payment_id
        params["MessageDeduplicationId"] = payment_id

    try:
        response = _client().send_message(**params)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code == "InvalidParameterValue" and "deduplication" in str(exc).lower():
            return {"queued": True, "duplicate": True, "payment_id": payment_id}
        raise

    return {
        "queued": True,
        "message_id": response.get("MessageId"),
        "payment_id": payment_id,
    }


def parse_sf2_message(record: Dict[str, Any]) -> Dict[str, Any]:
    body = record.get("body") or "{}"
    if isinstance(body, str):
        return json.loads(body)
    return body
