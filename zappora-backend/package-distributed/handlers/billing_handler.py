"""Billing Lambda entry point."""

from handlers.routes_billing import BILLING_PREFIXES, register_billing_routes
from router import dispatch

register_billing_routes()


def handler(event, context):
    return dispatch(event, context, service="billing", allowed_prefixes=BILLING_PREFIXES)
