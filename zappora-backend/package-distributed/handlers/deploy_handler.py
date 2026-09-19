"""Deploy Lambda entry point."""

from handlers.routes_deploy import DEPLOY_PREFIXES, register_deploy_routes
from router import dispatch

register_deploy_routes()


def handler(event, context):
    return dispatch(event, context, service="deploy", allowed_prefixes=DEPLOY_PREFIXES)
