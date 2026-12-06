"""Preview domain routes: AI app generation."""

from __future__ import annotations

import os
import time
import uuid
from typing import Any, Dict

from agents.supervisor import run_supervisor
from router import parse_body, register, response
from services.dynamodb_service import save_project
from services.metrics_service import track_preview_generation
from compliance.domain_packs import check_plan_upgrade_required
from services.policy_engine import classify_domain
from services.preview_job_service import describe_preview_job
from services.preview_proxy_service import build_proxied_preview
from services.step_functions_service import start_preview_pipeline


def _cors_headers() -> Dict[str, str]:
    return {
        "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }


def _html_response(status_code: int, body: str) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            **_cors_headers(),
            "Content-Type": "text/html; charset=utf-8",
            "Cache-Control": "no-store",
        },
        "body": body,
    }


def _infer_category(prompt: str) -> str:
    lower = (prompt or "").lower()
    if any(k in lower for k in ("salon", "spa", "beauty")):
        return "Beauty & Wellness"
    if any(k in lower for k in ("gym", "fitness", "boxing")):
        return "Fitness"
    if any(k in lower for k in ("restaurant", "food", "cafe")):
        return "Food & Beverage"
    if any(k in lower for k in ("clinic", "health", "dental")):
        return "Healthcare"
    return "Business Services"


def _handle_preview_proxy(event: Dict[str, Any], context) -> Dict[str, Any]:
    params = event.get("queryStringParameters") or {}
    preview_url = (params.get("url") or "").strip()
    if not preview_url:
        return response(400, {"error": "url query parameter is required"})

    config = {
        "appName": params.get("appName") or "",
        "prompt": params.get("prompt") or "",
        "color": params.get("color") or "#8a3293",
        "jobId": params.get("jobId") or "",
        "businessConfiguration": {
            "businessName": params.get("appName") or "My Business",
            "businessCategory": params.get("category") or "",
            "market": "SMB",
        },
    }

    try:
        html_body = build_proxied_preview(preview_url, config)
        return _html_response(200, html_body)
    except ValueError as exc:
        return response(400, {"error": str(exc)})
    except Exception as exc:
        return response(502, {"error": f"Failed to proxy preview: {exc}"})


def _handle_preview_status(event: Dict[str, Any], context) -> Dict[str, Any]:
    params = event.get("queryStringParameters") or {}
    job_id = (params.get("jobId") or params.get("job_id") or "").strip()
    if not job_id:
        return response(400, {"error": "jobId query parameter is required"})
    try:
        return response(200, describe_preview_job(job_id))
    except Exception as exc:
        return response(502, {"error": str(exc)})


def _handle_preview_generate_sf1(body: Dict[str, Any]) -> Dict[str, Any]:
    prompt = body.get("prompt") or ""
    app_name = body.get("appName") or body.get("app_name") or "My Business"
    color = body.get("color") or "#8a3293"
    user_id = body.get("user_id") or body.get("userId") or "anonymous"
    message_id = body.get("messageId") or body.get("jobId") or str(uuid.uuid4())

    domain = classify_domain(prompt)
    plan_id = body.get("planId") or body.get("plan_id", "launch")
    upgrade_required, compliance_details = check_plan_upgrade_required(
        prompt, plan_id, "A", body.get("category", "")
    )
    if upgrade_required:
        return {
            "error": compliance_details.get("message"),
            "upgradeRequired": True,
            "status_code": 402,
            **compliance_details,
        }

    # The SF1 state machine writes step results into $.generation / $.error,
    # so its input must be a single JSON object, not a list.
    payload = {
        "messageId": message_id,
        "prompt": prompt,
        "appName": app_name,
        "color": color,
        "user_id": user_id,
        "category": body.get("category") or _infer_category(prompt),
    }

    started = start_preview_pipeline(payload, execution_name=message_id)
    return {
        "jobId": started["jobId"],
        "messageId": message_id,
        "status": "processing",
        "businessConfiguration": {
            "businessName": app_name,
            "businessCategory": payload["category"],
            "market": "SMB",
        },
        "generatedCode": {"status": "generating", "source": "sf1"},
    }


def _handle_preview_generate(event: Dict[str, Any], context) -> Dict[str, Any]:
    start = time.perf_counter()
    project_id = None
    try:
        body = parse_body(event)
        use_sf1 = os.environ.get("USE_SF1_PREVIEW", "true").lower() in ("1", "true", "yes")

        if use_sf1 and body.get("prompt"):
            result = _handle_preview_generate_sf1(body)
            if result.get("status_code") == 402:
                return response(402, {k: v for k, v in result.items() if k != "status_code"})
            if result.get("status_code") == 403:
                return response(403, {"error": result["error"]})
            track_preview_generation((time.perf_counter() - start) * 1000, success=True, project_id=result.get("jobId"))
            return response(200, result)

        user_id = body.get("user_id")
        prompt = body.get("prompt")
        if not prompt:
            return response(400, {"error": "Prompt required"})

        domain = classify_domain(prompt)
        plan_id = body.get("planId") or body.get("plan_id", "launch")
        upgrade_required, compliance_details = check_plan_upgrade_required(
            prompt, plan_id, "A", body.get("category", "")
        )
        if upgrade_required:
            return response(402, {"upgradeRequired": True, **compliance_details})

        project_id = str(uuid.uuid4())
        result = run_supervisor(prompt, user_id, project_id)
        save_project(user_id, project_id, result)

        track_preview_generation((time.perf_counter() - start) * 1000, success=True, project_id=project_id)
        return response(200, {"project_id": project_id, "data": result})
    except Exception as exc:
        track_preview_generation((time.perf_counter() - start) * 1000, success=False, project_id=project_id)
        return response(500, {"error": str(exc)})


def register_preview_routes() -> None:
    register("GET", "/api/v1/preview/proxy", _handle_preview_proxy)
    register("GET", "/api/v1/preview/status", _handle_preview_status)
    register("POST", "/api/v1/preview", _handle_preview_generate)
    register("POST", "/api/v1/preview/generate", _handle_preview_generate)


PREVIEW_PREFIXES = [
    "/api/v1/preview",
]
