"""Amplify Hosting + CloudFront — production web deploy per plan tier."""

from __future__ import annotations

import io
import logging
import os
import zipfile
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.runtime_config import build_client_runtime_config
from services.web_deploy_service import deploy_production_web, inject_production_runtime, post_process_production_html

logger = logging.getLogger(__name__)


def _amplify_client():
    return boto3.client("amplify", region_name=os.environ.get("AWS_REGION", "us-east-1"))


def _branch_name(plan_tier: str, project_id: str) -> str:
    prefix = {
        "launch": "live-launch",
        "growth": "live-growth",
        "scale": "live-scale",
    }.get((plan_tier or "launch").lower(), "live")
    safe_id = "".join(c if c.isalnum() or c in "-_" else "-" for c in project_id)[:48]
    return f"{prefix}-{safe_id}"


def _build_zip(html: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("index.html", html)
    return buffer.getvalue()


def deploy_to_amplify(
    *,
    html: str,
    project_id: str,
    app_name: str,
    tenant_config: Dict[str, Any],
    plan_tier: str = "launch",
    amplify_app_id: Optional[str] = None,
    project: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Deploy tenant web app to AWS Amplify Hosting (branch per app).
    Falls back to S3+CloudFront live path when Amplify is unavailable.
    """
    app_id = (
        amplify_app_id
        or os.environ.get("AMPLIFY_APP_ID")
        or tenant_config.get("amplifyAppId")
        or "d20kfrefzf4l9a"
    )
    branch = _branch_name(plan_tier, project_id)
    project = project or {}
    live_url = f"https://d1m9w6nt5ms7rk.cloudfront.net/live/{project_id}/index.html"
    page_html = post_process_production_html(
        html,
        project=project,
        tenant_config=tenant_config,
        live_url=live_url,
    )
    runtime_config = build_client_runtime_config(
        tenant_config=tenant_config,
        app_name=app_name,
        project=project,
        extra={"hosting": "amplify"},
    )
    page_html = inject_production_runtime(page_html, runtime_config)

    try:
        client = _amplify_client()
        try:
            client.create_branch(
                appId=app_id,
                branchName=branch,
                description=f"Zappora {plan_tier} — {app_name}",
                enableAutoBuild=False,
                stage="PRODUCTION",
            )
        except ClientError as exc:
            if exc.response["Error"]["Code"] not in ("EntityAlreadyExistsException", "BadRequestException"):
                raise

        deployment = client.create_deployment(appId=app_id, branchName=branch)
        job_id = deployment["jobId"]
        upload_url = deployment["zipUploadUrl"]

        import urllib.request

        request = urllib.request.Request(
            upload_url,
            data=_build_zip(page_html),
            method="PUT",
            headers={"Content-Type": "application/zip"},
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            if response.status not in (200, 201, 204):
                raise RuntimeError(f"Amplify zip upload failed: HTTP {response.status}")

        client.start_deployment(appId=app_id, branchName=branch, jobId=job_id)
        default_domain = client.get_app(appId=app_id)["app"]["defaultDomain"]
        live_url = f"https://{branch}.{default_domain}"

        return {
            "provider": "amplify",
            "liveUrl": live_url,
            "websiteUrl": live_url,
            "amplifyAppId": app_id,
            "amplifyBranch": branch,
            "amplifyJobId": job_id,
            "cloudFrontAttached": True,
            "status": "deployed",
        }
    except Exception as exc:
        logger.warning("Amplify deploy failed, using CloudFront fallback: %s", exc)
        fallback_url = deploy_production_web(
            preview_url=tenant_config.get("previewUrl", ""),
            project_id=project_id,
            tenant_config=tenant_config,
            app_name=app_name,
            production_html=html,
            project=project,
        )
        return {
            "provider": "cloudfront",
            "liveUrl": fallback_url,
            "websiteUrl": fallback_url,
            "amplifyAppId": app_id,
            "amplifyBranch": branch,
            "fallbackReason": str(exc),
            "status": "deployed" if fallback_url else "failed",
        }
