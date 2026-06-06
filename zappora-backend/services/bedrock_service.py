import boto3

client = boto3.client("bedrock-agent-runtime")

def invoke_agent(agent_id, session_id, input_text):

    response = client.invoke_agent(
        agentId=agent_id,
        agentAliasId="TSTALIASID",
        sessionId=session_id,
        inputText=input_text
    )

    output = ""

    for event in response["completion"]:
        if "chunk" in event:
            output += event["chunk"]["bytes"].decode()

    return output