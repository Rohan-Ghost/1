"""
EventBridge Pipe consumer — starts sf2 when zappora-payments has status=captured + deploy_payload.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from boto3.dynamodb.types import TypeDeserializer

from services.sf2_trigger_service import trigger_sf2_for_payment

_DESERIALIZER = TypeDeserializer()


def _deserialize_stream_image(image: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _DESERIALIZER.deserialize(value) for key, value in image.items()}


def _process_stream_record(stream_record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dynamodb = stream_record.get("dynamodb") or {}
    new_image = dynamodb.get("NewImage")
    if not new_image:
        return None

    record = _deserialize_stream_image(new_image)
    execution = trigger_sf2_for_payment(record, trigger="dynamodb_stream_pipe")
    if not execution:
        return None

    result = {
        "success": True,
        "deploymentId": execution["deploymentId"],
        "executionArn": execution["executionArn"],
        "paymentId": execution.get("paymentId"),
        "trigger": execution.get("trigger", "dynamodb_stream_pipe"),
    }
    print(json.dumps({"level": "info", "message": "SF2_PIPE_STARTED", **result}))
    return result


def _extract_stream_records(event: Dict[str, Any]) -> List[Dict[str, Any]]:
    if isinstance(event.get("Records"), list):
        return event["Records"]
    if event.get("eventName") and event.get("dynamodb"):
        return [event]
    detail = event.get("detail") or {}
    if isinstance(detail.get("Records"), list):
        return detail["Records"]
    if detail.get("eventName") and detail.get("dynamodb"):
        return [detail]
    return []


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    results: List[Dict[str, Any]] = []
    for stream_record in _extract_stream_records(event):
        try:
            outcome = _process_stream_record(stream_record)
            if outcome:
                results.append(outcome)
        except Exception as exc:
            print(json.dumps({"level": "error", "message": "SF2_PIPE_FAILED", "error": str(exc)}))
            raise

    return {"success": True, "processed": len(results), "results": results}
