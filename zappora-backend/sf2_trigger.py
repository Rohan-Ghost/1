"""
EventBridge consumer for bus sf2-trigger.

Invoked by rule sf2-trigger-rule when payment is confirmed and deployment is requested.
Starts sf2-production-deployment with a deterministic execution name.
"""

from __future__ import annotations

import json
from typing import Any, Dict

from services.payment_store import link_deployment
from services.step_functions_service import start_production_deployment


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    detail = event.get("detail") or {}
    execution_name = str(detail.get("executionName", "")).strip()
    sf_payload = detail.get("sfPayload") or {}
    payment_id = detail.get("paymentId")

    if not execution_name:
        raise ValueError("Event detail missing executionName.")
    if not sf_payload:
        raise ValueError("Event detail missing sfPayload.")

    execution = start_production_deployment(sf_payload, execution_name=execution_name)

    if payment_id:
        link_deployment(payment_id, execution["deploymentId"], execution["executionArn"])

    result = {
        "success": True,
        "deploymentId": execution["deploymentId"],
        "executionArn": execution["executionArn"],
        "eventId": event.get("id"),
    }
    print(json.dumps({"level": "info", "message": "SF2_TRIGGER_STARTED", **result}))
    return result
