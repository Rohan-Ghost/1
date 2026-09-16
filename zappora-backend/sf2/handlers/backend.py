from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_json
from sf2.stages.backend import run_backend


def _work(state, deployment_id):
    stage_state = {
        "ir": state["ir"],
        "project": state["project"],
        "plan_architecture": state["plan_architecture"],
        "compliance": state["compliance"],
        "plan": state["plan"],
        "kiro_spec": state["kiro_spec"],
        "supervisor_plan": state["supervisor_plan"],
    }
    result = run_backend(stage_state)
    backend = result["backend"]
    return {
        **result,
        "summary": {
            "apiUrl": backend.get("apiUrl"),
            "tenantId": backend.get("tenantId"),
            "modules": list((backend.get("modules") or {}).keys()),
        },
    }


def _persist(deployment_id, state, result):
    save_json(deployment_id, "backend.json", result["backend"])
    save_json(deployment_id, "ir.json", {
        "identity": state["identity"],
        "ir": result["ir"],
        "ui_result": state["ui_result"],
    })
    return ["backend.json", "ir.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-backend", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
