"""Amazon SES email delivery for tenant notifications."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

import boto3
from botocore.exceptions import BotoCoreError, ClientError

logger = logging.getLogger(__name__)

SES_FROM_EMAIL = os.environ.get("SES_FROM_EMAIL", "") or os.environ.get("ZAPPORA_FROM_EMAIL", "noreply@zappora.co")
SES_REGION = os.environ.get("SES_REGION", os.environ.get("AWS_REGION", "us-east-1"))

# SES refusals caused by sender or account setup, not by the caller's request.
_PROVIDER_ERROR_CODES = frozenset({
    "MessageRejected",
    "MailFromDomainNotVerifiedException",
    "AccountSendingPausedException",
    "ConfigurationSetSendingPausedException",
})


class EmailProviderUnavailable(RuntimeError):
    """SES cannot send because the sender identity or account is not ready."""


def is_configured() -> bool:
    return bool(SES_FROM_EMAIL)


def sender_identity_status() -> str:
    """Return 'verified', 'unverified', 'unconfigured', or 'unknown' for the SES sender.

    A verified domain lets any address in it send, so either identity counts.
    """
    sender = (SES_FROM_EMAIL or "").strip()
    if not sender:
        return "unconfigured"
    domain = sender.rsplit("@", 1)[1] if "@" in sender else ""
    identities = [i for i in (sender, domain) if i]
    try:
        client = boto3.client("ses", region_name=SES_REGION)
        response = client.get_identity_verification_attributes(Identities=identities)
    except (ClientError, BotoCoreError) as exc:
        code = exc.response.get("Error", {}).get("Code") if isinstance(exc, ClientError) else type(exc).__name__
        logger.warning("SES identity check unavailable: %s", code)
        return "unknown"
    attrs = response.get("VerificationAttributes") or {}
    if any((attrs.get(i) or {}).get("VerificationStatus") == "Success" for i in identities):
        return "verified"
    return "unverified"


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
        message = exc.response["Error"].get("Message", str(exc))
        if exc.response["Error"].get("Code") in _PROVIDER_ERROR_CODES:
            raise EmailProviderUnavailable(f"Email provider unavailable: {message}") from exc
        raise RuntimeError(f"Email delivery failed: {message}") from exc

    return {
        "messageId": response.get("MessageId", ""),
        "to": to,
        "status": "sent",
        "provider": "ses",
    }
