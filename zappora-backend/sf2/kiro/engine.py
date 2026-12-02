"""Kiro spec-driven pipeline: requirements → design → implementation artifacts."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict

from services.bedrock_converse import converse_planning, converse_execution
from sf2.kiro.prompts import KIRO_VERSION, design_prompt, requirements_prompt

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_kiro_spec_pipeline(
    project: Dict[str, Any],
    plan: Dict[str, Any],
    compliance: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Kiro-style spec generation before Bedrock production builds.
    Falls back to structured stub spec when Bedrock is unavailable.
    """
    app_name = project.get("appName") or project.get("app_name", "App")
    vertical = compliance.get("vertical", project.get("vertical", "default"))

    try:
        # Opus 4.6 — requirements analysis and design (planning phase)
        requirements_md = converse_planning(
            requirements_prompt(project, plan, compliance),
            system="You are Kiro. Output concise production requirements in markdown.",
            max_tokens=4096,
            temperature=0.3,
        )
        design_md = converse_planning(
            design_prompt(requirements_md, project),
            system="You are Kiro. Output technical design in markdown.",
            max_tokens=4096,
            temperature=0.3,
        )
        return {
            "kiroVersion": KIRO_VERSION,
            "status": "completed",
            "requirements": requirements_md,
            "design": design_md,
            "generatedAt": _now_iso(),
            "source": "bedrock_opus_4_6",
        }
    except Exception as exc:
        logger.warning("Kiro spec pipeline degraded: %s", exc)
        fallback = _fallback_spec(app_name, vertical, project, plan)
        fallback["warning"] = str(exc)
        fallback["source"] = "fallback"
        return fallback


def _fallback_spec(
    app_name: str,
    vertical: str,
    project: Dict[str, Any],
    plan: Dict[str, Any],
) -> Dict[str, Any]:
    features = project.get("features") or plan.get("features") or []
    return {
        "kiroVersion": KIRO_VERSION,
        "status": "completed",
        "requirements": (
            f"# Requirements — {app_name}\n\n"
            f"- Vertical: {vertical}\n"
            f"- Features: {', '.join(features)}\n"
            f"- Platforms: web, android, ios\n"
            f"- Production API with bookings, services, customers, auth\n"
        ),
        "design": (
            f"# Design — {app_name}\n\n"
            "- Web: marketing site + Zappora production runtime\n"
            "- Mobile: Expo app wired to tenant API\n"
            "- Backend: DynamoDB tenant data per vertical\n"
        ),
        "generatedAt": _now_iso(),
        "source": "fallback",
    }
