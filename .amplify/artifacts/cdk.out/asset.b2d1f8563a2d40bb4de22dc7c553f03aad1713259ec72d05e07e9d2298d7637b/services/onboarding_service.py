import json
import os
from datetime import datetime, timezone
from typing import Any, Dict

import boto3
from botocore.exceptions import ClientError


def _table():
    name = os.environ.get("ONBOARDING_TABLE")
    if not name:
        return None
    return boto3.resource("dynamodb").Table(name)


def save_onboarding(workspace_id: str, payload: Dict[str, Any], result: Dict[str, Any]) -> None:
    table = _table()
    if not table or not workspace_id:
        return

    now = datetime.now(timezone.utc).isoformat()
    table.put_item(
        Item={
            "workspace_id": workspace_id,
            "payload": json.dumps(payload),
            "result": json.dumps(result),
            "updated_at": now,
            "created_at": now,
        }
    )
