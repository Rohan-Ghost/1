"""Zappora SF2 Bedrock Agent registry — model IDs, agent IDs, capabilities."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, Optional


# Claude Opus 4.6 — planning, architecture, IR design, complex reasoning
OPUS_46_MODEL = os.environ.get(
    'BEDROCK_PLANNING_MODEL_ID',
    os.environ.get('BEDROCK_MODEL_ID', 'us.anthropic.claude-opus-4-6-v1'),
)

# Claude Sonnet 4.6 — execution, code gen, HTML, QA, fast output
SONNET_46_MODEL = os.environ.get(
    'BEDROCK_EXECUTION_MODEL_ID',
    'us.anthropic.claude-sonnet-4-6',
)


@dataclass(frozen=True)
class AgentConfig:
    role: str
    env_key: str
    default_alias: str = "TSTALIASID"
    temperature: float = 0.5
    max_tokens: int = 16000

    @property
    def agent_id(self) -> Optional[str]:
        value = os.environ.get(self.env_key, "").strip()
        return value or None

    @property
    def alias_id(self) -> str:
        return os.environ.get(f"{self.env_key}_ALIAS", self.default_alias)


AGENTS: Dict[str, AgentConfig] = {
    "supervisor": AgentConfig("supervisor", "SF2_AGENT_SUPERVISOR_ID", temperature=0.35, max_tokens=4096),
    "frontend": AgentConfig("frontend", "SF2_AGENT_FRONTEND_ID", temperature=0.7, max_tokens=24000),
    "backend": AgentConfig("backend", "SF2_AGENT_BACKEND_ID", temperature=0.4, max_tokens=8192),
    "quality": AgentConfig("quality", "SF2_AGENT_QUALITY_ID", temperature=0.2, max_tokens=4096),
    "devops": AgentConfig("devops", "SF2_AGENT_DEVOPS_ID", temperature=0.3, max_tokens=4096),
    "security": AgentConfig("security", "SF2_AGENT_SECURITY_ID", temperature=0.25, max_tokens=4096),
}

ZAPPORA_VERTICALS = (
    "Fitness",
    "Beauty & Wellness",
    "Food & Beverage",
    "Healthcare",
    "Retail",
    "Education",
    "Field Services",
    "Business Services",
)


def agents_enabled() -> bool:
    return os.environ.get("SF2_BEDROCK_AGENTS_ENABLED", "true").lower() in ("1", "true", "yes")


def use_managed_agents() -> bool:
    """True when at least supervisor + frontend Bedrock Agent IDs are configured."""
    return bool(AGENTS["supervisor"].agent_id and AGENTS["frontend"].agent_id)

