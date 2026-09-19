from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_json


def _work(state, deployment_id):
    from sf2.stages.ir_compile import run_ir_compile

    planning = {
        "project": state["project"],
        "plan": state["plan"],
        "compliance": state["compliance"],
        "plan_architecture": state["plan_architecture"],
        "segregation": state["segregation"],
        "kiro_spec": state["kiro_spec"],
    }
    result = run_ir_compile(planning)
    ir = result["ir"]
    return {
        **result,
        "summary": {
            "projectId": ir.get("projectId"),
            "screens": ir.get("screens"),
            "uiTier": result["ui_result"].get("uiTier"),
        },
    }


def _persist(deployment_id, state, result):
    save_json(deployment_id, "ir.json", {
        "identity": result["identity"],
        "ir": result["ir"],
        "ui_result": result["ui_result"],
    })
    return ["ir.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-ir", work=_work, persist=_persist)


def lambda_handler(event, context):
    return handler(event, context)
