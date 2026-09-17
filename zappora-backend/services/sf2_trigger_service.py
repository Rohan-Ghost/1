"""
Start sf2-production-deployment for captured payment records.

Used by:
  - sf2-trigger Lambda (EventBridge Pipe / DynamoDB stream)
  - payment_store (direct fallback when stream/pipe is unavailable)
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.step_functions_service import resolve_execution_arn, start_production_deployment
from sf2.payload_normalizer import normalize_deploy_payload


def parse_deploy_payload(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw = record.get("deploy_payload")
    if not raw:
        return None
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def should_start_sf2(record: Dict[str, Any]) -> bool:
    if record.get("status") != "captured":
        return False
    if not record.get("deploy_payload"):
        return False
    if record.get("execution_arn"):
        return False
    if record.get("sf_triggered_at"):
        return False
    return True


def execution_name_for_record(record: Dict[str, Any]) -> str:
    razorpay_payment_id = str(record.get("razorpay_payment_id") or "")
    if razorpay_payment_id:
        return f"pay-{razorpay_payment_id[-16:]}"
    return f"pay-{str(record.get('payment_id', ''))[-16:]}"


def _execution_already_running(execution_name: str) -> Optional[Dict[str, str]]:
    execution_arn = resolve_execution_arn(execution_name)
    try:
        response = boto3.client("stepfunctions").describe_execution(executionArn=execution_arn)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("ExecutionDoesNotExist", "ResourceNotFoundException"):
            return None
        raise

    if response.get("status") in ("RUNNING", "SUCCEEDED"):
        return {
            "deploymentId": execution_name,
            "executionArn": execution_arn,
        }
    return None


def trigger_sf2_for_payment(
    record: Dict[str, Any],
    *,
    trigger: str = "direct",
) -> Optional[Dict[str, Any]]:
    """
    Start sf2 for a captured payment record when not already started.

    Idempotent: safe to call from both the DynamoDB stream consumer and the API path.
    """
    payment_id = record.get("payment_id")
    execution_name = execution_name_for_record(record)

    if record.get("execution_arn"):
        return {
            "deploymentId": record.get("deployment_id") or execution_name,
            "executionArn": record["execution_arn"],
            "paymentId": payment_id,
            "trigger": "existing",
        }

    existing = _execution_already_running(execution_name)
    if existing:
        if payment_id:
            from services.payment_store import link_deployment

            link_deployment(payment_id, existing["deploymentId"], existing["executionArn"])
        return {**existing, "paymentId": payment_id, "trigger": "existing"}

    if not should_start_sf2(record):
        return None

    sf_payload = parse_deploy_payload(record)
    if not sf_payload:
        return None

    sf_payload = normalize_deploy_payload(sf_payload)
    execution = start_production_deployment(
        {**sf_payload, "pipelineVersion": "v2"},
        execution_name=execution_name,
        pipeline_version="v2",
    )
    if payment_id:
        from services.payment_store import link_deployment

        link_deployment(payment_id, execution["deploymentId"], execution["executionArn"])

    return {
        **execution,
        "paymentId": payment_id,
        "trigger": trigger,
    }
