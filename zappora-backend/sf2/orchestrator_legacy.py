"""Legacy SF2 stage helpers — shared by stage modules and hybrid fallback."""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from agents.deploy_agent import deploy as deploy_web_agent
from compilers.ir_builder import compile_mobile
from provisioning.mobile_builder import upload_mobile_artifacts
from services.artifact_service import ensure_mobile_artifacts, merge_deployment_artifacts
from sf2.bedrock_production import generate_production_backend_data, generate_production_mobile_source
from sf2.payload_normalizer import normalize_deploy_payload
from sf2.plan_architecture import is_architecture_v2
from services.nextjs_deploy_service import deploy_nextjs_web
from tenant_runtime.provisioner import provision_tenant_runtime

logger = logging.getLogger(__name__)


def load_project_config(payload: Dict[str, Any]) -> Dict[str, Any]:
    from datetime import datetime, timezone

    normalized = normalize_deploy_payload(payload.get("project") or payload)
    return {"project": dict(normalized), "loadedAt": datetime.now(timezone.utc).isoformat()}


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
    *,
    monorepo: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if "web" not in (ir.get("platforms") or []):
        return {"skipped": True, "platform": "web"}

    plan_architecture = ir.get("planArchitecture") or {}
    if is_architecture_v2(plan_architecture) and monorepo:
        identity = ir.get("identity") or {}
        try:
            result = deploy_nextjs_web(
                monorepo=monorepo,
                project_id=ir.get("projectId", ""),
                app_name=ir.get("appName", "App"),
                tenant_config=tenant_config,
                plan_tier=plan_architecture.get("tier", "launch"),
                amplify_app_id=None,
                project=project,
            )
            live_url = result.get("liveUrl") or result.get("websiteUrl") or identity.get("webUrl", "")
            return {
                "platform": "web",
                "websiteUrl": live_url,
                "liveUrl": live_url,
                "framework": "nextjs",
                "language": "typescript",
                "architectureVersion": 2,
                "status": "deployed",
                "runtime": "production",
                "provider": result.get("provider", "amplify"),
                "amplifyAppId": result.get("amplifyAppId", ""),
                "amplifyAppName": result.get("amplifyAppName", ""),
                "amplifyBranch": result.get("amplifyBranch", ""),
                "amplifyDedicatedApp": result.get("amplifyDedicatedApp", True),
                "monorepoSourceS3": result.get("monorepoSourceS3", ""),
            }
        except Exception as exc:
            logger.warning("Next.js deploy failed, falling back to HTML: %s", exc)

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
    monorepo: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    artifacts: Dict[str, Any] = {}
    platforms = ir.get("platforms") or []
    if not any(p in platforms for p in ("android", "ios")):
        return {"skipped": True, "platforms": platforms}
    project = project or {}

    plan_architecture = ir.get("planArchitecture") or {}
    use_expo_native = is_architecture_v2(plan_architecture)

    if monorepo and monorepo.get("mobileAppTsx"):
        app_tsx = monorepo["mobileAppTsx"]
    else:
        app_tsx = generate_production_mobile_source(
            project,
            kiro_spec=kiro_spec or {},
            tenant_config=tenant_config,
        )

    plan_tier = (plan_architecture.get("planId") or "launch").split("_")[0]
    stored: Dict[str, Any] = {}
    try:
        stored = upload_mobile_artifacts(
            ir,
            tenant_config,
            platforms,
            live_url=live_url,
            production_html=production_html,
            app_tsx=app_tsx,
            use_expo_native=use_expo_native,
            kotlin_android_zip=monorepo.get("kotlinAndroidZip") if monorepo else None,
            swift_ios_zip=monorepo.get("swiftIosZip") if monorepo else None,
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

    if use_expo_native and "android" in platforms and stored.get("expoSourceZipUrl"):
        try:
            from provisioning.android_release_builder import build_android_release_artifacts
            from provisioning.mobile_builder import build_expo_project_zip

            expo_zip = build_expo_project_zip(ir, tenant_config, app_tsx=app_tsx)
            release = build_android_release_artifacts(
                ir,
                tenant_config,
                expo_zip=expo_zip,
                plan_tier=plan_tier,
            )
            artifacts.update(release)
        except Exception as exc:
            logger.warning("Android release build degraded: %s", exc)

    if use_expo_native and "ios" in platforms:
        try:
            from provisioning.eas_ios_builder import trigger_ios_eas_build

            ios_result = trigger_ios_eas_build(ir, tenant_config)
            artifacts.update(ios_result)
        except Exception as exc:
            logger.warning("iOS EAS build degraded: %s", exc)

    for platform in ("android", "ios"):
        if platform not in platforms:
            continue
        compiled = compile_mobile(ir, ui_result, platform)
        native_lang = None
        if use_expo_native:
            native_lang = "kotlin" if platform == "android" else "swift" if platform == "ios" else None
        artifacts[f"{platform}Build"] = {
            **compiled,
            "status": "built",
            "buildTool": "expo-eas" if use_expo_native else "expo",
            "framework": compiled.get("framework", "react-native"),
            "nativeLanguage": native_lang,
            "apiUrl": tenant_config.get("apiUrl"),
        }

    return (
        merge_deployment_artifacts(
            artifacts,
            project_id=ir.get("projectId", ""),
            app_name=ir.get("appName", "app"),
        )
        if artifacts
        else {}
    )
