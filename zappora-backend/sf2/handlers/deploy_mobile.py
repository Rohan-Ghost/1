from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import load_json, save_json


def _work(state, deployment_id):
    from sf2.stages.deploy_mobile import run_deploy_mobile

    monorepo_meta = load_json(deployment_id, "monorepo-meta.json", {})
    stage_state = {
        "ir": state["ir"],
        "ui_result": state["ui_result"],
        "tenant_config": state["tenant_config"],
        "project": state["project"],
        "live_url": state.get("live_url") or load_json(deployment_id, "web-deploy.json", {}).get("live_url", ""),
        "production_html": state.get("production_html", ""),
        "kiro_spec": state["kiro_spec"],
        "monorepo": state.get("monorepo") or monorepo_meta,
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
