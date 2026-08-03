import json
import uuid

from agents.supervisor import run_supervisor
from services.dynamodb_service import save_project
from services.policy_engine import classify_domain


def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))

        user_id = body.get("user_id")
        prompt = body.get("prompt")

        # 🔹 1. Validate input
        if not prompt:
            return {
                "statusCode": 400,
                "body": json.dumps({"error": "Prompt required"})
            }

        # 🔹 2. Policy check (NEW)
        domain = classify_domain(prompt)

        if domain in ["finance", "government", "gaming"]:
            return {
                "statusCode": 403,
                "body": json.dumps({
                    "error": f"{domain} apps are not supported on Zappora"
                })
            }

        # 🔹 3. Generate project
        project_id = str(uuid.uuid4())

        result = run_supervisor(prompt, user_id, project_id)

        # 🔹 4. Save result
        save_project(user_id, project_id, result)

        # 🔹 5. Return response
        return {
            "statusCode": 200,
            "body": json.dumps({
                "project_id": project_id,
                "data": result
            })
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "body": json.dumps({
                "error": str(e)
            })
        }