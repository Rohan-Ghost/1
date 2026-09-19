"""SF2 stage: DeploymentManifest → BedrockAgentDevOps → production record."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from sf2.agents.swarm import run_production_swarm
from sf2.deployment_manifest import build_deployment_manifest, persist_deployment_manifest
from sf2.quality_gate import validate_live_frontend_url
from store.readiness_gate import validate_store_readiness


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_finalize(state: Dict[str, Any]) -> Dict[str, Any]:
    ir = state["ir"]
    project = state["project"]
    plan_architecture = state["plan_architecture"]
    backend = state["backend"]
    infra = state["infra"]
    web_deploy = state.get("web_deploy") or {}
    mobile_artifacts = state.get("mobile_artifacts") or {}
    quality_gate = state.get("quality_gate") or {}
    tenant_config = state.get("tenant_config") or backend.get("tenant") or {}

    store_gate = validate_store_readiness(ir)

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

    devops_review = run_production_swarm(
        project,
        state["plan"],
        kiro_spec=state.get("kiro_spec") or {},
        api_url=backend.get("apiUrl", ""),
        infra=infra,
        phase="devops",
        supervisor_plan=state.get("supervisor_plan"),
    )
    ir["agentDevOps"] = devops_review

    identity_data = ir.get("identity") or {}
    live_url = (
        state.get("live_url")
        or web_deploy.get("liveUrl")
        or web_deploy.get("websiteUrl")
        or ""
    )

    live_issues, _ = validate_live_frontend_url(live_url)
    if live_issues:
        raise RuntimeError(live_issues[0])

    api_url = backend.get("apiUrl", "")

    production = {
        "status": "live",
        "websiteUrl": live_url,
        "liveUrl": live_url,
        "previewUrl": (project.get("preview") or {}).get("previewUrl", ""),
        "apiUrl": api_url,
        "tenantId": tenant_config.get("tenantId"),
        "dashboardUrl": f"{live_url.rstrip('/')}/admin" if live_url else "",
        "amplifyAppId": web_deploy.get("amplifyAppId", ""),
        "amplifyAppName": web_deploy.get("amplifyAppName", ""),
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
        "provisionedAccess": tenant_config.get("provisionedAccess") or {},
        "compliance": ir.get("compliance"),
        "scaleProfile": state.get("scale_profile"),
        "storeGate": store_gate,
        "qualityGate": quality_gate,
        "kiro": state.get("kiro_spec"),
        "notifiedAt": _now_iso(),
        "clientStack": plan_architecture.get("clientStack"),
    }

    return {
        "production": production,
        "manifest_location": manifest_location,
        "store_gate": store_gate,
        "devops_review": devops_review,
    }
