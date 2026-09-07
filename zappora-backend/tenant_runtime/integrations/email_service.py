"""Amazon SES email delivery for tenant notifications."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

SES_FROM_EMAIL = os.environ.get("SES_FROM_EMAIL", "") or os.environ.get("ZAPPORA_FROM_EMAIL", "noreply@zappora.co")
SES_REGION = os.environ.get("SES_REGION", os.environ.get("AWS_REGION", "us-east-1"))


def is_configured() -> bool:
    return bool(SES_FROM_EMAIL)


def send_email(*, to: str, subject: str, body_text: str, body_html: str = "") -> Dict[str, Any]:
    if not to:
        raise ValueError("to email is required.")
    if not is_configured():
        raise RuntimeError("SES is not configured (SES_FROM_EMAIL).")

    client = boto3.client("ses", region_name=SES_REGION)
    message: Dict[str, Any] = {
        "Subject": {"Data": subject, "Charset": "UTF-8"},
        "Body": {"Text": {"Data": body_text, "Charset": "UTF-8"}},
    }
    if body_html:
        message["Body"]["Html"] = {"Data": body_html, "Charset": "UTF-8"}

    try:
        response = client.send_email(
            Source=SES_FROM_EMAIL,
            Destination={"ToAddresses": [to]},
            Message=message,
        )
    except ClientError as exc:
        logger.error("SES send_email failed: %s", exc)
        raise RuntimeError(f"Email delivery failed: {exc.response['Error'].get('Message', exc)}") from exc

    return {
        "messageId": response.get("MessageId", ""),
        "to": to,
        "status": "sent",
        "provider": "ses",
    }
