import datetime as dt
import uuid
from typing import Any, Dict, List


def _required(payload: Dict[str, Any], fields: List[str]) -> None:
    missing = [field for field in fields if not payload.get(field)]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")


def create_workspace(payload: Dict[str, Any]) -> Dict[str, Any]:
    workspace = payload.get("workspace", {}) or {}
    organization = payload.get("organization", {}) or {}
    preview = payload.get("preview", {}) or {}

    workspace_name = workspace.get("workspaceName") or preview.get("appName") or ""
    business_name = workspace.get("businessName") or preview.get("businessConfiguration", {}).get("businessName") or workspace_name
    company_name = organization.get("companyName") or business_name or workspace_name
    preview_url = preview.get("previewUrl") or organization.get("website") or ""

    _required(
        {
            "workspaceName": workspace_name,
            "businessName": business_name,
            "companyName": company_name,
            "previewUrl": preview_url,
        },
        ["workspaceName", "businessName", "companyName", "previewUrl"],
    )

    workspace = {**workspace, "workspaceName": workspace_name, "businessName": business_name}
    organization = {**organization, "companyName": company_name}
    preview = {**preview, "previewUrl": preview_url, "appName": preview.get("appName") or workspace_name}

    workspace_id = workspace.get("workspaceId") or f"ws_{uuid.uuid4().hex[:12]}"
    tenant_id = workspace.get("tenantId") or f"tenant_{uuid.uuid4().hex[:12]}"
    organization_id = workspace.get("organizationId") or f"org_{uuid.uuid4().hex[:12]}"

    return {
        "success": True,
        "workspace": {
            **workspace,
            "workspaceId": workspace_id,
            "tenantId": tenant_id,
            "organizationId": organization_id,
            "primaryApp": {
                "appId": f"app_{uuid.uuid4().hex[:12]}",
                "name": preview.get("appName", workspace["workspaceName"]),
                "previewUrl": preview["previewUrl"],
                "prompt": preview.get("prompt", ""),
                "generatedCode": preview.get("generatedCode", {}),
                "selectedTemplate": preview.get("selectedTemplate"),
                "assets": preview.get("assets", []),
                "deploymentSettings": preview.get("deploymentSettings", {}),
            },
        },
        "organization": {
            **organization,
            "organizationId": organization_id,
        },
    }


def create_deployment(payload: Dict[str, Any]) -> Dict[str, Any]:
    _required(payload, ["workspace", "organization", "plan", "platforms", "domain"])
    deployment_id = f"deploy_{uuid.uuid4().hex[:12]}"
    started_at = dt.datetime.utcnow()

    stages = [
        {"id": "workspace", "label": "Workspace Created"},
        {"id": "subscription", "label": "Subscription Verified"},
        {"id": "tenant", "label": "Tenant Created"},
        {"id": "step_functions", "label": "AWS Step Functions Started"},
        {"id": "amplify", "label": "Amplify Ready"},
        {"id": "lambda", "label": "Lambda Ready"},
        {"id": "dynamo", "label": "DynamoDB Ready"},
        {"id": "cloudfront", "label": "CloudFront Ready"},
    ]

    if "android" in payload.get("platforms", []):
        stages.append({"id": "android", "label": "Building Android"})
    if "ios" in payload.get("platforms", []):
        stages.append({"id": "ios", "label": "Building iOS"})
    if "pwa" in payload.get("platforms", []):
        stages.append({"id": "pwa", "label": "Packaging PWA"})

    return {
        "success": True,
        "deployment": {
            "deploymentId": deployment_id,
            "workspaceId": payload["workspace"]["workspaceId"],
            "tenantId": payload["workspace"]["tenantId"],
            "organizationId": payload["workspace"]["organizationId"],
            "status": "queued",
            "startedAt": started_at.isoformat() + "Z",
            "estimatedSecondsRemaining": 190,
            "stages": stages,
            "domain": payload["domain"],
        },
    }


def get_deployment_status(deployment_id: str) -> Dict[str, Any]:
    return {
        "success": True,
        "deployment": {
            "deploymentId": deployment_id,
            "status": "deploying",
            "percent": 62,
            "estimatedSecondsRemaining": 131,
            "stages": [
                {"id": "workspace", "label": "Workspace Created", "status": "completed"},
                {"id": "subscription", "label": "Subscription Verified", "status": "completed"},
                {"id": "tenant", "label": "Tenant Created", "status": "completed"},
                {"id": "aws", "label": "AWS Resources", "status": "completed"},
                {"id": "amplify", "label": "Amplify", "status": "completed"},
                {"id": "lambda", "label": "Lambda", "status": "completed"},
                {"id": "dynamo", "label": "DynamoDB", "status": "completed"},
                {"id": "android", "label": "Building Android", "status": "in_progress", "percent": 62},
            ],
        },
    }
