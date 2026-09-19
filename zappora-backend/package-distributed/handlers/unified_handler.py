"""Backward-compatible unified handler — delegates to domain routers."""

from handlers.routes_platform_admin import register_platform_admin_routes
from handlers.routes_billing import register_billing_routes
from handlers.routes_deploy import register_deploy_routes
from handlers.routes_preview import register_preview_routes
from handlers.routes_sf2 import register_sf2_routes
from handlers.routes_tenant import register_tenant_routes
from router import dispatch

register_billing_routes()
register_platform_admin_routes()
register_deploy_routes()
register_preview_routes()
register_sf2_routes()
register_tenant_routes()


def handler(event, context):
    return dispatch(event, context, service="unified")
