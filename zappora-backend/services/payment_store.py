"""DynamoDB access for table zappora-payments (production payment records)."""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.aws_resources import table_name
from services.payments_schema import (
    GSI_BY_ORDER,
    GSI_BY_RAZORPAY_PAYMENT,
    PK_PREFIX,
    SK_VALUE,
    STATUS_CAPTURED,
    STATUS_PENDING,
    STATUS_VERIFIED,
    TABLE_NAME_DEFAULT,
)
from services.step_functions_service import resolve_execution_arn

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def payment_key(payment_id: str) -> Dict[str, str]:
    """Primary key for a payment item in the live pk/sk table schema."""
    if not payment_id:
        raise ValueError("payment_id is required.")
    return {"pk": f"{PK_PREFIX}{payment_id}", "sk": SK_VALUE}


def with_keys(item: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of ``item`` with pk/sk derived from its payment_id."""
    return {**item, **payment_key(str(item.get("payment_id") or ""))}


def _table_name() -> str:
    name = table_name("payments") or os.environ.get("PAYMENTS_TABLE") or TABLE_NAME_DEFAULT
    if not name:
        raise RuntimeError("PAYMENTS_TABLE is not configured.")
    return name


def _table():
    return boto3.resource("dynamodb").Table(_table_name())


def new_payment_id() -> str:
    return f"pay_{uuid.uuid4().hex[:12]}"


def _normalize_record(item: Dict[str, Any]) -> Dict[str, Any]:
    """Expose stable snake_case keys for application code."""
    return {
        **item,
        "payment_id": item.get("payment_id"),
        "razorpay_order_id": item.get("razorpay_order_id"),
        "razorpay_payment_id": item.get("razorpay_payment_id"),
        "execution_arn": item.get("execution_arn"),
        "deployment_id": item.get("deployment_id"),
        "user_id": item.get("user_id"),
        "plan_id": item.get("plan_id"),
        "status": item.get("status"),
        "amount_paise": item.get("amount_paise"),
    }


def save_pending_payment(
    user_id: str,
    plan: Dict[str, Any],
    razorpay_order_id: str,
    amount_paise: int,
    currency: str,
    receipt: str,
    payment_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a pending payment row when Razorpay order is created."""
    payment_id = payment_id or new_payment_id()
    now = _now_iso()
    item = {
        "payment_id": payment_id,
        "status": STATUS_PENDING,
        "amount_paise": int(amount_paise),
        "currency": currency or "INR",
        "plan_id": plan.get("plan_id") or plan.get("planId"),
        "plan_name": plan.get("plan_name") or plan.get("planName") or "",
        "user_id": user_id,
        "razorpay_order_id": razorpay_order_id,
        "receipt": receipt,
        "provider": "razorpay",
        "created_at": now,
        "updated_at": now,
    }
    _table().put_item(Item=with_keys(item))
    return _normalize_record(item)


def get_by_order_id(razorpay_order_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_order_id:
        return None
    try:
        response = _table().query(
            IndexName=GSI_BY_ORDER,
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
    return _normalize_record(items[0]) if items else None


def get_by_razorpay_payment_id(razorpay_payment_id: str) -> Optional[Dict[str, Any]]:
    if not razorpay_payment_id:
        return None
    try:
        response = _table().query(
            IndexName=GSI_BY_RAZORPAY_PAYMENT,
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
    return _normalize_record(items[0]) if items else None


def update_payment(payment_id: str, updates: Dict[str, Any]) -> None:
    if not payment_id:
        raise ValueError("payment_id is required.")
    updates = {**updates, "updated_at": _now_iso()}
    names: Dict[str, str] = {}
    values: Dict[str, Any] = {}
    parts = []
    for index, (key, value) in enumerate(updates.items()):
        name_token = f"#n{index}"
        value_token = f":v{index}"
        names[name_token] = key
        values[value_token] = value
        parts.append(f"{name_token} = {value_token}")
    _table().update_item(
        Key=payment_key(payment_id),
        UpdateExpression="SET " + ", ".join(parts),
        ExpressionAttributeNames=names,
        ExpressionAttributeValues=values,
    )


def mark_captured(
    payment_id: str,
    razorpay_payment_id: str,
    source: str = "checkout",
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    payload = {
        "status": STATUS_CAPTURED,
        "razorpay_payment_id": razorpay_payment_id,
        "captured_at": _now_iso(),
        "capture_source": source,
    }
    if extra:
        payload.update(extra)
    update_payment(payment_id, payload)


def link_deployment(payment_id: str, deployment_id: str, execution_arn: str) -> None:
    update_payment(
        payment_id,
        {
            "deployment_id": deployment_id,
            "execution_arn": execution_arn,
            "status": STATUS_CAPTURED,
            "sf_triggered_at": _now_iso(),
        },
    )


def payment_already_deployed(razorpay_order_id: str) -> Optional[Dict[str, str]]:
    record = get_by_order_id(razorpay_order_id)
    if not record:
        return None
    deployment_id = record.get("deployment_id")
    if not deployment_id:
        return None
    execution_arn = record.get("execution_arn")
    if not execution_arn:
        from services.step_functions_service import resolve_execution_arn

        execution_arn = resolve_execution_arn(deployment_id)
    return {"executionArn": execution_arn, "deploymentId": deployment_id}


def get_by_payment_id_internal(payment_id: str) -> Optional[Dict[str, Any]]:
    if not payment_id:
        return None
    response = _table().get_item(Key=payment_key(payment_id))
    item = response.get("Item")
    return _normalize_record(item) if item else None


def _queue_sf2_deploy(
    payment_id: str,
    razorpay_payment_id: str,
    deploy_payload: Dict[str, Any],
    trigger: str,
    razorpay_order_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Request an sf2 deployment for a verified, captured payment.

    Production: publish SF2DeploymentRequested to the EventBridge bus. A rule
    delivers it to SQS, and the queue consumer starts sf2 idempotently.
    Fallback: start sf2 directly when no bus is configured (local dev) or when
    PutEvents fails, so a paid customer is never left without a deployment.

    The returned execution_arn is None until sf2 has actually started; callers
    poll by deployment_id (the deterministic execution name).
    """
    execution_name = f"pay-{razorpay_payment_id[-16:]}" if razorpay_payment_id else payment_id

    if os.environ.get("SF2_TRIGGER_BUS_NAME", "").strip():
        from services.eventbridge_service import emit_sf2_deployment_requested

        try:
            event = emit_sf2_deployment_requested(
                _event_payload_summary(deploy_payload),
                execution_name,
                payment_id=payment_id,
                razorpay_order_id=razorpay_order_id,
                razorpay_payment_id=razorpay_payment_id,
            )
        except RuntimeError:
            logger.exception(
                "SF2 event publish failed; starting sf2 directly",
                extra={"payment_id": payment_id, "execution_name": execution_name},
            )
        else:
            return {
                "queued": True,
                "deployment_id": execution_name,
                "execution_arn": None,
                "event_id": event.get("eventId"),
                "duplicate": False,
            }

    from services.sf2_trigger_service import trigger_sf2_for_payment

    record = get_by_payment_id_internal(payment_id) or {}
    execution = trigger_sf2_for_payment(record, trigger=trigger)
    if execution:
        return {
            "queued": True,
            "deployment_id": execution["deploymentId"],
            "execution_arn": execution["executionArn"],
        }
    return {
        "queued": True,
        "deployment_id": execution_name,
        "execution_arn": None,
    }


def _event_payload_summary(deploy_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Small, non-sensitive summary for the event (full payload stays in DynamoDB)."""
    workspace = deploy_payload.get("workspace") or {}
    plan = deploy_payload.get("plan") or {}
    return {
        "projectId": deploy_payload.get("projectId") or deploy_payload.get("project_id"),
        "planId": deploy_payload.get("planId") or plan.get("planId"),
        "workspaceId": workspace.get("workspaceId"),
        "source": deploy_payload.get("source"),
    }


def confirm_and_queue_deploy(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    deploy_payload: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Write payment as captured with deploy_payload to DynamoDB, then publish
    SF2DeploymentRequested (EventBridge → SQS → consumer → sf2).
    """
    if not razorpay_order_id or not razorpay_payment_id:
        raise ValueError("razorpay_order_id and razorpay_payment_id are required.")

    existing = get_by_order_id(razorpay_order_id)
    if existing and existing.get("deployment_id"):
        execution_arn = existing.get("execution_arn")
        if not execution_arn:
            from services.step_functions_service import resolve_execution_arn

            execution_arn = resolve_execution_arn(existing["deployment_id"])
        return {
            "payment_id": existing["payment_id"],
            "deployment_id": existing["deployment_id"],
            "execution_arn": execution_arn,
            "duplicate": True,
        }

    now = _now_iso()
    deploy_json = json.dumps(deploy_payload, default=str)
    execution_name = f"pay-{razorpay_payment_id[-16:]}"

    if existing:
        update_payment(
            existing["payment_id"],
            {
                "status": STATUS_CAPTURED,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_order_id": razorpay_order_id,
                "deploy_payload": deploy_json,
                "captured_at": now,
                "capture_source": "api_deploy",
                "checkout_verified": True,
            },
        )
        payment_id = existing["payment_id"]
    else:
        payment_id = new_payment_id()
        put_payment(
            {
                "payment_id": payment_id,
                "status": STATUS_CAPTURED,
                "razorpay_order_id": razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "deploy_payload": deploy_json,
                "provider": "razorpay",
                "capture_source": "api_deploy",
                "checkout_verified": True,
                "created_at": now,
                "updated_at": now,
                "captured_at": now,
            }
        )

    queued = _queue_sf2_deploy(
        payment_id,
        razorpay_payment_id,
        deploy_payload,
        trigger="api_deploy",
        razorpay_order_id=razorpay_order_id,
    )
    return {
        "payment_id": payment_id,
        "deployment_id": queued["deployment_id"],
        "execution_arn": queued["execution_arn"],
        "queued": True,
        "duplicate": queued.get("duplicate", False),
    }


def mark_verified_checkout(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    plan_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Signature verified only — does not queue sf2 (no deploy_payload)."""
    record = get_by_order_id(razorpay_order_id) or get_by_razorpay_payment_id(razorpay_payment_id)
    now = _now_iso()
    if record:
        if record.get("status") == STATUS_CAPTURED:
            return record
        update_payment(
            record["payment_id"],
            {
                "status": STATUS_VERIFIED,
                "razorpay_payment_id": razorpay_payment_id,
                "checkout_verified": True,
                "verified_at": now,
            },
        )
        return get_by_order_id(razorpay_order_id) or record

    payment_id = new_payment_id()
    put_payment(
        {
            "payment_id": payment_id,
            "status": STATUS_VERIFIED,
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": razorpay_payment_id,
            "checkout_verified": True,
            "provider": "razorpay",
            "verified_at": now,
            "created_at": now,
            "updated_at": now,
            "plan_id": plan_id,
            "user_id": user_id,
        }
    )
    return _normalize_record(get_by_payment_id_internal(payment_id) or {})


def capture_with_deploy_payload(
    razorpay_order_id: str,
    razorpay_payment_id: str,
    deploy_payload: Dict[str, Any],
    source: str = "webhook",
    plan_id: Optional[str] = None,
    amount_paise: Optional[int] = None,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    """Webhook path: captured + deploy_payload in one write, then publish the sf2 event."""
    existing = get_by_order_id(razorpay_order_id) or get_by_razorpay_payment_id(razorpay_payment_id)
    if existing and existing.get("deployment_id"):
        return existing

    now = _now_iso()
    deploy_json = json.dumps(deploy_payload, default=str)

    if existing:
        update_payment(
            existing["payment_id"],
            {
                "status": STATUS_CAPTURED,
                "razorpay_payment_id": razorpay_payment_id,
                "deploy_payload": deploy_json,
                "captured_at": now,
                "capture_source": source,
            },
        )
        record = get_by_order_id(razorpay_order_id) or existing
    else:
        payment_id = new_payment_id()
        item = {
            "payment_id": payment_id,
            "status": STATUS_CAPTURED,
            "razorpay_order_id": razorpay_order_id,
            "razorpay_payment_id": razorpay_payment_id,
            "deploy_payload": deploy_json,
            "capture_source": source,
            "provider": "razorpay",
            "created_at": now,
            "updated_at": now,
            "captured_at": now,
        }
        if plan_id:
            item["plan_id"] = plan_id
        if amount_paise is not None:
            item["amount_paise"] = int(amount_paise)
        if currency:
            item["currency"] = currency
        put_payment(item)
        record = _normalize_record(item)

    _queue_sf2_deploy(
        record["payment_id"],
        razorpay_payment_id,
        deploy_payload,
        trigger=source,
        razorpay_order_id=razorpay_order_id,
    )
    return record


def mark_sf2_triggered(
    payment_id: str,
    execution_name: str,
    event_id: Optional[str] = None,
) -> None:
    updates: Dict[str, Any] = {
        "deployment_id": execution_name,
        "sf_triggered_at": _now_iso(),
    }
    if event_id:
        updates["sf_trigger_event_id"] = event_id
    update_payment(payment_id, updates)


def record_webhook_event(
    razorpay_payment_id: str,
    event_type: str,
    payload: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Attach webhook metadata to an existing payment row."""
    record = get_by_razorpay_payment_id(razorpay_payment_id) or get_by_order_id(
        (payload.get("payload") or {}).get("payment", {}).get("entity", {}).get("order_id") or ""
    )
    if not record:
        return None
    update_payment(
        record["payment_id"],
        {
            "webhook_event": event_type,
            "webhook_received_at": _now_iso(),
            "webhook_payload": json.dumps(payload),
        },
    )
    return record


# Backwards-compatible aliases used elsewhere in the codebase
def update_payment_record(payment_id: str, updates: Dict[str, Any]) -> None:
    update_payment(payment_id, updates)


def get_by_payment_id(razorpay_payment_id: str) -> Optional[Dict[str, Any]]:
    return get_by_razorpay_payment_id(razorpay_payment_id)


def build_pending_payment_record(
    payment_id: str,
    order_id: str,
    user_sub: str,
    plan: Dict[str, Any],
    amount_paise: int,
    currency: str,
    receipt: str,
) -> Dict[str, Any]:
    """Build a pending payment item (does not write to DynamoDB)."""
    now = _now_iso()
    return {
        "payment_id": payment_id,
        "status": STATUS_PENDING,
        "amount_paise": int(amount_paise),
        "currency": currency or "INR",
        "plan_id": plan.get("plan_id") or plan.get("planId"),
        "plan_name": plan.get("plan_name") or plan.get("planName") or "",
        "user_id": user_sub,
        "razorpay_order_id": order_id,
        "receipt": receipt,
        "provider": "razorpay",
        "created_at": now,
        "updated_at": now,
    }


def put_payment(item: Dict[str, Any]) -> None:
    _table().put_item(Item=with_keys(item))
