"""SF2 orchestrator — thin local-dev wrapper over distributed stage modules."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from sf2.deployment_manifest import build_deployment_manifest, persist_deployment_manifest
from sf2.qa_gates import run_qa_backend, run_qa_frontend, run_qa_production, run_qa_spec
from sf2.stages import (
    run_backend,
    run_deploy_mobile,
    run_deploy_web,
    run_finalize,
    run_frontend,
    run_infra,
    run_ir_compile,
    run_planning,
)

logger = logging.getLogger(__name__)

STAGE_NAMES = [
    "LoadProjectConfig",
    "SegregateByPlanAndFeatures",
    "ApplyPlanArchitecture",
    "ComplianceZoneRouter",
    "KiroSpecGeneration",
    "BedrockAgentSwarm",
    "FinalizeProductionIR",
    "GenerateUniqueAppIdentity",
    "UICompiler",
    "BackendBuild",
    "BedrockProductionFrontend",
    "ApplyScaleProfile",
    "ProvisionInfra",
    "DeployWeb",
    "BuildMobile",
    "ProductionQualityGate",
    "StoreReadinessGate",
    "DeploymentManifest",
    "DeployProduction",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# Re-export for backward compatibility (tests, scripts)
from sf2.orchestrator_legacy import (  # noqa: E402
    build_feature_backend,
    build_mobile_platforms,
    deploy_web,
    load_project_config,
)


def run_pipeline(
    payload: Dict[str, Any],
    *,
    stage_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Execute full SF2 pipeline in-process (local dev / sf2-hybrid-pipeline fallback).
    Distributed production uses sf2-production-deployment-v2 Step Functions.
    """
    stages: List[Dict[str, Any]] = []

    def emit(stage: str, result: Dict[str, Any]) -> None:
        entry = {"stage": stage, "status": "completed", "at": _now_iso(), "result": result}
        stages.append(entry)
        if stage_callback:
            stage_callback(stage, result)

    try:
        from compliance.domain_packs import assert_vertical_deployable

        planning = run_planning(payload.get("project") or payload)
        emit("Planning", {"platforms": planning["segregation"]["platforms"]})

        qa_spec = run_qa_spec(planning)
        emit("QASpec", qa_spec)
        if not qa_spec["passed"]:
            return {"success": False, "status": "failed", "error": "QASpec failed", "qa": qa_spec, "stages": stages}

        ir_state = run_ir_compile(planning)
        emit("IRCompile", {"screens": ir_state["ir"].get("screens")})

        backend_state = run_backend({**planning, **ir_state})
        emit("BackendBuild", {"apiUrl": backend_state["backend"].get("apiUrl")})

        qa_backend = run_qa_backend({**planning, **ir_state, **backend_state})
        emit("QABackend", qa_backend)
        if not qa_backend["passed"]:
            return {"success": False, "status": "failed", "error": "QABackend failed", "qa": qa_backend, "stages": stages}

        frontend_state = run_frontend({**planning, **ir_state, **backend_state})
        emit("Frontend", {"htmlLength": len(frontend_state.get("production_html", ""))})
        if frontend_state.get("blocked"):
            return {
                "success": False,
                "status": "failed",
                "error": frontend_state.get("block_reason", "Agent review blocked"),
                "stages": stages,
            }

        qa_frontend = run_qa_frontend({**planning, **ir_state, **backend_state, **frontend_state})
        emit("QAFrontend", qa_frontend)
        if not qa_frontend["passed"]:
            return {"success": False, "status": "failed", "error": "QAFrontend failed", "qa": qa_frontend, "stages": stages}

        infra_state = run_infra({**planning, **ir_state, **backend_state, **frontend_state})
        emit("ProvisionInfra", {"zone": infra_state["infra"].get("zone")})

        deploy_web_state = run_deploy_web({
            **planning,
            **ir_state,
            **backend_state,
            **frontend_state,
            **infra_state,
        })
        emit("DeployWeb", deploy_web_state.get("web_deploy", {}))

        deploy_mobile_state = run_deploy_mobile({
            **planning,
            **ir_state,
            **backend_state,
            **frontend_state,
            **infra_state,
            **deploy_web_state,
        })
        emit("BuildMobile", deploy_mobile_state.get("mobile_artifacts", {}))

        merged = {**planning, **ir_state, **backend_state, **frontend_state, **infra_state, **deploy_web_state, **deploy_mobile_state}
        qa_prod = run_qa_production(merged)
        emit("QAProduction", qa_prod)
        if not qa_prod["passed"]:
            return {"success": False, "status": "failed", "error": "QAProduction failed", "qa": qa_prod, "stages": stages}

        merged["quality_gate"] = qa_prod.get("qualityGate", {})
        final = run_finalize(merged)
        production = final["production"]
        emit("Finalize", {"liveUrl": production.get("liveUrl")})

        ir = ir_state["ir"]
        return {
            "success": True,
            "status": "live",
            "stages": stages,
            "ir": ir,
            "pipelineVersion": "v2-inprocess",
            **production,
        }
    except Exception as exc:
        from compliance.domain_packs import ComplianceNotImplementedError, VerticalNotSupportedError

        if isinstance(exc, (ComplianceNotImplementedError, VerticalNotSupportedError)):
            return {"success": False, "status": "failed", "error": exc.message, "stages": stages}
        raise
