"""
Verify Razorpay checkout signature and persist payment in DynamoDB.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from typing import Any, Dict, Optional

from services.payment_store import ensure_captured_payment, get_by_order_id


def verify_checkout_signature(order_id: str, payment_id: str, signature: str, secret: str) -> bool:
    payload = f"{order_id}|{payment_id}"
    digest = hmac.new(secret.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def confirm_payment(payload: Dict[str, Any]) -> Dict[str, Any]:
    order_id = str(payload.get("razorpayOrderId", "")).strip()
    payment_id = str(payload.get("razorpayPaymentId", "")).strip()
    signature = str(payload.get("razorpaySignature", "")).strip()
    if not order_id or not payment_id or not signature:
        raise ValueError("razorpayOrderId, razorpayPaymentId, and razorpaySignature are required.")

    secret = os.environ.get("RAZORPAY_KEY_SECRET", "")
    if not secret:
        raise RuntimeError("RAZORPAY_KEY_SECRET is not configured.")

    if not verify_checkout_signature(order_id, payment_id, signature, secret):
        raise ValueError("Payment signature verification failed.")

    record = ensure_captured_payment(
        razorpay_order_id=order_id,
        razorpay_payment_id=payment_id,
        source="checkout",
        extra={"checkout_verified": True},
        plan_id=payload.get("planId"),
        user_id=payload.get("userId"),
    )

    return {
        "success": True,
        "verified": True,
        "paymentId": record.get("payment_id"),
        "razorpayOrderId": order_id,
        "razorpayPaymentId": payment_id,
        "executionArn": record.get("execution_arn"),
        "deploymentId": record.get("deployment_id"),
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
