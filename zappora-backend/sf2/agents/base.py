"""Base agent runner — Bedrock Agent (invoke_agent) or Converse (Opus 4.6 planning / Sonnet 4.6 execution) fallback."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, Optional

from services.bedrock_converse import converse_execution, converse_planning, extract_json
from services.bedrock_service import invoke_agent
from sf2.agents.registry import OPUS_46_MODEL, SONNET_46_MODEL, AgentConfig

logger = logging.getLogger(__name__)


def _invoke_managed_agent(config: AgentConfig, session_id: str, prompt: str) -> str:
    agent_id = config.agent_id
    if not agent_id:
        raise ValueError(f"No Bedrock Agent ID for {config.role}")
    return invoke_agent(
        agent_id=agent_id,
        agent_alias_id=config.alias_id,
        session_id=session_id,
        input_text=prompt,
    )


def _invoke_converse(
    config: AgentConfig,
    *,
    system: str,
    prompt: str,
    is_planning: bool = False,
) -> str:
    """Use Opus 4.6 for planning agents, Sonnet 4.6 for execution agents."""
    if is_planning:
        return converse_planning(
            prompt,
            system=system,
            max_tokens=config.max_tokens,
            temperature=config.temperature,
        )
    return converse_execution(
        prompt,
        system=system,
        max_tokens=config.max_tokens,
        temperature=config.temperature,
    )


def run_agent(
    config: AgentConfig,
    *,
    session_id: str,
    system: str,
    prompt: str,
    parse_json: bool = False,
) -> Dict[str, Any]:
    """
    Run a specialized SF2 agent.
    Planning agents (planner, architect, IR) use Opus 4.6.
    Execution agents (frontend, backend, mobile, QA) use Sonnet 4.6.
    Uses managed Bedrock Agent when agent ID is configured; otherwise Converse.
    """
    # Determine if this is a planning agent (use Opus) or execution agent (use Sonnet)
    is_planning = config.role in ('planner', 'architect', 'ir_compiler', 'compliance', 'domain_expert')
    source = f"converse_{'opus_4_6' if is_planning else 'sonnet_4_6'}"
    try:
        if config.agent_id:
            raw = _invoke_managed_agent(config, session_id, f"{system}\n\n{prompt}")
            source = "bedrock_agent"
        else:
            raw = _invoke_converse(config, system=system, prompt=prompt, is_planning=is_planning)
    except Exception as exc:
        logger.warning("Agent %s failed, retrying converse: %s", config.role, exc)
        raw = _invoke_converse(config, system=system, prompt=prompt, is_planning=is_planning)
        source = f"converse_{'opus_4_6' if is_planning else 'sonnet_4_6'}_fallback"

    result: Dict[str, Any] = {"role": config.role, "source": source, "raw": raw}
    if parse_json:
        try:
            parsed: Any = extract_json(raw)
        except (json.JSONDecodeError, ValueError):
            parsed = _fallback_json_from_text(raw)
            result["parseWarning"] = "JSON parse degraded"
        result["data"] = _as_dict(parsed)
        if not isinstance(parsed, dict):
            result["parseWarning"] = f"Agent JSON was {type(parsed).__name__}, normalized to object"
    return result


def _as_dict(value: Any) -> Dict[str, Any]:
    """Callers mutate agent data as a dict; never hand them a str/list (pay-y_UA0sD85lFJ2y0l)."""
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return {"rawText": value[:2000]}
        return decoded if isinstance(decoded, dict) else {"items": decoded}
    if isinstance(value, list):
        return {"items": value}
    return {}


def _fallback_json_from_text(text: str) -> Dict[str, Any]:
    """Best-effort JSON extraction when model wraps output in prose."""
    match = re.search(r"\{[\s\S]*\}", text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            pass
    return {"rawText": text[:2000]}
