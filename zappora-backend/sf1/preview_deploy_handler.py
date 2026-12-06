"""SF1 DeployPreview — finalize HTML and upload to S3 (source of truth for preview-deployer Lambda)."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN, canonical_preview_url
from services.preview_html_service import finalize_preview_html

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

DEFAULT_JOBS_TABLE = "SF1-Preview-ZapporaJobs-completed-Previews"


def _preview_jobs_table():
    import boto3

    name = os.environ.get("PREVIEW_JOBS_TABLE", DEFAULT_JOBS_TABLE)
    return boto3.resource("dynamodb").Table(name)


def _generation_output(event: Dict[str, Any]) -> Dict[str, Any]:
    """Return the GeneratePreview result stored at $.generation.

    The deployed state machine selects it into $.generation.result; a raw
    lambda:invoke result nests it under Payload instead. Accept both.
    """
    generation = event.get("generation")
    if not isinstance(generation, dict):
        return {}
    for key in ("result", "Payload"):
        if isinstance(generation.get(key), dict):
            return generation[key]
    return generation


def _normalize_deploy_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """Map Step Functions payload + legacy shapes into deploy fields."""
    generated = _generation_output(event)
    if generated:
        event = {**generated, **{k: v for k, v in event.items() if k != "generation"}}
        if not event.get("html"):
            event["html"] = generated.get("html") or ""
    business = event.get("business") if isinstance(event.get("business"), dict) else {}
    category = (
        event.get("category")
        or event.get("businessCategory")
        or business.get("category")
        or business.get("businessCategory")
        or business.get("domain")
        or business.get("vertical")
        or ""
    )
    return {
        "messageId": (event.get("messageId") or event.get("message_id") or "").strip(),
        "html": event.get("html") or "",
        "appName": event.get("appName") or event.get("app_name") or business.get("appName") or "My Business",
        "color": event.get("color") or "#7c3aed",
        "prompt": event.get("prompt") or "",
        "category": str(category).strip(),
        "executionId": event.get("executionId") or event.get("execution_id") or "",
    }


def _mark_job(
    job_id: str,
    *,
    status: str,
    fields: Dict[str, Any],
    preview_url: str = "",
) -> None:
    if not job_id:
        return
    item: Dict[str, Any] = {
        "jobId": job_id,
        "status": status,
        "appName": fields.get("appName") or "",
        "prompt": fields.get("prompt") or "",
        "category": fields.get("category") or "",
    }
    if preview_url:
        item["previewUrl"] = preview_url
    if fields.get("executionId"):
        item["executionId"] = fields["executionId"]
    if status == "failed" and fields.get("error"):
        item["error"] = str(fields["error"])[:2000]
    try:
        _preview_jobs_table().put_item(Item=item)
    except Exception as exc:
        logger.warning("Preview job DynamoDB update failed for %s: %s", job_id, exc)


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    fields = _normalize_deploy_event(event or {})
    message_id = fields["messageId"]
    html = fields["html"]
    if not message_id:
        raise ValueError("messageId is required")
    if not html:
        raise ValueError("html is required")

    app_name = fields["appName"]
    color = fields["color"]
    prompt = fields["prompt"]
    category = fields["category"]

    key = f"previews/{message_id}.html"
    preview_url = canonical_preview_url(f"https://{PREVIEW_CLOUDFRONT_DOMAIN}/{key}")

    runtime_config: Dict[str, Any] = {
        "appName": app_name,
        "prompt": prompt,
        "color": color,
        "jobId": message_id,
        "businessConfiguration": {
            "businessName": app_name,
            "businessCategory": category,
            "market": "SMB",
        },
    }
    project = {
        "appName": app_name,
        "color": color,
        "businessCategory": category,
        "prompt": prompt,
    }

    try:
        final_html = finalize_preview_html(
            html,
            project=project,
            preview_url=preview_url,
            runtime_config=runtime_config,
        )

        import boto3

        boto3.client("s3").put_object(
            Bucket=PREVIEW_BUCKET,
            Key=key,
            Body=final_html.encode("utf-8"),
            ContentType="text/html; charset=utf-8",
            CacheControl="no-store",
        )
    except Exception as exc:
        _mark_job(message_id, status="failed", fields={**fields, "error": str(exc)})
        raise

    _mark_job(message_id, status="completed", preview_url=preview_url, fields=fields)

    return {
        "messageId": message_id,
        "previewUrl": preview_url,
        "s3Key": key,
        "bytes": len(final_html.encode("utf-8")),
        "status": "completed",
        "appName": app_name,
        "color": color,
        "category": category,
    }
