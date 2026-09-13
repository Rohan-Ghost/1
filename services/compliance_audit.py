"""Compliance audit trail — Zone B/C regulated verticals (HIPAA/PCI readiness)."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

AUDIT_LOG_GROUP = os.environ.get("ZAPPORA_COMPLIANCE_LOG_GROUP", "/zappora/compliance/audit")
AUDIT_ENABLED = os.environ.get("SF2_COMPLIANCE_AUDIT", "true").lower() in ("1", "true", "yes")


def _logs():
    return boto3.client("logs")


def ensure_audit_log_group(retention_days: int = 90) -> None:
    if not AUDIT_ENABLED:
        return
    client = _logs()
    try:
        client.create_log_group(logGroupName=AUDIT_LOG_GROUP)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceAlreadyExistsException":
            raise
    try:
        client.put_retention_policy(logGroupName=AUDIT_LOG_GROUP, retentionInDays=retention_days)
    except ClientError as exc:
        logger.warning("Could not set audit log retention: %s", exc)


def _ensure_log_stream(log_stream_name: str) -> None:
    client = _logs()
    try:
        client.create_log_stream(logGroupName=AUDIT_LOG_GROUP, logStreamName=log_stream_name)
    except ClientError as exc:
        if exc.response["Error"]["Code"] != "ResourceAlreadyExistsException":
            raise


def log_event(
    *,
    tenant_id: str,
    action: str,
    resource: str,
    actor: str = "system",
    zone: str = "A",
    vertical: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    if not AUDIT_ENABLED:
        return
    payload = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tenantId": tenant_id,
        "action": action,
        "resource": resource,
        "actor": actor,
        "complianceZone": zone,
        "vertical": vertical,
        "metadata": metadata or {},
    }
    try:
        client = _logs()
        stream = tenant_id.replace("/", "-")[:128]
        _ensure_log_stream(stream)
        ts = int(datetime.now(timezone.utc).timestamp() * 1000)
        client.put_log_events(
            logGroupName=AUDIT_LOG_GROUP,
            logStreamName=stream,
            logEvents=[{"timestamp": ts, "message": json.dumps(payload, default=str)}],
        )
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ResourceNotFoundException":
            ensure_audit_log_group()
            try:
                log_event(
                    tenant_id=tenant_id,
                    action=action,
                    resource=resource,
                    actor=actor,
                    zone=zone,
                    vertical=vertical,
                    metadata=metadata,
                )
            except ClientError:
                logger.warning("Compliance audit log failed for tenant %s", tenant_id)
        else:
            logger.warning("Compliance audit log failed: %s", exc)
