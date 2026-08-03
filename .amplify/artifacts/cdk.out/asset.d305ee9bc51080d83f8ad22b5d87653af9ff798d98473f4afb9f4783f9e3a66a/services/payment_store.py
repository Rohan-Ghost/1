"""DynamoDB helpers for zappora-payments table."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.aws_resources import table_name


def _table():
    name = table_name("payments") or os.environ.get("PAYMENTS_TABLE")
    if not name:
        raise RuntimeError("PAYMENTS_TABLE is not configured.")
    return boto3.resource("dynamodb").Table(name)


def get_by_order_id(razorpay_order_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_order_id:
        return None
    try:
        response = _table().query(
            IndexName="razorpay_order_id-index",
            KeyConditionExpression="razorpay_order_id = :oid",
            ExpressionAttributeValues={":oid": razorpay_order_id},
            Limit=1,
        )
    except ClientError:
        response = _table().scan(
            FilterExpression="razorpay_order_id = :oid",
            ExpressionAttributeValues={":oid": razorpay_order_id},
            Limit=1,
        )
    items = response.get("Items", [])
    return items[0] if items else None


def get_by_payment_id(razorpay_payment_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_payment_id:
        return None
    try:
        response = _table().query(
            IndexName="razorpay_payment_id-index",
            KeyConditionExpression="razorpay_payment_id = :pid",
            ExpressionAttributeValues={":pid": razorpay_payment_id},
            Limit=1,
        )
    except ClientError:
        response = _table().scan(
            FilterExpression="razorpay_payment_id = :pid",
            ExpressionAttributeValues={":pid": razorpay_payment_id},
            Limit=1,
        )
    items = response.get("Items", [])
    return items[0] if items else None


def update_payment_record(payment_id: str, updates: Dict[str, Any]) -> None:
    expression_parts = []
    values: Dict[str, Any] = {}
    for key, value in updates.items():
        expression_parts.append(f"{key} = :{key}")
        values[f":{key}"] = value
    _table().update_item(
        Key={"payment_id": payment_id},
        UpdateExpression="SET " + ", ".join(expression_parts),
        ExpressionAttributeValues=values,
    )
