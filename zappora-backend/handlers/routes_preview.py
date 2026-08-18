"""Preview domain routes: AI app generation."""

from __future__ import annotations

import time
import uuid
from typing import Any, Dict

from agents.supervisor import run_supervisor
from router import parse_body, register, response
from services.dynamodb_service import save_project
from services.metrics_service import track_preview_generation
from services.policy_engine import classify_domain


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
    register("POST", "/api/v1/preview", _handle_preview_generate)
    register("POST", "/api/v1/preview/generate", _handle_preview_generate)


PREVIEW_PREFIXES = [
    "/api/v1/preview",
]
