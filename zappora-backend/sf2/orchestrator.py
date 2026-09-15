"""SF2 Hybrid Production Platform orchestrator — 13-stage pipeline."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from agents.deploy_agent import deploy as deploy_web_agent
from services.artifact_service import resolve_public_artifacts
from compilers.ir_builder import (
    compile_mobile,
    compile_ui,
    compile_web,
    finalize_production_ir,
)
from identity.app_identity import generate_app_identity
from provisioning.mobile_builder import upload_mobile_artifacts
from services.artifact_service import ensure_mobile_artifacts
from provisioning.zone_provisioner import provision_infrastructure
from sf2.agents.swarm import run_production_swarm
from sf2.bedrock_production import (
    generate_production_backend_data,
    generate_production_frontend,
    generate_production_mobile_source,
)
from sf2.kiro.engine import run_kiro_spec_pipeline
from sf2.payload_normalizer import normalize_deploy_payload
from sf2.quality_gate import run_quality_gate
from sf2.qa_orchestrator import run_production_qa_cycle
from sf2.deployment_manifest import build_deployment_manifest, persist_deployment_manifest
from sf2.plan_architecture import build_architecture_context, get_plan_architecture
from sf2.segregation import segregate_by_plan_and_features
from store.readiness_gate import validate_store_readiness
from tenant_runtime.provisioner import provision_tenant_runtime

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


def load_project_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Stage 1: Load project config from payload or nested project object."""
    normalized = normalize_deploy_payload(payload.get("project") or payload)
    project = dict(normalized)
    return {"project": project, "loadedAt": _now_iso()}


def build_feature_backend(
    ir: Dict[str, Any],
    project: Dict[str, Any],
    *,
    features: List[str],
    compliance_zone: str,
    scale_profile: str,
    kiro_spec: Optional[Dict[str, Any]] = None,
    plan_architecture: Optional[Dict[str, Any]] = None,
    supervisor_plan: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Stage 8: Provision real tenant runtime on plan-tier API Gateway."""
    bedrock_backend = generate_production_backend_data(
        project,
        kiro_spec=kiro_spec or {},
        vertical=ir.get("vertical", "default"),
        features=features,
        supervisor_plan=supervisor_plan,
    )
    tenant = provision_tenant_runtime(
        project,
        ir,
        features=features,
        compliance_zone=compliance_zone,
        scale_profile=scale_profile,
        bedrock_backend=bedrock_backend,
        plan_architecture=plan_architecture,
    )
    return {
        "modules": tenant.get("modules", {}),
        "apiUrl": tenant.get("apiUrl", ""),
        "tenantId": tenant.get("tenantId"),
        "tenant": tenant,
        "bedrockBackend": bedrock_backend.get("source"),
        "status": "live",
        "planArchitecture": plan_architecture or {},
    }


def deploy_web(
    ir: Dict[str, Any],
    web_compile: Dict[str, Any],
    project: Dict[str, Any],
    tenant_config: Dict[str, Any],
) -> Dict[str, Any]:
    """Stage 10: Deploy web with production runtime if platform selected."""
    if "web" not in (ir.get("platforms") or []):
        return {"skipped": True, "platform": "web"}

    identity = ir.get("identity") or {}
    result = deploy_web_agent({
        **project,
        "project_id": ir.get("projectId"),
        "projectId": ir.get("projectId"),
        "app_name": ir.get("appName"),
        "identity": identity,
        "tenant_config": tenant_config,
        "plan_architecture": ir.get("planArchitecture") or {},
        "production_html": project.get("production_html") or ir.get("productionFrontend", {}).get("html", ""),
        "url": identity.get("webUrl", ""),
    })
    live_url = result.get("liveUrl") or result.get("websiteUrl") or result.get("url") or web_compile.get("url", "") or identity.get("webUrl", "")
    return {
        "platform": "web",
        "websiteUrl": live_url,
        "liveUrl": live_url,
        "framework": web_compile.get("framework", "static"),
        "status": "deployed",
        "runtime": "production",
        "provider": result.get("provider", "amplify"),
        "amplifyAppId": result.get("amplifyAppId", ""),
        "amplifyBranch": result.get("amplifyBranch", ""),
    }


def build_mobile_platforms(
    ir: Dict[str, Any],
    ui_result: Dict[str, Any],
    tenant_config: Dict[str, Any],
    *,
    kiro_spec: Optional[Dict[str, Any]] = None,
    project: Optional[Dict[str, Any]] = None,
    live_url: str = "",
    production_html: str = "",
) -> Dict[str, Any]:
    """Stage 12: Build mobile artifacts only for selected platforms."""
    artifacts: Dict[str, Any] = {}
    platforms = ir.get("platforms") or []
    if not any(p in platforms for p in ("android", "ios")):
        return {"skipped": True, "platforms": platforms}
    project = project or {}

    app_tsx = generate_production_mobile_source(
        project,
        kiro_spec=kiro_spec or {},
        tenant_config=tenant_config,
    )

    stored: Dict[str, Any] = {}
    try:
        stored = upload_mobile_artifacts(
            ir,
            tenant_config,
            platforms,
            live_url=live_url,
            production_html=production_html,
            app_tsx=app_tsx,
        )
    except Exception as exc:
        logger.warning("Mobile build upload degraded: %s", exc)
        try:
            identity = ir.get("identity") or {}
            stored = ensure_mobile_artifacts(
                project_id=ir.get("projectId", "app"),
                short_id=identity.get("shortId", "app"),
                app_name=ir.get("appName", "App"),
                bundle_id=identity.get("androidPackageName", ""),
                platforms=platforms,
            )
        except Exception:
            stored = {}
    artifacts.update(stored)

    for platform in ("android", "ios"):
        if platform not in platforms:
            continue
        compiled = compile_mobile(ir, ui_result, platform)
        artifacts[f"{platform}Build"] = {
            **compiled,
            "status": "built",
            "buildTool": "expo",
            "apiUrl": tenant_config.get("apiUrl"),
        }

    return resolve_public_artifacts(artifacts, app_name=ir.get("appName", "app")) if artifacts else {}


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

    loaded = load_project_config(payload)
    project = loaded["project"]
    emit("LoadProjectConfig", loaded)
    context["project"] = project

    segregation = segregate_by_plan_and_features(project)
    project["platforms"] = segregation["platforms"]
    project["features"] = segregation["features"]
    emit("SegregateByPlanAndFeatures", segregation)
    context["segregation"] = segregation

    plan = segregation["plan"]
    plan_architecture = build_architecture_context(
        plan.get("planId", project.get("planId", "launch")),
        segregation["platforms"],
    )
    project["planArchitecture"] = plan_architecture
    emit("ApplyPlanArchitecture", {
        "tier": plan_architecture["tier"],
        "tenantApiBaseUrl": plan_architecture["tenantApiBaseUrl"],
        "apiGateway": plan_architecture["apiGateway"],
        "features": plan_architecture["features"],
        "hosting": plan_architecture["hosting"],
    })
    context["planArchitecture"] = plan_architecture

    compliance = segregation["compliance"]
    emit("ComplianceZoneRouter", compliance)
    context["compliance"] = compliance
    try:
        from compliance.domain_packs import assert_vertical_deployable

        assert_vertical_deployable(compliance.get("vertical", "allowed"), compliance.get("zone", "A"))
    except Exception as exc:
        from compliance.domain_packs import ComplianceNotImplementedError, VerticalNotSupportedError

        if isinstance(exc, (ComplianceNotImplementedError, VerticalNotSupportedError)):
            return {
                "success": False,
                "status": "failed",
                "error": exc.message,
                "compliance": compliance,
                "stages": stages,
            }
        raise

    plan = segregation["plan"]
    scale_profile = plan_architecture.get("scaleProfile") or plan.get("scaleProfile", "SP-100K")

    kiro_spec = run_kiro_spec_pipeline(project, plan, compliance)
    emit("KiroSpecGeneration", {"status": kiro_spec.get("status"), "source": kiro_spec.get("source")})
    context["kiro"] = kiro_spec

    agent_swarm = run_production_swarm(
        project,
        plan,
        kiro_spec=kiro_spec,
        preview_url=(
            project.get("previewUrl")
            or (project.get("preview") or {}).get("previewUrl")
            or ""
        ),
        api_url="",
        vertical=compliance.get("vertical", "default"),
        features=plan_architecture.get("features") or project.get("features", []),
        phase="plan",
    )
    supervisor_plan = agent_swarm.get("supervisor") or {}
    project["supervisorPlan"] = supervisor_plan
    emit("BedrockAgentSwarm", {
        "phases": agent_swarm.get("phases", []),
        "domainExpert": supervisor_plan.get("domainExpertRole"),
        "vertical": (supervisor_plan.get("expert") or {}).get("vertical"),
        "model": agent_swarm.get("model"),
        "source": supervisor_plan.get("source"),
    })
    context["agentSwarm"] = agent_swarm

    identity = generate_app_identity(
        project,
        plan,
        project_id=project.get("project_id") or project.get("projectId") or "",
        cloudfront_domain=plan_architecture.get("hosting", {}).get("cloudFrontDomain")
        or os.environ.get("PREVIEW_CLOUDFRONT_DOMAIN", "d1m9w6nt5ms7rk.cloudfront.net"),
    )
    emit("GenerateUniqueAppIdentity", identity)
    context["identity"] = identity

    ir = finalize_production_ir(project, plan, compliance, identity)
    ir["kiro"] = kiro_spec
    ir["planArchitecture"] = plan_architecture
    ir["platforms"] = segregation["platforms"]
    emit("FinalizeProductionIR", {"irVersion": ir["irVersion"], "screens": ir["screens"]})
    context["ir"] = ir

    ui_result = compile_ui(ir)
    ir["ui"] = ui_result
    emit("UICompiler", {"uiTier": ui_result["uiTier"], "screenCount": ui_result["screenCount"]})

    backend = build_feature_backend(
        ir,
        project,
        features=plan_architecture.get("features") or project.get("features", []),
        compliance_zone=compliance["zone"],
        scale_profile=scale_profile,
        kiro_spec=kiro_spec,
        plan_architecture=plan_architecture,
        supervisor_plan=supervisor_plan,
    )
    ir["backend"] = backend
    tenant_config = backend.get("tenant") or {}
    emit("BackendBuild", {"modules": list(backend.get("modules", {}).keys()), "apiUrl": backend.get("apiUrl"), "bedrock": backend.get("bedrockBackend")})

    preview_url = (
        project.get("previewUrl")
        or (project.get("preview") or {}).get("previewUrl")
        or ""
    )
    frontend_result = generate_production_frontend(
        project,
        kiro_spec=kiro_spec,
        preview_url=preview_url,
        api_url=backend.get("apiUrl", ""),
        supervisor_plan=supervisor_plan,
        tenant_config=tenant_config,
    )
    production_html = frontend_result.get("html", "")
    project["production_html"] = production_html
    ir["productionFrontend"] = frontend_result
    emit("BedrockProductionFrontend", {
        "source": frontend_result.get("source"),
        "enhanced": frontend_result.get("enhanced"),
        "agentRole": frontend_result.get("agentRole"),
    })

    # Agent review phase (security + quality) after HTML generation
    review_swarm = run_production_swarm(
        project,
        plan,
        kiro_spec=kiro_spec,
        preview_url=preview_url,
        api_url=backend.get("apiUrl", ""),
        vertical=ir.get("vertical", "default"),
        features=plan_architecture.get("features") or [],
        phase="review",
        supervisor_plan=supervisor_plan,
        tenant_config=tenant_config,
        backend_data=backend,
    )
    production_html = review_swarm.get("sanitizedHtml") or production_html
    project["production_html"] = production_html
    ir["productionFrontend"]["html"] = production_html
    ir["agentReview"] = review_swarm
    emit("BedrockAgentReview", {
        "securityPassed": (review_swarm.get("security") or {}).get("passed", True),
        "qualityPassed": (review_swarm.get("quality") or {}).get("passed", True),
        "blocked": review_swarm.get("blocked", False),
    })
    if review_swarm.get("blocked"):
        return {
            "success": False,
            "status": "failed",
            "error": review_swarm.get("blockReason", "Security agent blocked deployment"),
            "agentReview": review_swarm,
            "stages": stages,
            "ir": ir,
        }

    scale_result = {"scaleProfile": scale_profile, "applied": True}
    emit("ApplyScaleProfile", scale_result)

    infra = provision_infrastructure(ir, compliance["zone"], scale_profile, plan_architecture=plan_architecture)
    ir["infra"] = infra
    emit("ProvisionInfra", {"zone": infra["zone"], "isolation": infra["isolation"], "tenantId": tenant_config.get("tenantId")})

    web_compile = compile_web(ir, ui_result)
    web_deploy = deploy_web(ir, web_compile, project, tenant_config) if "web" in (ir.get("platforms") or []) else {"skipped": True, "platform": "web"}
    emit("DeployWeb", web_deploy)

    live_url = web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or ""
    mobile_artifacts = build_mobile_platforms(
        ir,
        ui_result,
        tenant_config,
        kiro_spec=kiro_spec,
        project=project,
        live_url=live_url,
        production_html=production_html,
    )
    emit("BuildMobile", mobile_artifacts)

    quality_gate = run_production_qa_cycle(
        project=project,
        plan=plan,
        supervisor_plan=supervisor_plan,
        html=production_html,
        api_url=backend.get("apiUrl", ""),
        api_key=(
            tenant_config.get("apiKey")
            or tenant_config.get("api_key")
            or (backend.get("tenant") or {}).get("apiKey")
            or (backend.get("tenant") or {}).get("api_key")
            or ""
        ),
        artifacts=mobile_artifacts,
        ir=ir,
        tenant_config=tenant_config,
        backend_data=backend,
        plan_architecture=plan_architecture,
    )
    if not quality_gate["passed"]:
        emit("ProductionQualityGate", quality_gate)
        return {
            "success": False,
            "status": "failed",
            "error": "ProductionQualityGate failed",
            "qualityGate": quality_gate,
            "stages": stages,
            "ir": ir,
        }
    emit("ProductionQualityGate", quality_gate)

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

    manifest = build_deployment_manifest(
        project_id=ir.get("projectId", ""),
        ir=ir,
        plan_id=plan_architecture.get("planId", "launch"),
        platforms=ir.get("platforms") or [],
        tenant_config=tenant_config,
        web_deploy=web_deploy,
        mobile_artifacts=mobile_artifacts,
        backend=backend,
        infra=infra,
        architecture=plan_architecture,
    )
    manifest_location = persist_deployment_manifest(manifest, project_id=ir.get("projectId", "app"))
    emit("DeploymentManifest", {"manifestUrl": manifest_location.get("httpsUrl"), "s3Uri": manifest_location.get("s3Uri")})

    devops_review = run_production_swarm(
        project,
        plan,
        kiro_spec=kiro_spec,
        api_url=backend.get("apiUrl", ""),
        infra=infra,
        phase="devops",
        supervisor_plan=supervisor_plan,
    )
    project["liveUrl"] = web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or ""
    emit("BedrockAgentDevOps", {
        "deploymentReady": (devops_review.get("devops") or {}).get("deploymentReady", True),
        "source": (devops_review.get("devops") or {}).get("source"),
    })
    ir["agentDevOps"] = devops_review

    identity_data = ir.get("identity") or {}
    live_url = web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or identity_data.get("webUrl", "")
    api_url = backend.get("apiUrl", "")
    production = {
        "status": "live",
        "websiteUrl": live_url,
        "liveUrl": live_url,
        "previewUrl": (project.get("preview") or {}).get("previewUrl", ""),
        "apiUrl": api_url,
        "tenantId": tenant_config.get("tenantId"),
        "dashboardUrl": f"{live_url.rstrip('/')}/admin" if live_url else "",
        "amplifyAppId": web_deploy.get("amplifyAppId") or payload.get("amplifyAppId", ""),
        "deploymentManifest": manifest,
        "deploymentManifestUrl": manifest_location.get("httpsUrl", ""),
        "planArchitecture": plan_architecture,
        "bundleIds": {
            "ios": identity_data.get("iosBundleId"),
            "android": identity_data.get("androidPackageName"),
        },
        "artifacts": {
            "websiteUrl": live_url,
            "liveUrl": live_url,
            "apiUrl": api_url,
            "tenantId": tenant_config.get("tenantId"),
            **mobile_artifacts,
        },
        "tenant": {
            "tenantId": tenant_config.get("tenantId"),
            "apiUrl": api_url,
            "modules": tenant_config.get("modules", {}),
        },
        "compliance": ir.get("compliance"),
        "scaleProfile": scale_profile,
        "storeGate": store_gate,
        "qualityGate": quality_gate,
        "kiro": kiro_spec,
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
