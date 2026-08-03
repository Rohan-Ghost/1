from services.bedrock_service import invoke_agent

def run_supervisor(prompt, user_id, project_id):

    response = invoke_agent(
        agent_id="SUPERVISOR_AGENT",
        session_id=project_id,
        input_text=prompt
    )

    return response