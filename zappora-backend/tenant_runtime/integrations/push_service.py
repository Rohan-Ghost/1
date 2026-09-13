"""Amazon SNS push notifications for Scale-tier tenants."""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

SNS_TOPIC_ARN = os.environ.get("SNS_PUSH_TOPIC_ARN", "")
SNS_PLATFORM_ARN = os.environ.get("SNS_PLATFORM_APPLICATION_ARN", "")


def is_configured() -> bool:
    return bool(SNS_TOPIC_ARN or SNS_PLATFORM_ARN)


def send_to_devices(
    *,
    title: str,
    message: str,
    device_tokens: List[str] | None = None,
    data: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Publish push via SNS topic or direct platform endpoints."""
    if not is_configured():
        return {"status": "skipped", "provider": "sns", "reason": "SNS_PUSH_TOPIC_ARN not configured"}

    client = boto3.client("sns")
    payload = {
        "default": message,
        "GCM": json.dumps({"notification": {"title": title, "body": message}, "data": data or {}}),
        "APNS": json.dumps({"aps": {"alert": {"title": title, "body": message}}}),
    }
    sent = 0
    errors: List[str] = []

    if SNS_TOPIC_ARN:
        try:
            response = client.publish(
                TopicArn=SNS_TOPIC_ARN,
                Message=json.dumps(payload),
                MessageStructure="json",
                Subject=title[:100],
            )
            return {
                "status": "sent",
                "provider": "sns",
                "messageId": response.get("MessageId"),
                "target": "topic",
            }
        except ClientError as exc:
            logger.warning("SNS topic publish failed: %s", exc)
            errors.append(str(exc))

    tokens = [t for t in (device_tokens or []) if t]
    for token in tokens[:50]:
        try:
            client.publish(
                TargetArn=token if token.startswith("arn:aws:sns:") else None,
                PhoneNumber=token if token.startswith("+") else None,
                Message=message,
                MessageAttributes={
                    "title": {"DataType": "String", "StringValue": title[:100]},
                },
            )
            sent += 1
        except ClientError as exc:
            errors.append(str(exc))

    if sent:
        return {"status": "sent", "provider": "sns", "delivered": sent, "errors": errors}
    return {"status": "failed", "provider": "sns", "errors": errors or ["No SNS targets available"]}
