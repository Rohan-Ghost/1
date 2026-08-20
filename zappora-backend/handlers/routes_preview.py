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
from services.policy_engine import classify_domain
from services.preview_proxy_service import build_proxied_preview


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


def _handle_preview_generate(event: Dict[str, Any], context) -> Dict[str, Any]:
    start = time.perf_counter()
    project_id = None
    try:
        body = parse_body(event)
        user_id = body.get("user_id")
        prompt = body.get("prompt")

        if not prompt:
            return response(400, {"error": "Prompt required"})

        domain = classify_domain(prompt)
        if domain in ["finance", "government", "gaming"]:
            return response(
                403,
                {"error": f"{domain} apps are not supported on Zappora"},
            )

        project_id = str(uuid.uuid4())
        result = run_supervisor(prompt, user_id, project_id)
        save_project(user_id, project_id, result)

        track_preview_generation(
            (time.perf_counter() - start) * 1000,
            success=True,
            project_id=project_id,
        )
        return response(
            200,
            {
                "project_id": project_id,
                "data": result,
            },
        )
    except Exception as exc:
        track_preview_generation(
            (time.perf_counter() - start) * 1000,
            success=False,
            project_id=project_id,
        )
        return response(500, {"error": str(exc)})


def register_preview_routes() -> None:
    register("GET", "/api/v1/preview/proxy", _handle_preview_proxy)
    register("POST", "/api/v1/preview", _handle_preview_generate)
    register("POST", "/api/v1/preview/generate", _handle_preview_generate)


PREVIEW_PREFIXES = [
    "/api/v1/preview",
]
