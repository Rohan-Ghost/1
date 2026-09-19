from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import load_bytes, load_json, load_text, save_json


def _hydrate_monorepo(deployment_id: str, monorepo: dict, state: dict) -> dict:
    """Load Architecture 2 monorepo binaries saved by deploy-web stage."""
    hydrated = dict(monorepo or {})
    if not hydrated.get("kotlinAndroidZip"):
        kotlin = load_bytes(deployment_id, "monorepo/kotlin-android.zip")
        if kotlin:
            hydrated["kotlinAndroidZip"] = kotlin
    if not hydrated.get("swiftIosZip"):
        swift = load_bytes(deployment_id, "monorepo/swift-ios.zip")
        if swift:
            hydrated["swiftIosZip"] = swift
    if not hydrated.get("mobileAppTsx"):
        tsx = load_text(deployment_id, "monorepo/mobile-App.tsx", "")
        if tsx:
            hydrated["mobileAppTsx"] = tsx
    if not hydrated.get("kotlinAndroidZip") or not hydrated.get("swiftIosZip") or not hydrated.get("mobileAppTsx"):
        from sf2.monorepo_codegen import generate_monorepo

        generated = generate_monorepo(
            state.get("ir") or {},
            state.get("tenant_config") or {},
            state.get("project") or {},
        )
        for key in ("kotlinAndroidZip", "swiftIosZip", "mobileAppTsx", "sourceZip"):
            if not hydrated.get(key) and generated.get(key):
                hydrated[key] = generated[key]
    return hydrated


def _work(state, deployment_id):
    from sf2.stages.deploy_mobile import run_deploy_mobile

    monorepo_meta = load_json(deployment_id, "monorepo-meta.json", {})
    monorepo = _hydrate_monorepo(deployment_id, state.get("monorepo") or monorepo_meta, state)
    stage_state = {
        "ir": state["ir"],
        "ui_result": state["ui_result"],
        "tenant_config": state["tenant_config"],
        "project": state["project"],
        "live_url": state.get("live_url") or load_json(deployment_id, "web-deploy.json", {}).get("live_url", ""),
        "production_html": state.get("production_html", ""),
        "kiro_spec": state["kiro_spec"],
        "monorepo": monorepo,
    }
    result = run_deploy_mobile(stage_state)
    artifacts = result["mobile_artifacts"]
    return {
        **result,
        "summary": {
            "skipped": artifacts.get("skipped"),
            "androidBuildStatus": artifacts.get("androidBuildStatus"),
            "framework": (artifacts.get("androidBuild") or {}).get("framework"),
        },
    }


def _persist(deployment_id, state, result):
    save_json(deployment_id, "mobile-artifacts.json", result["mobile_artifacts"])
    return ["mobile-artifacts.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-deploy-mobile", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
