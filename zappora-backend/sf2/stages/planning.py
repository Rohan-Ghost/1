"""SF2 stage: LoadProjectConfig → ComplianceZoneRouter → Kiro → BedrockAgentSwarm (plan)."""

from __future__ import annotations

from typing import Any, Dict

from sf2.agents.swarm import run_production_swarm
from sf2.kiro.engine import run_kiro_spec_pipeline
from sf2.orchestrator_legacy import load_project_config
from sf2.plan_architecture import build_architecture_context
from sf2.provider_preflight import enforce_provider_readiness
from sf2.segregation import segregate_by_plan_and_features


def run_planning(project: Dict[str, Any]) -> Dict[str, Any]:
    loaded = load_project_config({"project": project})
    project = loaded["project"]

    segregation = segregate_by_plan_and_features(project)
    project["platforms"] = segregation["platforms"]
    project["features"] = segregation["features"]
    # Fail before Kiro/Bedrock and Amplify spend if ProductionQA would block go-live.
    provider_preflight = enforce_provider_readiness(segregation["features"])

    plan = segregation["plan"]
    plan_architecture = build_architecture_context(
        plan.get("planId", project.get("planId", "launch")),
        segregation["platforms"],
    )
    project["planArchitecture"] = plan_architecture
    compliance = segregation["compliance"]

    kiro_spec = run_kiro_spec_pipeline(project, plan, compliance)

    agent_swarm = run_production_swarm(
        project,
        plan,
        kiro_spec=kiro_spec,
        preview_url=project.get("previewUrl") or (project.get("preview") or {}).get("previewUrl") or "",
        api_url="",
        vertical=compliance.get("vertical", "default"),
        features=plan_architecture.get("features") or project.get("features", []),
        phase="plan",
    )
    supervisor_plan = agent_swarm.get("supervisor") or {}
    project["supervisorPlan"] = supervisor_plan

    return {
        "project": project,
        "segregation": segregation,
        "plan": plan,
        "plan_architecture": plan_architecture,
        "compliance": compliance,
        "kiro_spec": kiro_spec,
        "agent_swarm": agent_swarm,
        "supervisor_plan": supervisor_plan,
        "provider_preflight": provider_preflight,
    }
