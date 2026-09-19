"""HTTP routes for tenant app runtime API."""

from __future__ import annotations

from typing import Any, Dict

from router import parse_body, register, response
from tenant_runtime.api import dispatch_tenant_request


def _headers_from_event(event: Dict[str, Any]) -> Dict[str, str]:
    raw = event.get("headers") or {}
    return {str(k).lower(): str(v) for k, v in raw.items()}


def _handle_tenant_api(event: Dict[str, Any], context) -> Dict[str, Any]:
    route_param = event.get("_route_param") or ""
    tenant_id, _, sub_path = route_param.partition("/")
    if not tenant_id:
        return response(400, {"error": "tenantId is required."})

    method = event.get("httpMethod") or event.get("requestContext", {}).get("http", {}).get("method", "GET")
    body = {}
    if method in ("POST", "PUT", "PATCH"):
        try:
            body = parse_body(event)
        except ValueError as exc:
            return response(400, {"error": str(exc)})

    query = event.get("queryStringParameters") or {}
    if query is None:
        query = {}

    raw_body = event.get("body") or ""
    if event.get("isBase64Encoded") and raw_body:
        import base64

        raw_bytes = base64.b64decode(raw_body)
    elif isinstance(raw_body, str):
        raw_bytes = raw_body.encode("utf-8")
    else:
        raw_bytes = raw_body or b""

    status_code, payload = dispatch_tenant_request(
        tenant_id,
        method.upper(),
        sub_path,
        body,
        _headers_from_event(event),
        query=query,
        raw_body=raw_bytes,
    )
    result = response(status_code, payload)
    origin = _headers_from_event(event).get("origin", "")
    if origin and (
        origin.endswith(".cloudfront.net")
        or origin.endswith(".zappora.co")
        or origin.endswith(".zappora.app")
        or origin.endswith(".amplifyapp.com")
    ):
        result["headers"]["Access-Control-Allow-Origin"] = origin
    return result


def register_tenant_routes() -> None:
    register("GET", "tenant_api", _handle_tenant_api)
    register("POST", "tenant_api", _handle_tenant_api)
    register("PUT", "tenant_api", _handle_tenant_api)
    register("PATCH", "tenant_api", _handle_tenant_api)
    register("DELETE", "tenant_api", _handle_tenant_api)


TENANT_PREFIXES = ["tenant_api"]
