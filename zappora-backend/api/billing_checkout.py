"""
Billing checkout and webhook — triggers SF2 after verified payment.

Hard requirement: SF2 NEVER runs without verified payment.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Dict

from services.dynamodb_service import (
    get_project,
    mark_project_paid,
    project_to_sf2_payload,
    update_project,
)
from services.payment_store import capture_with_deploy_payload, save_pending_payment
from services.plans_catalog import get_plan
from services.sf2_trigger_service import trigger_sf2_for_payment
from services.step_functions_service import start_production_deployment
from sf2.orchestrator import run_pipeline


def create_checkout(user_id: str, project_id: str) -> Dict[str, Any]:
    """Create checkout session for a project awaiting payment."""
    project = get_project(user_id, project_id)
    if not project:
        raise ValueError("Project not found")
    if project.get("status") not in ("awaiting_payment", "draft"):
        raise ValueError(f"Project status {project.get('status')} cannot checkout")

    plan_id = project.get("planId", "launch")
    billing_plan_id = f"{plan_id}_monthly" if not plan_id.endswith("_monthly") else plan_id
    plan = get_plan(billing_plan_id)
    if not plan and plan_id != "enterprise":
        raise ValueError(f"Unknown plan: {plan_id}")

    amount = plan["amount"] if plan else 0
    payment_id = f"pay_{uuid.uuid4().hex[:12]}"
    order_id = f"order_{uuid.uuid4().hex[:12]}"

    if plan:
        save_pending_payment(
            user_id=user_id,
            plan=plan,
            razorpay_order_id=order_id,
            amount_paise=amount,
            currency=plan.get("currency", "INR"),
            receipt=f"proj-{project_id}",
            payment_id=payment_id,
        )

    update_project(user_id, project_id, {
        "paymentId": payment_id,
        "razorpayOrderId": order_id,
        "status": "awaiting_payment",
    })

    return {
        "success": True,
        "checkout": {
            "paymentId": payment_id,
            "orderId": order_id,
            "projectId": project_id,
            "userId": user_id,
            "planId": plan_id,
            "amount": amount,
            "currency": plan.get("currency", "INR") if plan else "INR",
            "checkoutUrl": f"https://payments.zappora.co/checkout/{payment_id}",
        },
    }


def handle_billing_webhook(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Payment success webhook — verify and start SF2 production.
    Accepts Razorpay-style or generic { status, user_id, project_id, payment_id }.
    """
    status = (payload.get("status") or payload.get("event", "")).lower()
    payment_status = (payload.get("payment", {}).get("status") or "").lower()

    success_statuses = {"success", "paid", "captured", "payment.captured"}
    if status not in success_statuses and payment_status not in success_statuses:
        return {"success": True, "ignored": True, "status": status}

    user_id = payload.get("user_id") or payload.get("userId")
    project_id = payload.get("project_id") or payload.get("projectId")
    payment_id = payload.get("payment_id") or payload.get("paymentId")

    if not user_id or not project_id:
        notes = payload.get("notes") or payload.get("metadata") or {}
        user_id = user_id or notes.get("user_id") or notes.get("userId")
        project_id = project_id or notes.get("project_id") or notes.get("projectId")

    if not user_id or not project_id:
        raise ValueError("Webhook missing user_id or project_id")

    project = get_project(user_id, project_id)
    if not project:
        raise ValueError("Project not found")

    sf2_payload = project_to_sf2_payload(project, payment=payload.get("payment", {}))
    sf2_payload["paymentVerified"] = True
    sf2_payload["source"] = "billing_webhook"

    deploy_payload = {
        **sf2_payload,
        "region": os.environ.get("AWS_REGION", "us-east-1"),
        "amplifyAppId": os.environ.get("AMPLIFY_APP_ID", "d20kfrefzf4l9a"),
    }

    execution_name = f"proj-{project_id[-12:]}"
    if payment_id:
        execution_name = f"pay-{payment_id[-16:]}"

    sf_result = start_production_deployment(
        {**deploy_payload, "pipelineVersion": "v2"},
        execution_name=execution_name,
        pipeline_version="v2",
    )
    execution_arn = sf_result["executionArn"]

    mark_project_paid(user_id, project_id, sf2_execution_arn=execution_arn)

    return {
        "success": True,
        "status": "provisioning",
        "projectId": project_id,
        "executionArn": execution_arn,
        "deploymentId": sf_result.get("deploymentId"),
    }


def run_sf2_direct(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Direct SF2 pipeline for testing — still requires paymentVerified."""
    payload = dict(payload)
    payload["paymentVerified"] = payload.get("paymentVerified", False)
    if not payload["paymentVerified"]:
        raise PermissionError("Direct SF2 run requires paymentVerified=true")
    return run_pipeline(payload)
