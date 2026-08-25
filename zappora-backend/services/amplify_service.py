"""Deploy generated web apps to production hosting (S3 + CloudFront)."""

from __future__ import annotations

from typing import Any, Dict

from services.artifact_service import promote_preview_to_live


def deploy_frontend(project: Dict[str, Any]) -> str:
    preview = project.get("preview") or {}
    workspace = project.get("workspace") or {}
    primary_app = workspace.get("primaryApp") or {}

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

    live_url = promote_preview_to_live(preview_url, project_id)
    if live_url:
        return live_url

    identity_url = (project.get("identity") or {}).get("webUrl") or project.get("url") or ""
    return identity_url
