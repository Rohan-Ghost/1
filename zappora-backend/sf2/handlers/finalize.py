from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import checkpoint, save_json
from sf2.stages.finalize import run_finalize


def _work(state, deployment_id):
    stage_state = {
        "ir": state["ir"],
        "project": state["project"],
        "plan_architecture": state["plan_architecture"],
        "backend": state["backend"],
        "infra": state["infra"],
        "web_deploy": state["web_deploy"],
        "mobile_artifacts": state["mobile_artifacts"],
        "quality_gate": state.get("quality_gate") or {},
        "tenant_config": state["tenant_config"],
        "plan": state["plan"],
        "kiro_spec": state["kiro_spec"],
        "supervisor_plan": state["supervisor_plan"],
        "scale_profile": state.get("infra", {}).get("scaleProfile"),
    }
    result = run_finalize(stage_state)
    production = result["production"]
    return {
        **result,
        "skipProgressCheckpoint": True,
        "checkpointStatus": "ready",
        "checkpointPercent": 100,
        "summary": {
            "liveUrl": production.get("liveUrl"),
            "tenantId": production.get("tenantId"),
            "manifestUrl": production.get("deploymentManifestUrl"),
        },
    }


def _persist(deployment_id, state, result):
    keys = ["production.json"]
    save_json(deployment_id, "production.json", result["production"])
    store_gate = result.get("store_gate") or {}
    manifests = store_gate.get("storeManifests") or {}
    if manifests:
        save_json(deployment_id, "store/google-play-data-safety.json", manifests.get("googlePlayDataSafety") or {})
        save_json(deployment_id, "store/apple-app-privacy.json", manifests.get("appleAppPrivacy") or {})
        keys.extend(["store/google-play-data-safety.json", "store/apple-app-privacy.json"])
    checkpoint(deployment_id, "sf2-stage-finalize", result["summary"], status="ready", percent=100)
    project = state.get("project") or {}
    ir = state.get("ir") or {}
    user_id = project.get("user_id") or (project.get("workspace") or {}).get("tenantId") or ""
    project_id = ir.get("projectId") or ""
    if user_id and project_id:
        try:
            from services.dynamodb_service import mark_project_live

            mark_project_live(user_id, project_id, result["production"].get("artifacts") or {})
        except Exception:
            pass
    return keys


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-finalize", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
