"""S3 artifact contract + DynamoDB checkpoints for SF2 distributed pipeline."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Union

import boto3
from botocore.exceptions import ClientError

from services.deployments_service import update_deployment

logger = logging.getLogger(__name__)

ARTIFACT_BUCKET = os.environ.get("SF2_ARTIFACT_BUCKET", "zappora-tenant-artifacts-prod")
ACCOUNT_ID = os.environ.get("AWS_ACCOUNT_ID", "343665659284")

STAGE_PERCENT: Dict[str, int] = {
    "sf2-stage-planning": 8,
    "sf2-qa-spec": 12,
    "sf2-stage-ir": 18,
    "sf2-stage-backend": 28,
    "sf2-qa-backend": 34,
    "sf2-stage-frontend": 48,
    "sf2-qa-frontend": 54,
    "sf2-stage-infra": 62,
    "sf2-stage-deploy-web": 78,
    "sf2-stage-deploy-mobile": 78,
    "sf2-qa-production": 92,
    "sf2-stage-finalize": 100,
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _s3():
    return boto3.client("s3", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def ensure_artifact_bucket() -> None:
    """Fail fast with an actionable error when the v2 artifact bucket is missing."""
    try:
        _s3().head_bucket(Bucket=ARTIFACT_BUCKET)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "")
        if code in ("404", "NoSuchBucket", "NotFound"):
            raise RuntimeError(
                f"SF2 artifact bucket '{ARTIFACT_BUCKET}' does not exist. "
                "Run scripts/create-sf2-artifact-bucket.ps1 or deploy-sf2-distributed.ps1."
            ) from exc
        raise


def artifact_prefix(deployment_id: str) -> str:
    return f"sf2/{deployment_id}/"


def artifact_uri(deployment_id: str, key: str) -> str:
    return f"s3://{ARTIFACT_BUCKET}/{artifact_prefix(deployment_id)}{key}"


def save_json(deployment_id: str, key: str, data: Any) -> str:
    body = json.dumps(data, default=str).encode("utf-8")
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    _s3().put_object(Bucket=ARTIFACT_BUCKET, Key=full_key, Body=body, ContentType="application/json")
    return artifact_uri(deployment_id, key)


def load_json(deployment_id: str, key: str, default: Any = None) -> Any:
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    try:
        obj = _s3().get_object(Bucket=ARTIFACT_BUCKET, Key=full_key)
        return json.loads(obj["Body"].read().decode("utf-8"))
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return default
        raise


def save_text(deployment_id: str, key: str, text: str, content_type: str = "text/html") -> str:
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    _s3().put_object(Bucket=ARTIFACT_BUCKET, Key=full_key, Body=text.encode("utf-8"), ContentType=content_type)
    return artifact_uri(deployment_id, key)


def load_text(deployment_id: str, key: str, default: str = "") -> str:
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    try:
        obj = _s3().get_object(Bucket=ARTIFACT_BUCKET, Key=full_key)
        return obj["Body"].read().decode("utf-8")
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return default
        raise


def save_bytes(deployment_id: str, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    _s3().put_object(Bucket=ARTIFACT_BUCKET, Key=full_key, Body=data, ContentType=content_type)
    return artifact_uri(deployment_id, key)


def load_bytes(deployment_id: str, key: str, default: bytes = b"") -> bytes:
    full_key = f"{artifact_prefix(deployment_id)}{key}"
    try:
        obj = _s3().get_object(Bucket=ARTIFACT_BUCKET, Key=full_key)
        return obj["Body"].read()
    except ClientError as exc:
        if exc.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return default
        raise


def init_pipeline(deployment_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Bootstrap context.json and project.json from Step Functions input."""
    from sf2.payload_normalizer import normalize_deploy_payload

    ensure_artifact_bucket()
    raw = payload.get("project") if isinstance(payload.get("project"), dict) else payload
    project = dict(normalize_deploy_payload(raw))
    project.pop("production_html", None)

    client_stack = (payload.get("planArchitecture") or {}).get("clientStack")
    context = {
        "deploymentId": deployment_id,
        "pipelineVersion": payload.get("pipelineVersion", "v2"),
        "initializedAt": _now_iso(),
        "platforms": project.get("platforms", ["web"]),
        "planId": project.get("planId", "launch"),
        "projectId": project.get("project_id") or project.get("projectId", ""),
        "artifactKeys": ["context.json", "project.json"],
        "clientStack": client_stack,
    }
    save_json(deployment_id, "context.json", context)
    save_json(deployment_id, "project.json", project)
    checkpoint(deployment_id, "init", {"status": "initialized"}, percent=2)
    return context


def load_context(deployment_id: str) -> Dict[str, Any]:
    return load_json(deployment_id, "context.json", {}) or {}


def load_project(deployment_id: str) -> Dict[str, Any]:
    return load_json(deployment_id, "project.json", {}) or {}


def save_project(deployment_id: str, project: Dict[str, Any]) -> str:
    slim = dict(project)
    slim.pop("production_html", None)
    uri = save_json(deployment_id, "project.json", slim)
    return uri


def save_qa_report(deployment_id: str, gate: str, report: Dict[str, Any]) -> str:
    key = f"qa-reports/{gate}.json"
    report = {**report, "gate": gate, "generatedAt": _now_iso()}
    return save_json(deployment_id, key, report)


def checkpoint(
    deployment_id: str,
    stage: str,
    summary: Dict[str, Any],
    *,
    percent: Optional[int] = None,
    status: str = "deploying",
    error: Optional[str] = None,
    failed_stage: Optional[str] = None,
) -> None:
    """Append stage to zappora-deployments and update progress."""
    pct = percent if percent is not None else STAGE_PERCENT.get(stage, 0)
    entry = {"stage": stage, "status": "failed" if error else "completed", "at": _now_iso(), "summary": summary}
    if error:
        entry["error"] = error

    try:
        existing = load_json(deployment_id, "_checkpoint.json", {"stages": []})
        stages: List[Dict[str, Any]] = list(existing.get("stages") or [])
        stages.append(entry)
        save_json(deployment_id, "_checkpoint.json", {"stages": stages, "percent": pct, "status": status})

        update_deployment(
            deployment_id,
            {
                "status": status,
                "percent": pct,
                "stages": stages,
                **({"error": error, "failed_stage": failed_stage} if error else {}),
            },
        )
    except Exception as exc:
        logger.warning("Checkpoint write failed for %s/%s: %s", deployment_id, stage, exc)


def stage_response(
    deployment_id: str,
    *,
    success: bool = True,
    summary: Optional[Dict[str, Any]] = None,
    artifact_keys: Optional[List[str]] = None,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    """Small payload returned to Step Functions (no large blobs)."""
    return {
        "success": success,
        "deploymentId": deployment_id,
        "summary": summary or {},
        "artifactKeys": artifact_keys or [],
        "error": error,
    }


def resolve_deployment_id(event: Dict[str, Any]) -> str:
    return (
        event.get("deploymentId")
        or event.get("deployment_id")
        or event.get("executionName")
        or event.get("execution_name")
        or "local-dev"
    )

