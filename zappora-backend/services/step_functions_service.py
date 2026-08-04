"""
Step Functions integration for Zappora production pipelines.

- sf1-zappora-preview-pipeline-final  → app preview generation
- sf2-production-deployment           → post-payment production deployment
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

from services.aws_resources import state_machine_arn
from services.eventbridge_service import emit_sf2_deployment_requested


def _client():
    return boto3.client("stepfunctions")


def _sanitize_execution_name(value: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "-", value)[:64]
    return cleaned or f"deploy-{uuid.uuid4().hex[:12]}"


def start_preview_pipeline(payload: Dict[str, Any], execution_name: Optional[str] = None) -> Dict[str, Any]:
    name = _sanitize_execution_name(execution_name or f"preview-{uuid.uuid4().hex[:12]}")
    response = _client().start_execution(
        stateMachineArn=state_machine_arn("preview"),
        name=name,
        input=json.dumps(payload),
    )
    return {
        "executionArn": response["executionArn"],
        "startDate": response["startDate"].isoformat(),
        "deploymentId": name,
        "jobId": name,
    }


def start_production_deployment(payload: Dict[str, Any], execution_name: Optional[str] = None) -> Dict[str, Any]:
    """Direct Step Functions start — used by sf2-trigger Lambda consumer."""
    name = _sanitize_execution_name(execution_name or f"prod-{uuid.uuid4().hex[:12]}")
    response = _client().start_execution(
        stateMachineArn=state_machine_arn("production"),
        name=name,
        input=json.dumps(payload),
    )
    return {
        "executionArn": response["executionArn"],
        "startDate": response["startDate"].isoformat(),
        "deploymentId": name,
    }


def request_production_deployment(
    payload: Dict[str, Any],
    execution_name: Optional[str] = None,
    payment_id: Optional[str] = None,
    razorpay_order_id: Optional[str] = None,
    razorpay_payment_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Emit EventBridge event on sf2-trigger bus (async Step Functions start)."""
    name = _sanitize_execution_name(execution_name or f"prod-{uuid.uuid4().hex[:12]}")
    event = emit_sf2_deployment_requested(
        sf_payload=payload,
        execution_name=name,
        payment_id=payment_id,
        razorpay_order_id=razorpay_order_id,
        razorpay_payment_id=razorpay_payment_id,
    )
    return {
        "deploymentId": name,
        "executionArn": resolve_execution_arn(name),
        "eventId": event.get("eventId"),
        "triggeredVia": "eventbridge",
        "eventBus": event.get("eventBus"),
    }


def _parse_output(raw_output: str) -> Dict[str, Any]:
    if not raw_output:
        return {}
    try:
        parsed = json.loads(raw_output)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"raw": raw_output}


def _default_stages(status: str) -> List[Dict[str, Any]]:
    labels = [
        ("workspace", "Workspace Created"),
        ("subscription", "Subscription Verified"),
        ("tenant", "Tenant Created"),
        ("step_functions", "AWS Step Functions Started"),
        ("amplify", "Amplify Ready"),
        ("lambda", "Lambda Ready"),
        ("dynamo", "DynamoDB Ready"),
        ("cloudfront", "CloudFront Ready"),
    ]
    stages: List[Dict[str, Any]] = []
    for stage_id, label in labels:
        if status == "SUCCEEDED":
            stage_status = "completed"
            percent = 100
        elif status == "FAILED":
            stage_status = "failed" if stage_id == "cloudfront" else "completed"
            percent = 100 if stage_status == "completed" else 0
        elif status == "RUNNING":
            stage_status = "in_progress" if stage_id == "step_functions" else (
                "completed" if labels.index((stage_id, label)) < 3 else "pending"
            )
            percent = 45 if stage_status == "in_progress" else (100 if stage_status == "completed" else 0)
        else:
            stage_status = "pending"
            percent = 0
        stages.append({"id": stage_id, "label": label, "status": stage_status, "percent": percent})
    return stages


def _isoformat(value: Any) -> Optional[str]:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _live_domain_from_output(output: Dict[str, Any], website_url: str = "") -> str:
    """Return a displayable live domain string; never a nested domain object."""
    for key in ("liveDomain", "liveUrl", "url", "websiteUrl"):
        value = output.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
        if isinstance(value, dict):
            nested = value.get("liveDomain") or value.get("customDomain") or value.get("purchasedDomain")
            if isinstance(nested, str) and nested.strip():
                return nested.strip()
    domain = output.get("domain")
    if isinstance(domain, str) and domain.strip():
        return domain.strip()
    if isinstance(domain, dict):
        nested = domain.get("liveDomain") or domain.get("customDomain") or domain.get("purchasedDomain")
        if isinstance(nested, str) and nested.strip():
            return nested.strip()
    return website_url or ""


def describe_deployment(execution_arn: str) -> Dict[str, Any]:
    try:
        response = _client().describe_execution(executionArn=execution_arn)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("ExecutionDoesNotExist", "ResourceNotFoundException"):
            deployment_id = execution_arn.rsplit(":", 1)[-1]
            return {
                "deploymentId": deployment_id,
                "id": deployment_id,
                "executionArn": execution_arn,
                "status": "queued",
                "percent": 2,
                "estimatedSecondsRemaining": 180,
                "stages": _default_stages("RUNNING"),
                "domain": {"liveDomain": "", "apiUrl": ""},
                "artifacts": {"websiteUrl": "", "dashboardUrl": "/dashboard/dashboard.html", "amplifyAppId": ""},
                "startedAt": None,
                "completedAt": None,
            }
        raise RuntimeError(exc.response["Error"]["Message"]) from exc

    status = response.get("status", "UNKNOWN")
    output = _parse_output(response.get("output") or "")
    deployment_id = execution_arn.rsplit(":", 1)[-1]

    mapped_status = {
        "RUNNING": "deploying",
        "SUCCEEDED": "ready",
        "FAILED": "failed",
        "TIMED_OUT": "failed",
        "ABORTED": "failed",
    }.get(status, "queued")

    percent = 100 if mapped_status == "ready" else (65 if mapped_status == "deploying" else 0)
    artifacts = {
        "websiteUrl": output.get("websiteUrl") or output.get("liveUrl") or output.get("url") or "",
        "dashboardUrl": output.get("dashboardUrl") or "/dashboard/dashboard.html",
        "amplifyAppId": output.get("amplifyAppId") or "",
    }
    domain = {
        "liveDomain": _live_domain_from_output(output, artifacts["websiteUrl"]),
        "apiUrl": output.get("apiUrl") or "",
    }

    return {
        "deploymentId": deployment_id,
        "id": deployment_id,
        "executionArn": execution_arn,
        "status": mapped_status,
        "percent": percent,
        "estimatedSecondsRemaining": 0 if mapped_status == "ready" else 120,
        "stages": _default_stages(status),
        "domain": domain,
        "artifacts": artifacts,
        "startedAt": _isoformat(response.get("startDate")),
        "completedAt": _isoformat(response.get("stopDate")),
    }


def resolve_execution_arn(deployment_id: str) -> str:
    if deployment_id.startswith("arn:aws:states:"):
        return deployment_id

    from services.aws_resources import region as aws_region, state_machine_account_id, state_machine_name

    acct = state_machine_account_id("production")
    region = aws_region()
    machine = state_machine_name("production")
    return f"arn:aws:states:{region}:{acct}:execution:{machine}:{deployment_id}"
