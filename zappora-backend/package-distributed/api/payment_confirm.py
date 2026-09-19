"""
Verify Razorpay checkout signature and persist payment in DynamoDB.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any, Dict, Optional

from services.payment_store import (
    confirm_and_queue_deploy,
    get_by_order_id,
    mark_verified_checkout,
)


def verify_checkout_signature(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    payload = f"{order_id}|{payment_id}"
    digest = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def _require_secret() -> str:
    secret = os.environ.get("RAZORPAY_KEY_SECRET", "")
    if not secret:
        raise RuntimeError("RAZORPAY_KEY_SECRET is not configured.")
    return secret


def confirm_payment(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Verify checkout signature and mark payment verified (does not start sf2)."""
    order_id = str(payload.get("razorpayOrderId", "")).strip()
    payment_id = str(payload.get("razorpayPaymentId", "")).strip()
    signature = str(payload.get("razorpaySignature", "")).strip()
    if not order_id or not payment_id or not signature:
        raise ValueError("razorpayOrderId, razorpayPaymentId, and razorpaySignature are required.")

    if not verify_checkout_signature(order_id, payment_id, signature, _require_secret()):
        raise ValueError("Payment signature verification failed.")

    record = mark_verified_checkout(
        order_id,
        payment_id,
        plan_id=payload.get("planId"),
        user_id=payload.get("userId"),
    )

    return {
        "success": True,
        "verified": True,
        "paymentId": record.get("payment_id"),
        "razorpayOrderId": order_id,
        "razorpayPaymentId": payment_id,
        "status": record.get("status"),
        "executionArn": record.get("execution_arn"),
        "deploymentId": record.get("deployment_id"),
    }


def confirm_and_queue_deploy_from_checkout(
    payload: Dict[str, Any],
    deploy_payload: Dict[str, Any],
) -> Dict[str, Any]:
    """Verify signature, write captured + deploy_payload to DynamoDB (pipe → sf2)."""
    order_id = str(payload.get("razorpayOrderId", "")).strip()
    payment_id = str(payload.get("razorpayPaymentId", "")).strip()
    signature = str(payload.get("razorpaySignature", "")).strip()
    if not order_id or not payment_id or not signature:
        raise ValueError("razorpayOrderId, razorpayPaymentId, and razorpaySignature are required.")

    if not verify_checkout_signature(order_id, payment_id, signature, _require_secret()):
        raise ValueError("Payment signature verification failed.")

    result = confirm_and_queue_deploy(order_id, payment_id, deploy_payload)
    return {
        "success": True,
        "verified": True,
        "paymentId": result.get("payment_id"),
        "razorpayOrderId": order_id,
        "razorpayPaymentId": payment_id,
        "deploymentId": result.get("deployment_id"),
        "executionArn": result.get("execution_arn"),
        "duplicate": result.get("duplicate", False),
        "queued": result.get("queued", True),
    }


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
