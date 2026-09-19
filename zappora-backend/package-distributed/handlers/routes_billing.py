"""Billing domain routes: payments, webhooks, trials."""

from __future__ import annotations

import os
from typing import Any, Dict

import boto3

from api.billing import activate_trial, contact_sales
from api.create_order import lambda_handler as create_order_handler
from api.payment_confirm import confirm_payment
from api.razorpay_webhook import lambda_handler as razorpay_webhook_handler
from router import parse_body, register, response


def _handle_signup(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    email = str(body.get("email", "")).strip().lower()
    if not email:
        return response(400, {"error": "Email is required."})

    table_name = os.environ.get("TABLE_NAME")
    if not table_name:
        return response(500, {"error": "Early access table is not configured."})

    table = boto3.resource("dynamodb").Table(table_name)
    table.put_item(Item={"email": email})
    return response(200, {"success": True})


def _handle_create_order(event: Dict[str, Any], context) -> Dict[str, Any]:
    return create_order_handler(event, context)


def _handle_verify_payment(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    result = confirm_payment(body)
    return response(200, result)


def _handle_webhook(event: Dict[str, Any], context) -> Dict[str, Any]:
    return razorpay_webhook_handler(event, context)


def _handle_trial(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    result = activate_trial(body)
    return response(200, result)


def _handle_contact_sales(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    result = contact_sales(body)
    return response(200, result)


def register_billing_routes() -> None:
    register("POST", "/signup", _handle_signup)
    register("POST", "/payments/create-order", _handle_create_order)
    register("POST", "/payments/verify", _handle_verify_payment)
    register("POST", "/webhooks/razorpay", _handle_webhook)
    register("POST", "/api/v1/billing/trial", _handle_trial)
    register("POST", "/api/v1/billing/contact-sales", _handle_contact_sales)


BILLING_PREFIXES = [
    "/signup",
    "/payments/",
    "/webhooks/",
    "/api/v1/billing/",
]
