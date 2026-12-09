"""
Razorpay webhook — payment.captured writes DynamoDB; EventBridge Pipe starts sf2.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from typing import Any, Dict

from services.payment_store import (
    capture_with_deploy_payload,
    get_by_order_id,
    get_by_razorpay_payment_id,
    record_webhook_event,
)
from services.step_functions_service import resolve_execution_arn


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
        "user_id": notes.get("user_id") or notes.get("userId"),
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
    if existing and existing.get("deployment_id"):
        execution_arn = existing.get("execution_arn") or resolve_execution_arn(existing["deployment_id"])
        return {
            "success": True,
            "deploymentId": existing["deployment_id"],
            "executionArn": execution_arn,
            "duplicate": True,
        }

    notes = payment_entity.get("notes") or {}
    deployment_payload = _build_deployment_payload(event_payload, payment_entity)
    record = capture_with_deploy_payload(
        razorpay_order_id=razorpay_order_id or "",
        razorpay_payment_id=razorpay_payment_id,
        deploy_payload=deployment_payload,
        source="webhook",
        plan_id=notes.get("plan_id") or notes.get("planId"),
        amount_paise=payment_entity.get("amount"),
        currency=payment_entity.get("currency"),
    )

    execution_name = f"pay-{razorpay_payment_id[-16:]}"
    return {
        "success": True,
        "deploymentId": execution_name,
        "executionArn": resolve_execution_arn(execution_name),
        "queued": True,
        "paymentId": record.get("payment_id"),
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
