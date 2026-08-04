"""
Razorpay webhook — payment.captured triggers sf2-production-deployment.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Dict

from services.payment_store import (
    get_by_order_id,
    get_by_razorpay_payment_id,
    mark_captured,
    new_payment_id,
    put_payment,
    record_webhook_event,
)
from services.step_functions_service import start_production_deployment


def _log(level: str, message: str, **fields: Any) -> None:
    print(json.dumps({"level": level, "message": message, **fields}, default=str))


def _verify_signature(body: bytes, signature: str, secret: str) -> bool:
    if not signature or not secret:
        return False
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(digest, signature)


def _build_deployment_payload(event_payload: Dict[str, Any], payment_entity: Dict[str, Any]) -> Dict[str, Any]:
    notes = payment_entity.get("notes") or {}
    return {
        "source": "razorpay_webhook",
        "event": event_payload.get("event"),
        "payment": {
            "razorpayPaymentId": payment_entity.get("id"),
            "razorpayOrderId": payment_entity.get("order_id"),
            "amount": payment_entity.get("amount"),
            "currency": payment_entity.get("currency"),
            "status": payment_entity.get("status"),
            "method": payment_entity.get("method"),
            "email": payment_entity.get("email"),
            "contact": payment_entity.get("contact"),
        },
        "planId": notes.get("plan_id") or notes.get("planId"),
        "workspace": notes.get("workspace"),
        "metadata": notes,
        "region": os.environ.get("AWS_REGION", "us-east-1"),
        "amplifyAppId": os.environ.get("AMPLIFY_APP_ID", "d20kfrefzf4l9a"),
        "cloudFrontDistributionIds": os.environ.get("CLOUDFRONT_DISTRIBUTION_IDS", "").split(","),
        "route53HostedZoneId": os.environ.get("ROUTE53_HOSTED_ZONE_ID", ""),
        "confirmedAt": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
    }


def handle_payment_captured(event_payload: Dict[str, Any]) -> Dict[str, Any]:
    payment_entity = (event_payload.get("payload") or {}).get("payment", {}).get("entity", {})
    razorpay_payment_id = payment_entity.get("id")
    razorpay_order_id = payment_entity.get("order_id")
    if not razorpay_payment_id:
        raise ValueError("Webhook payload missing payment id.")

    record_webhook_event(razorpay_payment_id, event_payload.get("event", "payment.captured"), event_payload)

    existing = get_by_razorpay_payment_id(razorpay_payment_id) or get_by_order_id(razorpay_order_id or "")
    if existing and existing.get("execution_arn") and existing.get("deployment_id"):
        return {
            "success": True,
            "deploymentId": existing["deployment_id"],
            "executionArn": existing["execution_arn"],
            "duplicate": True,
        }

    deployment_payload = _build_deployment_payload(event_payload, payment_entity)
    execution = start_production_deployment(
        deployment_payload,
        execution_name=f"pay-{razorpay_payment_id[-16:]}",
    )

    if existing:
        mark_captured(
            existing["payment_id"],
            razorpay_payment_id,
            source="webhook",
            extra={
                "deployment_id": execution["deploymentId"],
                "execution_arn": execution["executionArn"],
            },
        )
    else:
        now = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        put_payment(
            {
                "payment_id": new_payment_id(),
                "status": "captured",
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_order_id": razorpay_order_id,
                "deployment_id": execution["deploymentId"],
                "execution_arn": execution["executionArn"],
                "capture_source": "webhook",
                "provider": "razorpay",
                "amount_paise": payment_entity.get("amount"),
                "currency": payment_entity.get("currency") or "INR",
                "created_at": now,
                "updated_at": now,
                "captured_at": now,
            }
        )

    return {
        "success": True,
        "deploymentId": execution["deploymentId"],
        "executionArn": execution["executionArn"],
    }


def lambda_handler(event, context):
    secret = os.environ.get("RAZORPAY_WEBHOOK_SECRET") or os.environ.get("RAZORPAY_KEY_SECRET", "")
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    signature = headers.get("x-razorpay-signature", "")
    raw_body = event.get("body") or ""
    body_bytes = raw_body.encode("utf-8") if isinstance(raw_body, str) else raw_body

    if not _verify_signature(body_bytes, signature, secret):
        return {"statusCode": 401, "body": json.dumps({"error": "Invalid webhook signature."})}

    try:
        payload = json.loads(body_bytes)
    except json.JSONDecodeError:
        return {"statusCode": 400, "body": json.dumps({"error": "Invalid JSON body."})}

    event_type = payload.get("event", "")
    _log("info", "RAZORPAY_WEBHOOK", event_type=event_type)

    if event_type == "payment.captured":
        try:
            result = handle_payment_captured(payload)
            return {"statusCode": 200, "body": json.dumps(result)}
        except Exception as exc:
            _log("error", "WEBHOOK_DEPLOYMENT_FAILED", error=str(exc))
            return {"statusCode": 500, "body": json.dumps({"error": str(exc)})}

    return {"statusCode": 200, "body": json.dumps({"success": True, "ignored": event_type or "unknown"})}
