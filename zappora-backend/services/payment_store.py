"""DynamoDB helpers for payments table (legacy Payments schema + zappora-payments)."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.aws_resources import table_name


def _uses_legacy_payments_schema() -> bool:
    table = (table_name("payments") or os.environ.get("PAYMENTS_TABLE") or "").strip()
    return table.lower() == "payments"


def _payment_id_key() -> str:
    return "paymentId" if _uses_legacy_payments_schema() else "payment_id"


def _table():
    name = table_name("payments") or os.environ.get("PAYMENTS_TABLE")
    if not name:
        raise RuntimeError("PAYMENTS_TABLE is not configured.")
    return boto3.resource("dynamodb").Table(name)


def _record_payment_id(record: Dict[str, Any]) -> str:
    return str(record.get(_payment_id_key()) or record.get("payment_id") or record.get("paymentId") or "")


def _order_id_field() -> str:
    return "orderId" if _uses_legacy_payments_schema() else "razorpay_order_id"


def _razorpay_payment_field() -> str:
    return "razorpayPaymentId" if _uses_legacy_payments_schema() else "razorpay_payment_id"


def get_by_order_id(razorpay_order_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_order_id:
        return None
    order_field = _order_id_field()
    try:
        response = _table().query(
            IndexName="razorpay_order_id-index",
            KeyConditionExpression="razorpay_order_id = :oid",
            ExpressionAttributeValues={":oid": razorpay_order_id},
            Limit=1,
        )
    except ClientError:
        response = _table().scan(
            FilterExpression=f"{order_field} = :oid",
            ExpressionAttributeValues={":oid": razorpay_order_id},
            Limit=1,
        )
    items = response.get("Items", [])
    if not items:
        return None
    record = items[0]
    # Normalize for callers expecting snake_case helpers.
    if _uses_legacy_payments_schema():
        record = {
            **record,
            "payment_id": record.get("paymentId"),
            "razorpay_order_id": record.get("orderId"),
            "razorpay_payment_id": record.get("razorpayPaymentId"),
            "execution_arn": record.get("executionArn") or record.get("execution_arn"),
            "deployment_id": record.get("deploymentId") or record.get("deployment_id"),
        }
    return record


def get_by_payment_id(razorpay_payment_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_payment_id:
        return None
    payment_field = _razorpay_payment_field()
    try:
        response = _table().query(
            IndexName="razorpay_payment_id-index",
            KeyConditionExpression="razorpay_payment_id = :pid",
            ExpressionAttributeValues={":pid": razorpay_payment_id},
            Limit=1,
        )
    except ClientError:
        response = _table().scan(
            FilterExpression=f"{payment_field} = :pid",
            ExpressionAttributeValues={":pid": razorpay_payment_id},
            Limit=1,
        )
    items = response.get("Items", [])
    if not items:
        return None
    record = items[0]
    if _uses_legacy_payments_schema():
        record = {
            **record,
            "payment_id": record.get("paymentId"),
            "razorpay_order_id": record.get("orderId"),
            "razorpay_payment_id": record.get("razorpayPaymentId"),
            "execution_arn": record.get("executionArn") or record.get("execution_arn"),
            "deployment_id": record.get("deploymentId") or record.get("deployment_id"),
        }
    return record


def update_payment_record(payment_id: str, updates: Dict[str, Any]) -> None:
    legacy = _uses_legacy_payments_schema()
    key_name = _payment_id_key()
    mapped_updates = dict(updates)
    if legacy:
        if "razorpay_payment_id" in mapped_updates:
            mapped_updates["razorpayPaymentId"] = mapped_updates.pop("razorpay_payment_id")
        if "updated_at" in mapped_updates:
            mapped_updates["updatedAt"] = mapped_updates.pop("updated_at")
        if "execution_arn" in mapped_updates:
            mapped_updates["executionArn"] = mapped_updates.pop("execution_arn")
        if "deployment_id" in mapped_updates:
            mapped_updates["deploymentId"] = mapped_updates.pop("deployment_id")
        if "status" in mapped_updates and isinstance(mapped_updates["status"], str):
            mapped_updates["status"] = mapped_updates["status"].upper()

    names: Dict[str, str] = {}
    values: Dict[str, Any] = {}
    parts = []
    for index, (key, value) in enumerate(mapped_updates.items()):
        name_token = f"#n{index}"
        value_token = f":v{index}"
        names[name_token] = key
        values[value_token] = value
        parts.append(f"{name_token} = {value_token}")
    _table().update_item(
        Key={key_name: payment_id},
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def build_pending_payment_record(
    payment_id: str,
    order_id: str,
    user_sub: str,
    plan: Dict[str, Any],
    amount_paise: int,
    currency: str,
    receipt: str,
) -> Dict[str, Any]:
    if _uses_legacy_payments_schema():
        return {
            "paymentId": payment_id,
            "orderId": order_id,
            "userId": user_sub,
            "planId": plan["plan_id"],
            "amount": amount_paise,
            "currency": currency,
            "status": "PENDING",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "receipt": receipt,
        }
    return {
        "payment_id": payment_id,
        "razorpay_order_id": order_id,
        "user_sub": user_sub,
        "plan_id": plan["plan_id"],
        "plan_name": plan["plan_name"],
        "amount": amount_paise,
        "currency": currency,
        "receipt": receipt,
        "status": "pending",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
