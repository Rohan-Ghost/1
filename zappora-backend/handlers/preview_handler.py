"""Preview Lambda entry point."""

from handlers.routes_preview import PREVIEW_PREFIXES, register_preview_routes
from router import dispatch

register_preview_routes()


def handler(event, context):
    return dispatch(event, context, service="preview", allowed_prefixes=PREVIEW_PREFIXES)
