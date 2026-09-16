"""SF2 stage: BuildMobile — Expo / React Native (Arch 2) or Capacitor fallback."""

from __future__ import annotations

from typing import Any, Dict

from sf2.orchestrator_legacy import build_mobile_platforms


def run_deploy_mobile(state: Dict[str, Any]) -> Dict[str, Any]:
    ir = state["ir"]
    ui_result = state["ui_result"]
    tenant_config = state.get("tenant_config") or state["backend"].get("tenant") or {}
    project = state["project"]
    live_url = state.get("live_url") or state.get("web_deploy", {}).get("liveUrl") or ""
    production_html = state.get("production_html", "")
    monorepo = state.get("monorepo")

    mobile_artifacts = build_mobile_platforms(
        ir,
        ui_result,
        tenant_config,
        kiro_spec=state.get("kiro_spec"),
        project=project,
        live_url=live_url,
        production_html=production_html,
        monorepo=monorepo,
    )
    return {"mobile_artifacts": mobile_artifacts, "ir": ir}
