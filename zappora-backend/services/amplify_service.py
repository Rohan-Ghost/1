"""Deploy generated web apps to production hosting (S3 + CloudFront + tenant API)."""

from __future__ import annotations

from typing import Any, Dict

from services.artifact_service import promote_preview_to_live
from services.web_deploy_service import deploy_production_web


def deploy_frontend(project: Dict[str, Any]) -> str:
    preview = project.get("preview") or {}
    workspace = project.get("workspace") or {}
    primary_app = workspace.get("primaryApp") or {}
    tenant_config = project.get("tenant_config") or {}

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

    if tenant_config.get("apiUrl"):
        try:
            return deploy_production_web(
                preview_url=preview_url,
                project_id=project_id,
                tenant_config={
                    **tenant_config,
                    "appName": app_name,
                    "businessConfiguration": preview.get("businessConfiguration") or {},
                },
                app_name=app_name,
                production_html=project.get("production_html") or "",
            )
        except Exception:
            pass

    try:
        live_url = promote_preview_to_live(preview_url, project_id)
        if live_url:
            return live_url
    except Exception:
        pass

    if preview_url.startswith("http"):
        return preview_url

    identity_url = (project.get("identity") or {}).get("webUrl") or project.get("url") or ""
    return identity_url
