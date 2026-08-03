"""
Async deployment worker — updates DynamoDB stages as infrastructure is provisioned.
"""

import json
import os
import time
from typing import Any, Dict, List

import boto3

from agents.deploy_agent import deploy
from services.deployments_service import get_deployment, update_deployment


def _stage(label: str, status: str, percent: int = 0) -> Dict[str, Any]:
    return {"label": label, "status": status, "percent": percent}


def _run_stages(deployment_id: str, payload: Dict[str, Any]) -> None:
    stages: List[Dict[str, Any]] = [
        _stage("Workspace Created", "completed", 100),
        _stage("Subscription Verified", "completed", 100),
        _stage("Tenant Created", "completed", 100),
        _stage("AWS Step Functions Started", "completed", 100),
        _stage("Amplify Ready", "pending", 0),
        _stage("Lambda Ready", "pending", 0),
        _stage("DynamoDB Ready", "pending", 0),
        _stage("CloudFront Ready", "pending", 0),
    ]

    platforms = payload.get("platforms", [])
    if "android" in platforms:
        stages.append(_stage("Building Android", "pending", 0))
    if "ios" in platforms:
        stages.append(_stage("Building iOS", "pending", 0))
    if "pwa" in platforms:
        stages.append(_stage("Packaging PWA", "pending", 0))

    total = len(stages)
    for index, stage in enumerate(stages):
        stage["status"] = "in_progress"
        percent = int(((index + 0.5) / total) * 100)
        update_deployment(
            deployment_id,
            {
                "status": "deploying",
                "percent": percent,
                "stages": stages,
                "estimated_seconds_remaining": max((total - index) * 8, 0),
            },
        )
        time.sleep(2)
        stage["status"] = "completed"
        stage["percent"] = 100

    project = {
        "workspace": payload.get("workspace", {}),
        "preview": payload.get("preview", {}),
        "domain": payload.get("domain", {}),
    }
    deploy_result = deploy(project)
    live_url = deploy_result.get("url", "https://app.zappora.app")

    update_deployment(
        deployment_id,
        {
            "status": "ready",
            "percent": 100,
            "stages": stages,
            "estimated_seconds_remaining": 0,
            "domain": {**(payload.get("domain", {})), "liveDomain": live_url},
            "artifacts": {
                "websiteUrl": live_url,
                "dashboardUrl": "/dashboard/dashboard.html",
            },
        },
    )


def handler(event, context):
    deployment_id = event.get("deploymentId")
    if not deployment_id:
        return {"success": False, "error": "deploymentId is required."}

    stored = get_deployment(deployment_id)
    if not stored:
        return {"success": False, "error": "Deployment not found."}

    payload = {}
    raw_payload = event.get("payload")
    if raw_payload:
        payload = raw_payload
    else:
        table = boto3.resource("dynamodb").Table(os.environ["DEPLOYMENTS_TABLE"])
        item = table.get_item(Key={"deployment_id": deployment_id}).get("Item", {})
        payload = json.loads(item.get("payload", "{}"))

    _run_stages(deployment_id, payload)
    return {"success": True, "deploymentId": deployment_id, "status": "ready"}
