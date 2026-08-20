"""Preview job status — maps SF1 executions to frontend-friendly progress."""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

from services.aws_resources import region as aws_region, state_machine_account_id, state_machine_name

SF1_STAGES = [
    ("NormalizeInput", "Preparing workspace"),
    ("InitializeJob", "Initializing job"),
    ("GovernanceCheck", "Running safety checks"),
    ("BusinessDetector", "Understanding your business"),
    ("PreviewGenerator", "Generating unique design"),
    ("DeployPreview", "Deploying live preview"),
]


def _client():
    return boto3.client("stepfunctions")


def _parse_output(raw: str) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {"value": parsed}
    except json.JSONDecodeError:
        return {"raw": raw}


def _execution_arn(job_id: str) -> str:
    if job_id.startswith("arn:aws:states:"):
        return job_id
    acct = state_machine_account_id("preview")
    reg = aws_region()
    machine = state_machine_name("preview")
    return f"arn:aws:states:{reg}:{acct}:execution:{machine}:{job_id}"


def _map_sf_status(status: str) -> str:
    return {
        "RUNNING": "processing",
        "SUCCEEDED": "completed",
        "FAILED": "failed",
        "TIMED_OUT": "failed",
        "ABORTED": "failed",
    }.get(status, "pending")


def _stages_from_history(events: List[Dict[str, Any]], sf_status: str) -> List[Dict[str, Any]]:
    entered: List[str] = []
    for event in events:
        details = event.get("stateEnteredEventDetails") or {}
        name = details.get("name")
        if name and name not in entered:
            entered.append(name)

    stages: List[Dict[str, Any]] = []
    in_progress_assigned = False

    for stage_id, label in SF1_STAGES:
        if sf_status == "SUCCEEDED":
            stage_status = "completed"
        elif stage_id in entered:
            if sf_status == "RUNNING" and entered[-1] == stage_id and not in_progress_assigned:
                stage_status = "in_progress"
                in_progress_assigned = True
            elif sf_status == "FAILED" and entered[-1] == stage_id:
                stage_status = "failed"
            else:
                stage_status = "completed"
        elif sf_status == "RUNNING" and not in_progress_assigned:
            stage_status = "in_progress"
            in_progress_assigned = True
        else:
            stage_status = "pending"

        stages.append({"id": stage_id, "label": label, "status": stage_status})

    return stages


def describe_preview_job(job_id: str) -> Dict[str, Any]:
    execution_arn = _execution_arn(job_id)
    try:
        execution = _client().describe_execution(executionArn=execution_arn)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("ExecutionDoesNotExist", "ResourceNotFoundException"):
            return {
                "jobId": job_id,
                "status": "pending",
                "stage": "queued",
                "stages": [{"id": s[0], "label": s[1], "status": "pending"} for s in SF1_STAGES],
            }
        raise RuntimeError(exc.response["Error"]["Message"]) from exc

    sf_status = execution.get("status", "UNKNOWN")
    status = _map_sf_status(sf_status)
    output = _parse_output(execution.get("output") or "")

    preview_url = (
        output.get("previewUrl")
        or output.get("url")
        or output.get("websiteUrl")
        or output.get("liveUrl")
        or ""
    )

    history = _client().get_execution_history(
        executionArn=execution_arn,
        maxResults=100,
        reverseOrder=False,
    )
    stages = _stages_from_history(history.get("events", []), sf_status)

    current_stage = next(
        (s for s in reversed(stages) if s["status"] in ("in_progress", "completed", "failed")),
        stages[0] if stages else None,
    )

    result: Dict[str, Any] = {
        "jobId": job_id,
        "status": status,
        "stage": current_stage["id"] if current_stage else "queued",
        "stageLabel": current_stage["label"] if current_stage else "Queued",
        "stages": stages,
        "executionArn": execution_arn,
    }

    if preview_url:
        result["previewUrl"] = preview_url
    if status == "completed" and preview_url:
        result["businessConfiguration"] = output.get("businessConfiguration") or {}
        result["generatedCode"] = output.get("generatedCode") or {"status": "generated"}
    if status == "failed":
        result["error"] = output.get("error") or execution.get("cause") or "Preview generation failed"

    return result
