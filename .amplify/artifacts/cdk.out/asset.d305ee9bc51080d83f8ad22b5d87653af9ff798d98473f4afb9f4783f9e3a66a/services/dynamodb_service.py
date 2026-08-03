import boto3
import json

table = boto3.resource("dynamodb").Table("zappora-projects")

def save_project(user_id, project_id, data):
    table.put_item(
        Item={
            "user_id": user_id,
            "project_id": project_id,
            "data": json.dumps(data)
        }
    )

def get_project(user_id, project_id):
    return table.get_item(
        Key={"user_id": user_id, "project_id": project_id}
    )