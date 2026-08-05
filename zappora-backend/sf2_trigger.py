"""
EventBridge Pipe consumer — starts sf2 when zappora-payments has status=captured + deploy_payload.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from boto3.dynamodb.types import TypeDeserializer

from services.payment_store import link_deployment
from services.step_functions_service import start_production_deployment

_DESERIALIZER = TypeDeserializer()


def _deserialize_stream_image(image: Dict[str, Any]) -> Dict[str, Any]:
    return {key: _DESERIALIZER.deserialize(value) for key, value in image.items()}


def _parse_deploy_payload(record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw = record.get("deploy_payload")
    if not raw:
        return None
    if isinstance(raw, dict):
        return raw
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _should_start_sf2(record: Dict[str, Any]) -> bool:
    if record.get("status") != "captured":
        return False
    if not record.get("deploy_payload"):
        return False
    if record.get("execution_arn"):
        return False
    if record.get("sf_triggered_at"):
        return False
    return True


def _execution_name(record: Dict[str, Any]) -> str:
    razorpay_payment_id = str(record.get("razorpay_payment_id") or "")
    if razorpay_payment_id:
        return f"pay-{razorpay_payment_id[-16:]}"
    return f"pay-{str(record.get('payment_id', ''))[-16:]}"


def _process_stream_record(stream_record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    dynamodb = stream_record.get("dynamodb") or {}
    new_image = dynamodb.get("NewImage")
    if not new_image:
        return None

    record = _deserialize_stream_image(new_image)
    if not _should_start_sf2(record):
        return None

    sf_payload = _parse_deploy_payload(record)
    if not sf_payload:
        return None

    execution_name = _execution_name(record)
    execution = start_production_deployment(sf_payload, execution_name=execution_name)

    payment_id = record.get("payment_id")
    if payment_id:
        link_deployment(payment_id, execution["deploymentId"], execution["executionArn"])

    result = {
        "success": True,
        "deploymentId": execution["deploymentId"],
        "executionArn": execution["executionArn"],
        "paymentId": payment_id,
        "trigger": "dynamodb_stream_pipe",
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
