from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_json, save_project, save_text


def _work(state, deployment_id):
    from sf2.stages.frontend import run_frontend

    stage_state = {
        "project": state["project"],
        "ir": state["ir"],
        "backend": state["backend"],
        "plan": state["plan"],
        "plan_architecture": state["plan_architecture"],
        "kiro_spec": state["kiro_spec"],
        "supervisor_plan": state["supervisor_plan"],
        "tenant_config": state["tenant_config"],
    }
    result = run_frontend(stage_state)
    return {
        **result,
        "summary": {
            "htmlLength": len(result.get("production_html", "")),
            "blocked": result.get("blocked"),
            "source": (result.get("frontend_result") or {}).get("source"),
        },
    }


def _persist(deployment_id, state, result):
    save_project(deployment_id, result["project"])
    save_text(deployment_id, "production.html", result.get("production_html", ""))
    save_json(deployment_id, "frontend.json", {
        "production_html": result.get("production_html", ""),
        "frontend_result": result.get("frontend_result"),
        "agent_review": result.get("agent_review"),
    })
    save_json(deployment_id, "ir.json", {
        "identity": state["identity"],
        "ir": result["ir"],
        "ui_result": state["ui_result"],
    })
    return ["production.html", "frontend.json", "ir.json", "project.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-frontend", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
