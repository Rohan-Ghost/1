"""
CloudWatch latency metrics via Embedded Metric Format (EMF).

Publishes per-request LatencyMs for critical API routes; CloudWatch computes
percentiles (including P95) from the metric stream.
"""

from __future__ import annotations

import json
import os
import time
from typing import Optional

_NAMESPACE = os.environ.get("METRICS_NAMESPACE", "Zappora/API")
_TRACKED_ROUTES = frozenset(
    {
        "/payments/create-order",
        "/api/v1/deploy",
        "deploy_status",
        "/api/v1/preview",
        "/api/v1/preview/generate",
    }
)


def _emit_emf(
    *,
    service: str,
    route: str,
    method: str,
    latency_ms: float,
    status_code: int,
    error: bool = False,
) -> None:
    if route not in _TRACKED_ROUTES:
        return

    payload = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": _NAMESPACE,
                    "Dimensions": [["Service", "Route", "Method"]],
                    "Metrics": [
                        {"Name": "LatencyMs", "Unit": "Milliseconds"},
                        {"Name": "RequestCount", "Unit": "Count"},
                        {"Name": "ErrorCount", "Unit": "Count"},
                    ],
                }
            ],
        },
        "Service": service,
        "Route": route,
        "Method": method,
        "LatencyMs": round(latency_ms, 2),
        "RequestCount": 1,
        "ErrorCount": 1 if error else 0,
        "StatusCode": status_code,
    }
    print(json.dumps(payload))


def emit_request_metric(
    *,
    service: str,
    route: str,
    method: str,
    latency_ms: float,
    status_code: int,
) -> None:
    _emit_emf(
        service=service,
        route=route,
        method=method,
        latency_ms=latency_ms,
        status_code=status_code,
        error=status_code >= 500,
    )


def track_preview_generation(latency_ms: float, *, success: bool, project_id: Optional[str] = None) -> None:
    payload = {
        "_aws": {
            "Timestamp": int(time.time() * 1000),
            "CloudWatchMetrics": [
                {
                    "Namespace": _NAMESPACE,
                    "Dimensions": [["Service", "Route"]],
                    "Metrics": [
                        {"Name": "LatencyMs", "Unit": "Milliseconds"},
                        {"Name": "PreviewGenerationCount", "Unit": "Count"},
                        {"Name": "PreviewErrorCount", "Unit": "Count"},
                    ],
                }
            ],
        },
        "Service": "preview",
        "Route": "/api/v1/preview",
        "LatencyMs": round(latency_ms, 2),
        "PreviewGenerationCount": 1,
        "PreviewErrorCount": 0 if success else 1,
        "ProjectId": project_id or "",
    }
    print(json.dumps(payload))
