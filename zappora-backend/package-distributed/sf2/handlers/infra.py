from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_json


def _work(state, deployment_id):
    from sf2.stages.infra import run_infra

    stage_state = {
        "ir": state["ir"],
        "compliance": state["compliance"],
        "plan_architecture": state["plan_architecture"],
        "backend": state["backend"],
        "plan": state["plan"],
        "tenant_config": state["tenant_config"],
    }
    result = run_infra(stage_state)
    return {
        **result,
        "summary": {
            "zone": result["infra"].get("zone"),
            "isolation": result["infra"].get("isolation"),
        },
    }


def _persist(deployment_id, state, result):
    save_json(deployment_id, "infra.json", result["infra"])
    save_json(deployment_id, "ir.json", {
        "identity": state["identity"],
        "ir": result["ir"],
        "ui_result": state["ui_result"],
    })
    return ["infra.json", "ir.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-infra", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
