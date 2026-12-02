"""
Supervisor agent — uses Bedrock Converse (Claude) directly.
No Bedrock Agent infrastructure needed.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any, Dict

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are Zappora's AI app generator. When given a business description, 
produce a detailed app specification as a JSON object with these fields:
- appName: string
- vertical: one of [fitness, beauty, food, retail, education, healthcare, business]
- description: string (2-3 sentences)
- features: list of strings (5-8 key features)
- colorScheme: { primary, secondary, accent } hex colors
- pages: list of page names
- targetAudience: string
Return ONLY valid JSON, no markdown, no explanation."""


def run_supervisor(prompt: str, user_id: str, project_id: str) -> Dict[str, Any]:
    """
    Generate app specification from user prompt using Bedrock Converse.
    Returns a dict with jobId and app spec details.
    """
    use_converse = os.environ.get("SF2_USE_CONVERSE", "true").lower() in ("1", "true", "yes")

    if not use_converse:
        # Legacy Bedrock Agents path (requires real agent to be configured)
        from services.bedrock_service import invoke_agent
        response = invoke_agent(
            agent_id=os.environ.get("BEDROCK_AGENT_ID", "SUPERVISOR_AGENT"),
            session_id=project_id,
            input_text=prompt,
        )
        return {"jobId": project_id, "preview": response, "status": "processing"}

    # Bedrock Converse path — works with any Claude model, no agent setup needed
    try:
        from services.bedrock_converse import converse
        raw = converse(prompt, system=SYSTEM_PROMPT, max_tokens=2048, temperature=0.4)

        # Try to parse structured spec
        spec: Dict[str, Any] = {}
        try:
            spec = json.loads(raw)
        except json.JSONDecodeError:
            import re
            m = re.search(r'\{[\s\S]+\}', raw)
            if m:
                try:
                    spec = json.loads(m.group(0))
                except Exception:
                    spec = {}

        job_id = f"job_{uuid.uuid4().hex[:12]}"
        return {
            "jobId": job_id,
            "messageId": job_id,
            "status": "processing",
            "appSpec": spec,
            "vertical": spec.get("vertical", "business"),
            "appName": spec.get("appName", "My App"),
            "features": spec.get("features", []),
        }

    except Exception as exc:
        logger.exception("Bedrock Converse failed: %s", exc)
        # Graceful fallback — still return a jobId so the UI can proceed to preview
        job_id = f"job_{uuid.uuid4().hex[:12]}"
        return {
            "jobId": job_id,
            "messageId": job_id,
            "status": "processing",
            "error": str(exc),
            "appName": "My App",
            "vertical": "business",
        }

