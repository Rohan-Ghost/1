"""SF1 GeneratePreview: plan with Opus 4.6, generate HTML with Sonnet 4.6 (preview-generator Lambda)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict

from agents.supervisor import run_supervisor

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def _generation_prompt(event: Dict[str, Any]) -> str:
    """Combine the user's prompt with the app name and brand colour they chose."""
    prompt = (event.get("prompt") or "").strip() or "Generate a modern business web application"
    details = []
    if event.get("appName"):
        details.append(f"App name: {event['appName']}")
    if event.get("color"):
        details.append(f"Brand primary colour: {event['color']}")
    if event.get("category"):
        details.append(f"Business category: {event['category']}")
    return prompt + ("\n\n" + "\n".join(details) if details else "")


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """Return the input event plus generated `html`; raise so Step Functions routes to PreviewFailed."""
    if not isinstance(event, dict):
        raise ValueError("GeneratePreview expects a JSON object input")
    message_id = (event.get("messageId") or "").strip()
    if not message_id:
        raise ValueError("messageId is required")

    result = run_supervisor(
        _generation_prompt(event),
        user_id=event.get("user_id") or "anonymous",
        project_id=message_id,
    )
    html = result.get("previewHtml") or (result.get("preview") or {}).get("html") or ""
    if not html:
        error = (result.get("preview") or {}).get("error") or "model returned no HTML"
        logger.error("[%s] Preview generation failed: %s", message_id, error)
        raise RuntimeError("Preview generation failed")

    logger.info("[%s] Preview generated: %d chars, vertical=%s", message_id, len(html), result.get("vertical"))
    return {
        **event,
        "html": html,
        "appSpec": result.get("appSpec") or {},
        "vertical": result.get("vertical"),
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }
