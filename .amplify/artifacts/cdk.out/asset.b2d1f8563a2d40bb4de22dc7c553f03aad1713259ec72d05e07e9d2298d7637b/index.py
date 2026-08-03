"""
Unified API Lambda router for Zappora.

Routes:
  POST /signup
  POST /api/v1/onboarding
  POST /api/v1/billing/trial
  POST /api/v1/billing/contact-sales
  POST /api/v1/domains/validate
  POST /api/v1/deploy
  GET  /api/v1/deploy/{deploymentId}
  POST /payments/create-order
"""

import json
import os
import re
from typing import Any, Dict, Optional, Tuple

import boto3

from api.billing import activate_trial, contact_sales
from api.create_order import lambda_handler as create_order_handler
from api.domains import validate_domain
from api.projects import create_deployment, create_workspace, get_deployment_status
from services.deployments_service import get_deployment, save_deployment
from services.onboarding_service import save_onboarding


def _cors_headers() -> Dict[str, str]:
    return {
        "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {**_cors_headers(), "Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_body(event: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return json.loads(event.get("body") or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("Request body must be valid JSON.") from exc


def _method(event: Dict[str, Any]) -> str:
    return (
        event.get("httpMethod")
        or (event.get("requestContext") or {}).get("http", {}).get("method", "")
    ).upper()


def _path(event: Dict[str, Any]) -> str:
    raw = event.get("path") or event.get("rawPath") or ""
    stage = (event.get("requestContext") or {}).get("stage")
    if stage and raw.startswith(f"/{stage}/"):
        raw = raw[len(stage) + 1 :]
    return raw.rstrip("/") or "/"


def _route(event: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    path = _path(event)
    match = re.match(r"^/api/v1/deploy/([^/]+)$", path)
    if match:
        return "deploy_status", match.group(1)
    return path, None


def _handle_signup(event: Dict[str, Any], context) -> Dict[str, Any]:
    import boto3

    body = _parse_body(event)
    email = str(body.get("email", "")).strip().lower()
    if not email:
        return _response(400, {"error": "Email is required."})

    table_name = os.environ.get("TABLE_NAME")
    if not table_name:
        return _response(500, {"error": "Early access table is not configured."})

    table = boto3.resource("dynamodb").Table(table_name)
    table.put_item(Item={"email": email})
    return _response(200, {"success": True})


def _invoke_deploy_worker(deployment_id: str) -> None:
    worker_name = os.environ.get("DEPLOY_WORKER_FUNCTION_NAME")
    if not worker_name:
        return
    boto3.client("lambda").invoke(
        FunctionName=worker_name,
        InvocationType="Event",
        Payload=json.dumps({"deploymentId": deployment_id}).encode(),
    )


def handler(event, context):
    try:
        method = _method(event)
        if method == "OPTIONS":
            return _response(204, {})

        route, route_param = _route(event)

        if method == "POST" and route == "/signup":
            return _handle_signup(event, context)

        if method == "POST" and route == "/payments/create-order":
            return create_order_handler(event, context)

        if method == "POST" and route == "/api/v1/onboarding":
            body = _parse_body(event)
            result = create_workspace(body)
            save_onboarding(result.get("workspace", {}).get("workspaceId"), body, result)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/billing/trial":
            body = _parse_body(event)
            result = activate_trial(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/billing/contact-sales":
            body = _parse_body(event)
            result = contact_sales(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/domains/validate":
            body = _parse_body(event)
            result = validate_domain(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/deploy":
            body = _parse_body(event)
            result = create_deployment(body)
            deployment = result["deployment"]
            save_deployment(deployment["deploymentId"], deployment, body)
            _invoke_deploy_worker(deployment["deploymentId"])
            return _response(200, result)

        if method == "GET" and route == "deploy_status" and route_param:
            stored = get_deployment(route_param)
            if stored:
                return _response(200, {"success": True, "deployment": stored})
            result = get_deployment_status(route_param)
            return _response(200, result)

        return _response(404, {"error": f"No route for {method} {route}"})

    except ValueError as exc:
        return _response(400, {"error": str(exc)})
    except KeyError as exc:
        return _response(404, {"error": str(exc)})
    except Exception as exc:
        return _response(500, {"error": str(exc)})
