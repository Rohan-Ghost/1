from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_bytes, save_json
from sf2.quality_gate import validate_live_frontend_url


def _work(state, deployment_id):
    from sf2.stages.deploy_web import run_deploy_web

    stage_state = {
        "ir": state["ir"],
        "ui_result": state["ui_result"],
        "project": state["project"],
        "tenant_config": state["tenant_config"],
        "plan_architecture": state["plan_architecture"],
        "production_html": state.get("production_html", ""),
        "backend": state["backend"],
    }
    result = run_deploy_web(stage_state)
    web_deploy = result["web_deploy"]
    live_url = result.get("live_url") or web_deploy.get("liveUrl") or web_deploy.get("websiteUrl") or ""
    live_issues, _ = validate_live_frontend_url(live_url)
    if live_issues and not web_deploy.get("skipped"):
        raise RuntimeError(live_issues[0])

    if live_url:
        identity = dict(state.get("identity") or {})
        identity["webUrl"] = live_url
        state["identity"] = identity
        result["ir"]["identity"] = {**(result["ir"].get("identity") or {}), "webUrl": live_url}

    return {
        **result,
        "summary": {
            "liveUrl": live_url,
            "framework": web_deploy.get("framework", "static"),
            "skipped": web_deploy.get("skipped"),
            "architectureVersion": web_deploy.get("architectureVersion", 1),
            "amplifyAppId": web_deploy.get("amplifyAppId", ""),
            "amplifyAppName": web_deploy.get("amplifyAppName", ""),
            "provider": web_deploy.get("provider", "amplify"),
        },
    }


def _persist(deployment_id, state, result):
    keys = ["web-deploy.json"]
    save_json(deployment_id, "web-deploy.json", {
        "web_compile": result.get("web_compile"),
        "web_deploy": result.get("web_deploy"),
        "live_url": result.get("live_url"),
    })
    monorepo = result.get("monorepo")
    if monorepo:
        save_json(deployment_id, "monorepo-meta.json", result.get("monorepo_meta") or {})
        if monorepo.get("sourceZip"):
            save_bytes(deployment_id, "monorepo/source.zip", monorepo["sourceZip"], "application/zip")
            keys.append("monorepo/source.zip")
    save_json(deployment_id, "ir.json", {
        "identity": result["ir"].get("identity") or state.get("identity") or {},
        "ir": result["ir"],
        "ui_result": state["ui_result"],
    })
    keys.append("ir.json")
    return keys


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-deploy-web", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
