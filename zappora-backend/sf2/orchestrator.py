"""SF2 Hybrid Production Platform orchestrator — 13-stage pipeline."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from agents.deploy_agent import deploy as deploy_web_agent
from services.artifact_service import ensure_mobile_artifacts, resolve_public_artifacts
from compilers.ir_builder import (
    compile_mobile,
    compile_ui,
    compile_web,
    finalize_production_ir,
)
from identity.app_identity import generate_app_identity
from provisioning.zone_provisioner import provision_infrastructure
from sf2.payload_normalizer import normalize_deploy_payload
from sf2.segregation import segregate_by_plan_and_features
from store.readiness_gate import validate_store_readiness

logger = logging.getLogger(__name__)

STAGE_NAMES = [
    "LoadProjectConfig",
    "SegregateByPlanAndFeatures",
    "ComplianceZoneRouter",
    "FinalizeProductionIR",
    "GenerateUniqueAppIdentity",
    "UICompiler",
    "BackendBuild",
    "ApplyScaleProfile",
    "ProvisionInfra",
    "DeployWeb",
    "BuildMobile",
    "StoreReadinessGate",
    "DeployProduction",
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_project_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Stage 1: Load project config from payload or nested project object."""
    normalized = normalize_deploy_payload(payload.get("project") or payload)
    project = dict(normalized)
    return {"project": project, "loadedAt": _now_iso()}


def build_feature_backend(ir: Dict[str, Any]) -> Dict[str, Any]:
    """Stage 7: Feature-aware backend provisioning config."""
    features = {f.lower() for f in (ir.get("features") or [])}
    modules: Dict[str, Any] = {}

    if "auth" in features:
        modules["auth"] = {"provider": "cognito", "mfa": ir.get("compliance", {}).get("zone") in ("B", "C")}
    if "payments" in features:
        modules["payments"] = {"provider": "razorpay", "pciScope": "SAQ-A"}
    if "booking" in features:
        modules["booking"] = {"table": f"zappora-{ir.get('projectId')}-bookings"}
    if "crm" in features:
        modules["crm"] = {"table": f"zappora-{ir.get('projectId')}-crm"}
    if "push" in features:
        modules["push"] = {"sns": True, "fcm": True, "apns": True}
    if "analytics" in features:
        modules["analytics"] = {"provider": "cloudwatch-embedded"}
    if "api_access" in features:
        modules["api"] = {"apiKey": True, "usagePlan": True}

    return {
        "modules": modules,
        "apiUrl": f"https://api.{ir.get('identity', {}).get('webSubdomain', 'app.zappora.app')}",
        "status": "configured",
    }


def deploy_web(ir: Dict[str, Any], web_compile: Dict[str, Any], project: Dict[str, Any]) -> Dict[str, Any]:
    """Stage 10: Deploy web if platform selected."""
    if "web" not in (ir.get("platforms") or []):
        return {"skipped": True, "platform": "web"}

    identity = ir.get("identity") or {}
    result = deploy_web_agent({
        **project,
        "project_id": ir.get("projectId"),
        "projectId": ir.get("projectId"),
        "app_name": ir.get("appName"),
        "identity": identity,
        "url": identity.get("webUrl", ""),
    })
    live_url = result.get("url") or web_compile.get("url", "") or identity.get("webUrl", "")
    return {
        "platform": "web",
        "websiteUrl": live_url,
        "liveUrl": live_url,
        "framework": web_compile.get("framework", "static"),
        "status": "deployed",
    }


def build_mobile_platforms(ir: Dict[str, Any], ui_result: Dict[str, Any]) -> Dict[str, Any]:
    """Stage 11: Build iOS/Android via Expo EAS config."""
    artifacts: Dict[str, Any] = {}
    identity = ir.get("identity") or {}
    project_id = ir.get("projectId", "app")
    short_id = identity.get("shortId", "app")
    platforms = ir.get("platforms") or []

    stored = ensure_mobile_artifacts(
        project_id=project_id,
        short_id=short_id,
        app_name=ir.get("appName", "App"),
        bundle_id=identity.get("androidPackageName", ""),
        platforms=platforms,
    )
    artifacts.update(stored)

    for platform in ("android", "ios"):
        if platform not in platforms:
            continue
        compiled = compile_mobile(ir, ui_result, platform)
        artifacts[f"{platform}Build"] = {
            **compiled,
            "status": "built",
            "buildTool": "expo-eas",
        }

    return resolve_public_artifacts(artifacts, app_name=ir.get("appName", "app"))


def run_pipeline(
    payload: Dict[str, Any],
    *,
    stage_callback: Optional[Callable[[str, Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Execute full 13-stage SF2 Hybrid Production pipeline.
    Called by Step Functions Lambda, /sf2/run, or direct webhook after payment.
    """
    stages: List[Dict[str, Any]] = []
    context: Dict[str, Any] = {}

    def emit(stage: str, result: Dict[str, Any]) -> None:
        entry = {"stage": stage, "status": "completed", "at": _now_iso(), "result": result}
        stages.append(entry)
        if stage_callback:
            stage_callback(stage, result)

    # 1. LoadProjectConfig
    loaded = load_project_config(payload)
    project = loaded["project"]
    emit("LoadProjectConfig", loaded)
    context["project"] = project

    # 2. SegregateByPlanAndFeatures
    segregation = segregate_by_plan_and_features(project)
    project["platforms"] = segregation["platforms"]
    project["features"] = segregation["features"]
    emit("SegregateByPlanAndFeatures", segregation)
    context["segregation"] = segregation

    # 3. ComplianceZoneRouter
    compliance = segregation["compliance"]
    emit("ComplianceZoneRouter", compliance)
    context["compliance"] = compliance

    plan = segregation["plan"]

    # 4. GenerateUniqueAppIdentity (before IR finalize for identity in IR)
    identity = generate_app_identity(project, plan)
    emit("GenerateUniqueAppIdentity", identity)
    context["identity"] = identity

    # 5. FinalizeProductionIR
    ir = finalize_production_ir(project, plan, compliance, identity)
    emit("FinalizeProductionIR", {"irVersion": ir["irVersion"], "screens": ir["screens"]})
    context["ir"] = ir

    # 6. UICompiler
    ui_result = compile_ui(ir)
    ir["ui"] = ui_result
    emit("UICompiler", {"uiTier": ui_result["uiTier"], "screenCount": ui_result["screenCount"]})

    # 7. BackendBuild
    backend = build_feature_backend(ir)
    ir["backend"] = backend
    emit("BackendBuild", {"modules": list(backend.get("modules", {}).keys())})

    # 8. ApplyScaleProfile
    scale_profile = plan.get("scaleProfile", "SP-100K")
    scale_result = {"scaleProfile": scale_profile, "applied": True}
    emit("ApplyScaleProfile", scale_result)

    # 9. ProvisionInfra
    infra = provision_infrastructure(ir, compliance["zone"], scale_profile)
    ir["infra"] = infra
    emit("ProvisionInfra", {"zone": infra["zone"], "isolation": infra["isolation"]})

    # 10. DeployWeb
    web_compile = compile_web(ir, ui_result)
    web_deploy = deploy_web(ir, web_compile, project)
    emit("DeployWeb", web_deploy)

    # 11. BuildMobile
    mobile_artifacts = build_mobile_platforms(ir, ui_result)
    emit("BuildMobile", mobile_artifacts)

    # 12. StoreReadinessGate
    store_gate = validate_store_readiness(ir)
    if not store_gate["passed"]:
        emit("StoreReadinessGate", store_gate)
        return {
            "success": False,
            "status": "failed",
            "error": "StoreReadinessGate failed",
            "storeGate": store_gate,
            "stages": stages,
            "ir": ir,
        }
    emit("StoreReadinessGate", store_gate)

    # 13. DeployProduction
    identity_data = ir.get("identity") or {}
    live_url = web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or identity_data.get("webUrl", "")
    production = {
        "status": "live",
        "websiteUrl": live_url,
        "liveUrl": live_url,
        "previewUrl": (project.get("preview") or {}).get("previewUrl", ""),
        "apiUrl": backend.get("apiUrl", ""),
        "dashboardUrl": f"{live_url.rstrip('/')}/admin" if live_url else "",
        "amplifyAppId": payload.get("amplifyAppId", ""),
        "bundleIds": {
            "ios": identity_data.get("iosBundleId"),
            "android": identity_data.get("androidPackageName"),
        },
        "artifacts": {
            "websiteUrl": live_url,
            "liveUrl": live_url,
            **mobile_artifacts,
        },
        "compliance": ir.get("compliance"),
        "scaleProfile": scale_profile,
        "storeGate": store_gate,
        "notifiedAt": _now_iso(),
    }
    emit("DeployProduction", production)

    return {
        "success": True,
        "status": "live",
        "stages": stages,
        "ir": ir,
        **production,
    }
