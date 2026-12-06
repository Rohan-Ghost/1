"""Preview job status — maps SF1 executions to frontend-friendly progress."""

from __future__ import annotations

import json
import os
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

DEFAULT_JOBS_TABLE = "SF1-Preview-ZapporaJobs-completed-Previews"


def _client():
    return boto3.client("stepfunctions")


def _dynamo_table():
    table_name = os.environ.get("PREVIEW_JOBS_TABLE", DEFAULT_JOBS_TABLE)
    return boto3.resource("dynamodb").Table(table_name)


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


def _normalize_status(status: str) -> str:
    value = (status or "pending").lower()
    if value in ("success", "succeeded"):
        return "completed"
    if value in ("error", "timeout", "aborted"):
        return "failed"
    if value in ("running", "building", "processing"):
        return "processing"
    return value


def _pending_payload(job_id: str) -> Dict[str, Any]:
    return {
        "jobId": job_id,
        "status": "pending",
        "stage": "queued",
        "stageLabel": "Queued",
        "stages": [{"id": s[0], "label": s[1], "status": "pending"} for s in SF1_STAGES],
    }


def _get_job_from_dynamodb(job_id: str) -> Optional[Dict[str, Any]]:
    try:
        response = _dynamo_table().get_item(Key={"jobId": job_id})
        return response.get("Item")
    except ClientError:
        return None


def _result_from_dynamodb(job_id: str, item: Dict[str, Any]) -> Dict[str, Any]:
    status = _normalize_status(str(item.get("status", "pending")))
    preview_url = item.get("previewUrl") or item.get("preview_url") or ""

    result: Dict[str, Any] = {
        "jobId": job_id,
        "status": status,
        "stage": "DeployPreview" if status == "completed" else "processing",
        "stageLabel": "Deploying live preview" if status == "completed" else "Building preview",
        "stages": [
            {
                "id": stage_id,
                "label": label,
                "status": "completed" if status == "completed" else ("in_progress" if stage_id == "PreviewGenerator" else "pending"),
            }
            for stage_id, label in SF1_STAGES
        ],
        "source": "dynamodb",
    }

    if item.get("appName"):
        result["appName"] = item["appName"]
    if item.get("prompt"):
        result["prompt"] = item["prompt"]
    if preview_url:
        result["previewUrl"] = preview_url
    if status == "completed" and preview_url:
        result["businessConfiguration"] = {
            "businessName": item.get("appName") or "My Business",
            "businessCategory": item.get("category") or "",
            "market": "SMB",
        }
        result["generatedCode"] = {"status": "generated", "source": "sf1"}
    if status == "failed":
        result["error"] = item.get("error") or "Preview generation failed"

    return result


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


def _result_from_execution(job_id: str, execution: Dict[str, Any]) -> Dict[str, Any]:
    execution_arn = execution["executionArn"]
    sf_status = execution.get("status", "UNKNOWN")
    status = _map_sf_status(sf_status)
    output = _parse_output(execution.get("output") or "")
    # SF1 stores the DeployPreview result at $.deploy (selected into .result, or raw .Payload).
    deploy = output.get("deploy") if isinstance(output.get("deploy"), dict) else {}
    deploy_result = deploy.get("result") or deploy.get("Payload") or deploy
    if not isinstance(deploy_result, dict):
        deploy_result = {}

    preview_url = (
        output.get("previewUrl")
        or deploy_result.get("previewUrl")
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
        "source": "stepfunctions",
    }

    if preview_url:
        result["previewUrl"] = preview_url
    if status == "completed" and preview_url:
        result["businessConfiguration"] = output.get("businessConfiguration") or {}
        result["generatedCode"] = output.get("generatedCode") or {"status": "generated"}
    if status == "failed":
        result["error"] = output.get("error") or execution.get("cause") or "Preview generation failed"

    return result


def _find_execution_by_message_id(message_id: str) -> Optional[Dict[str, Any]]:
    """Locate SF1 execution when frontend polls with messageId instead of execution name."""
    machine_arn = f"arn:aws:states:{aws_region()}:{state_machine_account_id('preview')}:stateMachine:{state_machine_name('preview')}"
    try:
        response = _client().list_executions(
            stateMachineArn=machine_arn,
            maxResults=25,
            statusFilter="RUNNING",
        )
        candidates = list(response.get("executions", []))
        response = _client().list_executions(
            stateMachineArn=machine_arn,
            maxResults=25,
        )
        candidates.extend(response.get("executions", []))
    except ClientError:
        return None

    seen = set()
    for summary in candidates:
        arn = summary.get("executionArn")
        if not arn or arn in seen:
            continue
        seen.add(arn)
        try:
            execution = _client().describe_execution(executionArn=arn)
        except ClientError:
            continue
        raw_input = execution.get("input") or ""
        if message_id in raw_input:
            return execution
    return None


def describe_preview_job(job_id: str) -> Dict[str, Any]:
    dynamo_item = _get_job_from_dynamodb(job_id)
    if dynamo_item:
        result = _result_from_dynamodb(job_id, dynamo_item)
        if result.get("status") in ("completed", "failed") or result.get("previewUrl"):
            return result

    execution_arn = _execution_arn(job_id)
    try:
        execution = _client().describe_execution(executionArn=execution_arn)
        return _result_from_execution(job_id, execution)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code not in ("ExecutionDoesNotExist", "ResourceNotFoundException"):
            raise RuntimeError(exc.response["Error"]["Message"]) from exc

    execution = _find_execution_by_message_id(job_id)
    if execution:
        return _result_from_execution(job_id, execution)

    if dynamo_item:
        return _result_from_dynamodb(job_id, dynamo_item)

    return _pending_payload(job_id)
