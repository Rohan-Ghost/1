"""Backward-compatible unified handler — delegates to domain routers."""

from handlers.routes_billing import register_billing_routes
from handlers.routes_deploy import register_deploy_routes
from handlers.routes_preview import register_preview_routes
from router import dispatch

register_billing_routes()
register_deploy_routes()
register_preview_routes()


def handler(event, context):
    return dispatch(event, context, service="unified")
