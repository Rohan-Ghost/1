from sf2.handlers.base import run_stage_handler
from sf2.pipeline_state import save_json, save_project
from sf2.stages.planning import run_planning


def _work(state, deployment_id):
    result = run_planning(state["project"])
    return {
        **result,
        "summary": {
            "vertical": result["compliance"].get("vertical"),
            "platforms": result["segregation"]["platforms"],
            "planId": result["plan_architecture"].get("planId"),
            "clientStack": result["plan_architecture"].get("clientStack", {}).get("architectureName"),
        },
    }


def _persist(deployment_id, state, result):
    save_project(deployment_id, result["project"])
    save_json(deployment_id, "planning.json", {
        "segregation": result["segregation"],
        "plan": result["plan"],
        "plan_architecture": result["plan_architecture"],
        "compliance": result["compliance"],
        "kiro_spec": result["kiro_spec"],
        "agent_swarm": result["agent_swarm"],
        "supervisor_plan": result["supervisor_plan"],
        "provider_preflight": result.get("provider_preflight"),
    })
    return ["planning.json", "project.json"]


def handler(event, context=None):
    return run_stage_handler(event, context, stage_name="sf2-stage-planning", work=_work, persist=_persist, require_payment=True)


def lambda_handler(event, context):
    return handler(event, context)
