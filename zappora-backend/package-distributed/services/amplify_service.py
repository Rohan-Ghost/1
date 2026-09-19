"""Deploy generated web apps to production hosting (S3 artifact + Amplify primary)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from services.amplify_hosting_service import deploy_to_amplify
from services.artifact_service import promote_preview_to_live
from services.web_deploy_service import deploy_production_web

logger = logging.getLogger(__name__)


def deploy_frontend(project: Dict[str, Any]) -> Dict[str, Any]:
    preview = project.get("preview") or {}
    workspace = project.get("workspace") or {}
    primary_app = workspace.get("primaryApp") or {}
    tenant_config = project.get("tenant_config") or {}
    architecture = project.get("plan_architecture") or tenant_config.get("architecture") or {}

    preview_url = (
        project.get("previewUrl")
        or preview.get("previewUrl")
        or primary_app.get("previewUrl")
        or ""
    )
    project_id = (
        project.get("project_id")
        or project.get("projectId")
        or primary_app.get("appId")
        or workspace.get("workspaceId")
        or "app"
    )
    app_name = project.get("app_name") or preview.get("appName") or primary_app.get("name") or "App"
    plan_tier = (
        architecture.get("tier")
        or tenant_config.get("planId")
        or project.get("planId")
        or "launch"
    )
    production_html = project.get("production_html") or ""

    if tenant_config.get("apiUrl"):
        tenant_config = {
            **tenant_config,
            "appName": app_name,
            "previewUrl": preview_url,
            "businessConfiguration": preview.get("businessConfiguration") or tenant_config.get("businessConfiguration") or {},
        }

    s3_url = ""
    if production_html:
        try:
            s3_url = deploy_production_web(
                preview_url=preview_url,
                project_id=project_id,
                tenant_config=tenant_config,
                app_name=app_name,
                production_html=production_html,
                project=project,
            )
        except Exception as exc:
            logger.warning("S3 artifact deploy failed: %s", exc)

        try:
            amplify_result = deploy_to_amplify(
                html=production_html,
                project_id=project_id,
                app_name=app_name,
                tenant_config=tenant_config,
                plan_tier=plan_tier,
                amplify_app_id=architecture.get("hosting", {}).get("amplifyAppId"),
                project=project,
                s3_backup_url=s3_url,
            )
            if amplify_result.get("provider") == "amplify" and amplify_result.get("liveUrl"):
                amplify_result["s3BackupUrl"] = s3_url
                amplify_result["cloudFrontUrl"] = s3_url
                return amplify_result
            if amplify_result.get("liveUrl"):
                return amplify_result
        except Exception as exc:
            logger.warning("Amplify deploy failed, using S3 backup: %s", exc)

        if s3_url:
            return {
                "url": s3_url,
                "liveUrl": s3_url,
                "websiteUrl": s3_url,
                "provider": "cloudfront",
                "s3BackupUrl": s3_url,
                "amplifyAttempted": True,
            }

    try:
        live_url = promote_preview_to_live(preview_url, project_id)
        if live_url:
            return {"url": live_url, "liveUrl": live_url, "websiteUrl": live_url, "provider": "cloudfront"}
    except Exception as exc:
        logger.warning("Preview promote failed: %s", exc)

    if preview_url.startswith("http"):
        return {"url": preview_url, "liveUrl": preview_url, "websiteUrl": preview_url, "provider": "preview"}

    identity_url = (project.get("identity") or {}).get("webUrl") or project.get("url") or ""
    return {"url": identity_url, "liveUrl": identity_url, "websiteUrl": identity_url, "provider": "identity"}
