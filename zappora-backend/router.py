"""
Shared HTTP router for Zappora Lambda handlers.

Domain handlers register routes; each Lambda entry point passes a service name
and allowed route prefixes so blast radius stays bounded per function.
"""

from __future__ import annotations

import json
import logging
import os
import re
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Tuple

Handler = Callable[[Dict[str, Any], Any], Dict[str, Any]]

_ROUTES: Dict[Tuple[str, str], Handler] = {}


def register(method: str, path: str, handler: Handler) -> None:
    _ROUTES[(method.upper(), _normalize_path(path))] = handler


def _is_tenant_app_origin(origin: str) -> bool:
    lowered = (origin or "").strip().lower()
    if not lowered.startswith("http"):
        return False
    return any(
        lowered.endswith(suffix)
        for suffix in (
            ".amplifyapp.com",
            ".cloudfront.net",
            ".zappora.co",
            ".zappora.app",
        )
    ) or lowered in ("https://zappora.co", "https://www.zappora.co")


def _cors_headers(event: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    allowed_raw = os.environ.get("ALLOWED_ORIGINS") or os.environ.get("ALLOWED_ORIGIN", "*")
    origins = [item.strip() for item in allowed_raw.split(",") if item.strip()]
    origin = origins[0] if origins else "*"
    if event:
        headers = event.get("headers") or {}
        request_origin = headers.get("origin") or headers.get("Origin") or ""
        if request_origin:
            if origins and (origins[0] == "*" or request_origin in origins):
                origin = request_origin if origins[0] != "*" else request_origin
            elif _is_tenant_app_origin(request_origin):
                origin = request_origin
    return {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Headers": "Content-Type,Authorization,X-Tenant-Api-Key",
        "Access-Control-Allow-Methods": "GET,POST,PUT,PATCH,DELETE,OPTIONS",
    }


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def response(status_code: int, body: Dict[str, Any], event: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {**_cors_headers(event), "Content-Type": "application/json"},
        "body": json.dumps(body, default=_json_default),
    }


def parse_body(event: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return json.loads(event.get("body") or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("Request body must be valid JSON.") from exc


def method_of(event: Dict[str, Any]) -> str:
    return (
        event.get("httpMethod")
        or (event.get("requestContext") or {}).get("http", {}).get("method", "")
    ).upper()


def _normalize_path(path: str) -> str:
    return path.rstrip("/") or "/"


def path_of(event: Dict[str, Any]) -> str:
    raw = event.get("path") or event.get("rawPath") or ""
    stage = (event.get("requestContext") or {}).get("stage")
    if stage and raw.startswith(f"/{stage}/"):
        raw = raw[len(stage) + 1 :]
    return _normalize_path(raw)


def match_route(event: Dict[str, Any]) -> Tuple[str, str, Optional[str]]:
    """Return (method, route_key, path_param) where route_key is the registered path."""
    method = method_of(event)
    path = path_of(event)

    artifact_match = re.match(r"^/api/v1/deploy/([^/]+)/artifacts/([^/]+)$", path)
    if artifact_match:
        return method, "deploy_artifact", f"{artifact_match.group(1)}/artifacts/{artifact_match.group(2)}"

    tenant_match = re.match(r"^/api/v1/apps/([^/]+)(/.*)?$", path)
    if tenant_match:
        suffix = (tenant_match.group(2) or "").lstrip("/")
        return method, "tenant_api", f"{tenant_match.group(1)}/{suffix}" if suffix else tenant_match.group(1)

    deploy_match = re.match(r"^/api/v1/deploy/([^/]+)$", path)
    if deploy_match:
        return method, "deploy_status", deploy_match.group(1)

    return method, path, None


def dispatch(
    event: Dict[str, Any],
    context: Any,
    *,
    service: str,
    allowed_prefixes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    method, route_key, route_param = match_route(event)

    if method == "OPTIONS":
        return response(204, {}, event)

    if allowed_prefixes and not _route_allowed(route_key, allowed_prefixes):
        return response(404, {"error": f"No route for {method} {route_key}"}, event)

    handler = _ROUTES.get((method, route_key))
    if not handler:
        return response(404, {"error": f"No route for {method} {route_key}"}, event)

    event = {**event, "_route_param": route_param, "_route_key": route_key}

    start = __import__("time").perf_counter()
    try:
        result = handler(event, context)
    except ValueError as exc:
        result = response(400, {"error": str(exc)}, event)
    except KeyError as exc:
        result = response(404, {"error": str(exc)}, event)
    except Exception:  # noqa: BLE001 - never leak internal/AWS error text to callers
        logging.getLogger(__name__).exception("UNHANDLED_ROUTE_ERROR %s %s", method, route_key)
        result = response(500, {"error": "Internal server error. Please try again or contact support."}, event)

    from services.metrics_service import emit_request_metric

    latency_ms = (__import__("time").perf_counter() - start) * 1000
    status_code = int(result.get("statusCode", 500))
    emit_request_metric(
        service=service,
        route=route_key,
        method=method,
        latency_ms=latency_ms,
        status_code=status_code,
    )
    return result


def _route_allowed(route_key: str, prefixes: List[str]) -> bool:
    if route_key in prefixes:
        return True
    for prefix in prefixes:
        if prefix.endswith("*") and route_key.startswith(prefix[:-1]):
            return True
        if route_key.startswith(prefix.rstrip("/")):
            return True
    return False
