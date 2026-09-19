"""Zappora SF2 Bedrock Agent swarm — supervisor + specialized production agents."""

from sf2.agents.swarm import run_production_swarm
from sf2.agents.domain_experts import expert_for_project, resolve_vertical
from sf2.agents.registry import AGENTS, agents_enabled, use_managed_agents

__all__ = [
    "run_production_swarm",
    "expert_for_project",
    "resolve_vertical",
    "AGENTS",
    "agents_enabled",
    "use_managed_agents",
]
