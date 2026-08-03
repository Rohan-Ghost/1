"""
Verify Razorpay checkout signature and mark payment captured.
"""

from __future__ import annotations

import hashlib
import hmac
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from services.payment_store import get_by_order_id, update_payment_record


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

    record = get_by_order_id(order_id)
    if record:
        update_payment_record(
            record["payment_id"],
            {
                "status": "captured",
                "razorpay_payment_id": payment_id,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    return {
        "success": True,
        "verified": True,
        "razorpayOrderId": order_id,
        "razorpayPaymentId": payment_id,
        "executionArn": (record or {}).get("execution_arn"),
        "deploymentId": (record or {}).get("deployment_id"),
    }


def payment_already_deployed(razorpay_order_id: str) -> Optional[Dict[str, str]]:
    record = get_by_order_id(razorpay_order_id)
    if not record:
        return None
    execution_arn = record.get("execution_arn")
    deployment_id = record.get("deployment_id")
    if execution_arn and deployment_id:
        return {"executionArn": execution_arn, "deploymentId": deployment_id}
    return None
