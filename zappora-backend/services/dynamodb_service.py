"""DynamoDB project persistence for SF1/SF2 hybrid platform."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import boto3

from compliance.domain_packs import check_plan_upgrade_required
from sf2.segregation import get_plan_entitlements

STATUS_DRAFT = "draft"
STATUS_AWAITING_PAYMENT = "awaiting_payment"
STATUS_PAID = "paid"
STATUS_PROVISIONING = "provisioning"
STATUS_LIVE = "live"
STATUS_FAILED = "failed"

TABLE_DEFAULT = "zappora-projects"


def _table_name() -> str:
    return os.environ.get("PROJECTS_TABLE_NAME") or os.environ.get("PROJECTS_TABLE") or TABLE_DEFAULT


def _table():
    return boto3.resource("dynamodb").Table(_table_name())


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_project_id() -> str:
    return f"proj_{uuid.uuid4().hex[:12]}"


def save_project(user_id: str, project_id: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Legacy save — wraps full project record."""
    return put_project(user_id, project_id, data)


def put_project(user_id: str, project_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
    now = _now_iso()
    item = {
        "user_id": user_id,
        "project_id": project_id,
        "updated_at": now,
        **fields,
    }
    if "created_at" not in item:
        item["created_at"] = now
    _table().put_item(Item=item)
    return item


def get_project(user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
    response = _table().get_item(Key={"user_id": user_id, "project_id": project_id})
    return response.get("Item")


def create_project_from_generate(
    user_id: str,
    body: Dict[str, Any],
) -> Dict[str, Any]:
    """SF1 intake — create project in awaiting_payment status."""
    prompt = body.get("prompt", "")
    app_name = body.get("appName") or body.get("app_name", "My App")
    plan_id = body.get("planId") or body.get("plan_id", "launch")
    platforms = body.get("platforms") or ["web", "ios", "android"]
    features = body.get("features") or []
    domain = body.get("domain") or {}
    business_category = body.get("businessCategory") or body.get("business_category", "")

    plan = get_plan_entitlements(plan_id)
    upgrade_required, compliance_or_error = check_plan_upgrade_required(
        prompt,
        plan_id,
        plan.get("maxComplianceZone", "A"),
        business_category,
    )
    if upgrade_required:
        return {
            "success": False,
            "upgradeRequired": True,
            **compliance_or_error,
        }

    project_id = new_project_id()
    record = {
        "user_id": user_id,
        "project_id": project_id,
        "prompt": prompt,
        "appName": app_name,
        "planId": plan.get("planId"),
        "platforms": platforms,
        "features": features or plan.get("features", []),
        "domain": domain,
        "businessCategory": business_category,
        "compliance": compliance_or_error,
        "status": STATUS_AWAITING_PAYMENT,
        "preview": body.get("preview") or {},
    }
    put_project(user_id, project_id, record)
    return {"success": True, "project": record}


def mark_project_paid(user_id: str, project_id: str, sf2_execution_arn: str = "") -> Dict[str, Any]:
    fields: Dict[str, Any] = {"status": STATUS_PROVISIONING}
    if sf2_execution_arn:
        fields["sf2ExecutionArn"] = sf2_execution_arn
    return update_project(user_id, project_id, fields)


def mark_project_live(user_id: str, project_id: str, artifacts: Dict[str, Any]) -> Dict[str, Any]:
    return update_project(
        user_id,
        project_id,
        {"status": STATUS_LIVE, "artifacts": artifacts, "liveAt": _now_iso()},
    )


def update_project(user_id: str, project_id: str, fields: Dict[str, Any]) -> Dict[str, Any]:
    existing = get_project(user_id, project_id) or {
        "user_id": user_id,
        "project_id": project_id,
    }
    merged = {**existing, **fields, "updated_at": _now_iso()}
    _table().put_item(Item=merged)
    return merged


def project_to_sf2_payload(project: Dict[str, Any], payment: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Convert DynamoDB project record to SF2 pipeline input."""
    return {
        "source": "project_record",
        "paymentVerified": True,
        "userId": project.get("user_id"),
        "projectId": project.get("project_id"),
        "project": project,
        "planId": project.get("planId"),
        "platforms": project.get("platforms", []),
        "features": project.get("features", []),
        "prompt": project.get("prompt", ""),
        "appName": project.get("appName", ""),
        "domain": project.get("domain", {}),
        "compliance": project.get("compliance", {}),
        "payment": payment or {},
    }
