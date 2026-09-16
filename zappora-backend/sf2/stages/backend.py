"""SF2 stage: BackendBuild — provision tenant runtime."""

from __future__ import annotations

from typing import Any, Dict

from sf2.orchestrator_legacy import build_feature_backend


def run_backend(state: Dict[str, Any]) -> Dict[str, Any]:
    ir = state["ir"]
    project = state["project"]
    plan_architecture = state["plan_architecture"]
    compliance = state["compliance"]
    scale_profile = plan_architecture.get("scaleProfile") or state["plan"].get("scaleProfile", "SP-100K")

    backend = build_feature_backend(
        ir,
        project,
        features=plan_architecture.get("features") or project.get("features", []),
        compliance_zone=compliance["zone"],
        scale_profile=scale_profile,
        kiro_spec=state.get("kiro_spec"),
        plan_architecture=plan_architecture,
        supervisor_plan=state.get("supervisor_plan"),
    )
    ir["backend"] = backend
    return {"backend": backend, "ir": ir, "tenant_config": backend.get("tenant") or {}}
