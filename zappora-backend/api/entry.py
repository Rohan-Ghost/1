"""
SF1 generate endpoint — preview intake, compliance zone routing, project save.
"""

from __future__ import annotations

import json
import uuid
from typing import Any, Dict

from agents.supervisor import run_supervisor
from compliance.domain_packs import check_plan_upgrade_required
from services.dynamodb_service import create_project_from_generate, put_project
from sf2.segregation import get_plan_entitlements


def generate_project(body: Dict[str, Any]) -> Dict[str, Any]:
    user_id = body.get("user_id") or body.get("userId") or f"user_{uuid.uuid4().hex[:8]}"
    prompt = body.get("prompt", "")

    if not prompt:
        raise ValueError("Prompt required")

    plan_id = body.get("planId") or body.get("plan_id", "launch")
    plan = get_plan_entitlements(plan_id)
    business_category = body.get("businessCategory") or body.get("business_category", "")

    upgrade_required, details = check_plan_upgrade_required(
        prompt,
        plan_id,
        plan.get("maxComplianceZone", "A"),
        business_category,
    )
    if upgrade_required:
        status = 402 if details.get("error") == "upgrade_required" else 403
        return {
            "success": False,
            "upgradeRequired": details.get("error") == "upgrade_required",
            "verticalNotSupported": details.get("error") == "vertical_not_supported",
            "httpStatus": status,
            **details,
        }

    project_id = body.get("project_id") or body.get("projectId") or f"proj_{uuid.uuid4().hex[:12]}"
    preview_result = run_supervisor(prompt, user_id, project_id)

    project_record = {
        "user_id": user_id,
        "project_id": project_id,
        "prompt": prompt,
        "appName": body.get("appName") or body.get("app_name", "My App"),
        "planId": plan.get("planId"),
        "platforms": body.get("platforms") or plan.get("platforms", ["web", "ios", "android"]),
        "features": body.get("features") or plan.get("features", []),
        "domain": body.get("domain") or {},
        "businessCategory": business_category,
        "compliance": details,
        "status": "awaiting_payment",
        "preview": preview_result,
    }
    put_project(user_id, project_id, project_record)

    job_id = (
        preview_result.get("jobId")
        or preview_result.get("messageId")
        or project_id
    )

    return {
        "success": True,
        "project_id": project_id,
        "jobId": job_id,
        "messageId": job_id,
        "user_id": user_id,
        "status": "awaiting_payment",
        "compliance": details,
        "appName": project_record["appName"],
        "vertical": preview_result.get("vertical", "business"),
        "features": preview_result.get("features", []),
        "appSpec": preview_result.get("appSpec", {}),
        "data": preview_result,
    }


def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
        result = generate_project(body)
        status = result.pop("httpStatus", 200 if result.get("success") else 400)
        return {"statusCode": status, "body": json.dumps(result)}
    except ValueError as exc:
        return {"statusCode": 400, "body": json.dumps({"error": str(exc)})}
    except Exception as exc:
        return {"statusCode": 500, "body": json.dumps({"error": str(exc)})}
