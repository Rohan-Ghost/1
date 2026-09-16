"""
SF2 v1 fallback Lambda handler — sf2-hybrid-pipeline monolith.

Production uses sf2-production-deployment-v2 (distributed stage Lambdas).
This handler remains for SF2_PIPELINE_VERSION=v1 rollback and /sf2/run local path.

Payment gate: payload must include paymentVerified=true or come from
captured payment record (enforced by caller).
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict

from sf2.orchestrator import run_pipeline
from sf2.response_trimming import trim_pipeline_response
from sf2.runtime_budget import bind_lambda_context, clear_budget

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _ensure_payment_verified(payload: Dict[str, Any]) -> None:
    if payload.get("paymentVerified"):
        return
    payment = payload.get("payment") or payload.get("billing") or {}
    status = (payment.get("status") or payment.get("paymentStatus") or "").lower()
    if status in ("captured", "paid", "success", "completed"):
        return
    if payload.get("source") in ("api_deploy", "razorpay_webhook", "billing_webhook", "project_record"):
        return
    raise PermissionError("SF2 pipeline requires verified payment. Payment gate enforced.")


def handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """Lambda entry point for sf2-production-deployment Step Function tasks."""
    payload = event
    if isinstance(event.get("body"), str):
        payload = json.loads(event["body"])
    elif isinstance(event.get("Payload"), dict):
        payload = event["Payload"]

    try:
        bind_lambda_context(context)
        _ensure_payment_verified(payload)
        result = run_pipeline(payload)
        return trim_pipeline_response(result)
    except PermissionError as exc:
        logger.error("PAYMENT_GATE_BLOCKED: %s", exc)
        return {"success": False, "status": "blocked", "error": str(exc)}
    except Exception as exc:
        logger.exception("SF2_PIPELINE_FAILED")
        return {"success": False, "status": "failed", "error": str(exc)}
    finally:
        clear_budget()


def lambda_handler(event, context):
    return handler(event, context)
