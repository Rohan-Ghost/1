"""Backward-compatible unified handler - delegates to domain routers (HTTP API only)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from handlers.routes_platform_admin import register_platform_admin_routes
from handlers.routes_billing import register_billing_routes
from handlers.routes_deploy import register_deploy_routes
from handlers.routes_preview import register_preview_routes
from handlers.routes_sf2 import register_sf2_routes
from handlers.routes_tenant import register_tenant_routes
from router import dispatch

logger = logging.getLogger(__name__)

register_billing_routes()
register_platform_admin_routes()
register_deploy_routes()
register_preview_routes()
register_sf2_routes()
register_tenant_routes()

MISCONFIGURED_HANDLER_ERROR = (
    "Lambda is configured with index.handler (HTTP API router) but was invoked with a "
    "non-HTTP event. SF2 stage Lambdas must use the handler in config/aws-production.json "
    "sf2StageHandlers."
)


def _is_http_event(event: Any) -> bool:
    return isinstance(event, dict) and any(k in event for k in ("requestContext", "httpMethod", "rawPath", "routeKey"))


def handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    if not _is_http_event(event):
        # Step Functions / direct invokes: fail explicitly so Choice states see success=false
        # (routes to MarkFailed) instead of an HTTP 404 body with no "success" key.
        logger.error("MISCONFIGURED_HANDLER keys=%s", sorted(event)[:10] if isinstance(event, dict) else type(event).__name__)
        return {"success": False, "statusCode": 500, "error": MISCONFIGURED_HANDLER_ERROR}
    return dispatch(event, context, service="unified")
