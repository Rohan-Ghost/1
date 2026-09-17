"""Deploy SF2 Architecture 2 Next.js static export to Amplify + S3."""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import boto3

from services.amplify_hosting_service import deploy_static_zip_to_amplify
from services.artifact_service import PREVIEW_BUCKET
from services.runtime_config import build_client_runtime_config
from services.web_deploy_service import inject_production_runtime, post_process_production_html

logger = logging.getLogger(__name__)


def _upload_monorepo_source(project_id: str, source_zip: bytes) -> str:
    key = f"artifacts/{project_id}/monorepo/source.zip"
    try:
        boto3.client("s3").put_object(
            Bucket=PREVIEW_BUCKET,
            Key=key,
            Body=source_zip,
            ContentType="application/zip",
        )
        return f"s3://{PREVIEW_BUCKET}/{key}"
    except Exception as exc:
        logger.warning("Monorepo source upload failed: %s", exc)
        return ""


def deploy_nextjs_web(
    *,
    monorepo: Dict[str, Any],
    project_id: str,
    app_name: str,
    tenant_config: Dict[str, Any],
    plan_tier: str = "launch",
    amplify_app_id: Optional[str] = None,
    project: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deploy Architecture 2 web: Next.js static export zip to Amplify.
    Injects production runtime into the pre-rendered index.html.
    """
    project = project or {}
    static_html = monorepo.get("staticHtml", "")
    page_html = post_process_production_html(
        static_html,
        project=project,
        tenant_config=tenant_config,
        live_url=project.get("liveUrl") or "",
    )
    runtime_config = build_client_runtime_config(
        tenant_config=tenant_config,
        app_name=app_name,
        project=project,
        extra={
            "hosting": "amplify",
            "clientStack": monorepo.get("architectureName", "typescript-nextjs-expo"),
            "webFramework": "nextjs",
        },
    )
    page_html = inject_production_runtime(page_html, runtime_config)

    # Re-zip with runtime-injected HTML
    import io
    import zipfile

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.html", page_html)
        archive.writestr(
            "_next/static/chunks/manifest.json",
            '{"framework":"nextjs","export":true,"architecture":2}',
        )
    static_zip = buffer.getvalue()

    source_uri = _upload_monorepo_source(project_id, monorepo.get("sourceZip", b""))

    amplify_result = deploy_static_zip_to_amplify(
        zip_bytes=static_zip,
        project_id=project_id,
        app_name=app_name,
        plan_tier=plan_tier,
        amplify_app_id=amplify_app_id,
        tenant_config=tenant_config,
    )
    live_url = amplify_result.get("liveUrl") or amplify_result.get("websiteUrl") or ""
    if live_url:
        page_html = post_process_production_html(
            page_html,
            project={**project, "liveUrl": live_url},
            tenant_config=tenant_config,
            live_url=live_url,
        )

    return {
        **amplify_result,
        "framework": "nextjs",
        "architectureVersion": monorepo.get("architectureVersion", 2),
        "architectureName": monorepo.get("architectureName", "typescript-nextjs-expo"),
        "monorepoSourceS3": source_uri,
        "runtime": "production",
        "language": "typescript",
        "packages": monorepo.get("packages", []),
    }
