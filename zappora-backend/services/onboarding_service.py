"""DynamoDB persistence for onboarding records (table keyed by ``user_id``)."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)


def _table():
    name = os.environ.get("ONBOARDING_TABLE")
    if not name:
        return None
    return boto3.resource("dynamodb").Table(name)


def onboarding_key(workspace_id: str, user_id: Optional[str] = None) -> str:
    """Partition key for the onboarding table: the caller's user id, else a workspace-scoped id."""
    return (user_id or "").strip() or f"workspace#{workspace_id}"


def save_onboarding(
    workspace_id: str,
    payload: Dict[str, Any],
    result: Dict[str, Any],
    user_id: Optional[str] = None,
) -> bool:
    """
    Record an onboarding submission. Returns True when written.

    Bookkeeping only: a write failure is logged and never blocks the deploy flow.
    """
    table = _table()
    if not table or not workspace_id:
        return False

    now = datetime.now(timezone.utc).isoformat()
    item = {
        "user_id": onboarding_key(workspace_id, user_id),
        "workspace_id": workspace_id,
        "payload": json.dumps(payload, default=str),
        "result": json.dumps(result, default=str),
        "updated_at": now,
        "created_at": now,
    }
    try:
        table.put_item(Item=item)
    except ClientError as exc:
        logger.error(
            "ONBOARDING_SAVE_FAILED workspace_id=%s error_code=%s",
            workspace_id,
            exc.response.get("Error", {}).get("Code", ""),
        )
        return False
    return True
