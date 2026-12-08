"""Publish production deployment requests to EventBridge bus sf2-trigger."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.eventbridge_schema import (
    BUS_NAME_DEFAULT,
    EVENT_DETAIL_TYPE,
    EVENT_SOURCE,
)
from services.aws_resources import load_production_config


def _bus_name() -> str:
    env = os.environ.get("SF2_TRIGGER_BUS_NAME", "").strip()
    if env:
        return env
    cfg = load_production_config().get("eventBridge", {})
    return cfg.get("sf2TriggerBusName", BUS_NAME_DEFAULT)


def _client():
    return boto3.client("events")


def emit_sf2_deployment_requested(
    sf_payload: Dict[str, Any],
    execution_name: str,
    payment_id: Optional[str] = None,
    razorpay_order_id: Optional[str] = None,
    razorpay_payment_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Put event on the sf2 trigger bus. Rule → SQS → consumer Lambda → Step Functions."""
    detail = {
        "executionName": execution_name,
        "sfPayload": sf_payload,
        "paymentId": payment_id,
        "razorpayOrderId": razorpay_order_id,
        "razorpayPaymentId": razorpay_payment_id,
    }
    bus = _bus_name()
    try:
        response = _client().put_events(
            Entries=[
                {
                    "Source": EVENT_SOURCE,
                    "DetailType": EVENT_DETAIL_TYPE,
                    "EventBusName": bus,
                    "Detail": json.dumps(detail, default=str),
                }
            ]
        )
    except ClientError as exc:
        raise RuntimeError(f"EventBridge PutEvents failed: {exc.response['Error']['Message']}") from exc

    failed = response.get("FailedEntryCount", 0)
    if failed:
        entry = (response.get("Entries") or [{}])[0]
        raise RuntimeError(f"EventBridge PutEvents failed: {entry.get('ErrorCode')} {entry.get('ErrorMessage')}")

    return {
        "eventId": (response.get("Entries") or [{}])[0].get("EventId"),
        "eventBus": bus,
        "detailType": EVENT_DETAIL_TYPE,
        "executionName": execution_name,
    }
