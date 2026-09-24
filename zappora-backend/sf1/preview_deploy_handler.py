"""SF1 DeployPreview — finalize HTML and upload to S3 (source of truth for preview-deployer Lambda)."""

from __future__ import annotations

import json
import os
from typing import Any, Dict

from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN, canonical_preview_url
from services.preview_html_service import finalize_preview_html


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    message_id = (event.get("messageId") or event.get("message_id") or "").strip()
    html = event.get("html") or ""
    if not message_id:
        raise ValueError("messageId is required")
    if not html:
        raise ValueError("html is required")

    app_name = event.get("appName") or event.get("app_name") or "My Business"
    color = event.get("color") or "#7c3aed"
    prompt = event.get("prompt") or ""
    category = event.get("category") or ""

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

    return {
        "messageId": message_id,
        "previewUrl": preview_url,
        "s3Key": key,
        "bytes": len(final_html.encode("utf-8")),
        "status": "completed",
    }
