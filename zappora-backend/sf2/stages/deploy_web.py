"""SF2 stage: Monorepo codegen (Arch 2) + DeployWeb."""

from __future__ import annotations

from typing import Any, Dict, Optional

from compilers.ir_builder import compile_web
from sf2.monorepo_codegen import generate_monorepo
from sf2.orchestrator_legacy import deploy_web
from sf2.plan_architecture import is_architecture_v2


def run_deploy_web(state: Dict[str, Any]) -> Dict[str, Any]:
    ir = state["ir"]
    ui_result = state["ui_result"]
    project = state["project"]
    tenant_config = state.get("tenant_config") or state["backend"].get("tenant") or {}
    plan_architecture = state["plan_architecture"]
    production_html = state.get("production_html", "")

    monorepo: Optional[Dict[str, Any]] = None
    if is_architecture_v2(plan_architecture):
        monorepo = generate_monorepo(
            ir,
            tenant_config,
            project,
            production_html=production_html or project.get("production_html") or "",
        )
        ir["monorepo"] = {
            "architectureVersion": monorepo.get("architectureVersion"),
            "architectureName": monorepo.get("architectureName"),
            "fileCount": monorepo.get("fileCount"),
            "packages": monorepo.get("packages"),
            "webFramework": monorepo.get("webFramework"),
            "webLanguage": monorepo.get("webLanguage"),
            "mobileFramework": monorepo.get("mobileFramework"),
            "androidNative": monorepo.get("androidNative"),
            "iosNative": monorepo.get("iosNative"),
        }
        if not production_html:
            production_html = monorepo.get("staticHtml", "")
        project["production_html"] = production_html
        if ir.get("productionFrontend"):
            ir["productionFrontend"]["html"] = production_html

    web_compile = compile_web(ir, ui_result)
    web_deploy = (
        deploy_web(ir, web_compile, project, tenant_config, monorepo=monorepo)
        if "web" in (ir.get("platforms") or [])
        else {"skipped": True, "platform": "web"}
    )

    return {
        "web_compile": web_compile,
        "web_deploy": web_deploy,
        "monorepo_meta": ir.get("monorepo"),
        "monorepo": monorepo,
        "ir": ir,
        "project": project,
        "live_url": web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or "",
    }
