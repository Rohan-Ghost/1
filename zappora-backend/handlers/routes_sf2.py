"""SF2 hybrid platform API routes."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from api.billing_checkout import create_checkout, handle_billing_webhook, run_sf2_direct
from api.entry import generate_project
from handlers.routes_preview import _handle_preview_generate_sf1
from router import parse_body, register, response
from services.dynamodb_service import get_project
from services.step_functions_service import describe_deployment, start_production_deployment

logger = logging.getLogger(__name__)


def _sync_generate_enabled() -> bool:
    return os.environ.get("USE_SYNC_GENERATE", "false").lower() in ("1", "true", "yes")


def _handle_generate(event: Dict[str, Any], context) -> Dict[str, Any]:
    """Start app generation.

    Defaults to the async SF1 preview pipeline, which returns a jobId immediately.
    The synchronous Bedrock path exceeds the 29s API Gateway limit, so it is only
    used when USE_SYNC_GENERATE is set.
    """
    body = parse_body(event)
    try:
        if _sync_generate_enabled():
            result = generate_project(body)
            status = 402 if result.get("upgradeRequired") else (200 if result.get("success") else 400)
            return response(status, result)

        result = _handle_preview_generate_sf1(body)
        status_code = result.pop("status_code", 200)
        if status_code == 403:
            return response(403, {"error": result.get("error", "Forbidden")})
        return response(status_code, result)
    except Exception:
        logger.exception("generate failed")
        return response(500, {"error": "Failed to start generation. Please try again."})

def _handle_checkout(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    user_id = body.get("user_id") or body.get("userId")
    project_id = body.get("project_id") or body.get("projectId")
    if not user_id or not project_id:
        return response(400, {"error": "user_id and project_id required"})
    result = create_checkout(user_id, project_id)
    return response(200, result)


def _handle_billing_webhook(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    try:
        result = handle_billing_webhook(body)
        return response(200, result)
    except PermissionError as exc:
        return response(403, {"error": str(exc)})
    except ValueError as exc:
        return response(400, {"error": str(exc)})


def _handle_sf2_run(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    try:
        result = run_sf2_direct(body)
        status = 200 if result.get("success") else 500
        return response(status, result)
    except PermissionError as exc:
        return response(403, {"error": str(exc), "code": "PAYMENT_GATE"})


def _handle_sf2_status(event: Dict[str, Any], context) -> Dict[str, Any]:
    params = event.get("queryStringParameters") or {}
    execution_arn = params.get("execution_arn") or params.get("executionArn")
    user_id = params.get("user_id") or params.get("userId")
    project_id = params.get("project_id") or params.get("projectId")

    if not execution_arn and user_id and project_id:
        project = get_project(user_id, project_id)
        if project:
            execution_arn = project.get("sf2ExecutionArn")

    if not execution_arn:
        return response(400, {"error": "execution_arn or user_id+project_id required"})

    result = describe_deployment(execution_arn)
    return response(200, {"success": True, "deployment": result})


def register_sf2_routes() -> None:
    register("POST", "/generate", _handle_generate)
    # Alias routes — prevent 404 if frontend ever calls with /api/v1 prefix
    register("POST", "/api/v1/generate", _handle_generate)
    register("POST", "/api/v1/apps/generate", _handle_generate)
    register("POST", "/billing/checkout", _handle_checkout)
    register("POST", "/billing/webhook", _handle_billing_webhook)
    register("POST", "/sf2/run", _handle_sf2_run)
    register("GET", "/sf2/status", _handle_sf2_status)


SF2_PREFIXES = [
    "/generate",
    "/api/v1/generate",
    "/api/v1/apps/generate",
    "/billing/",
    "/sf2/",
]
