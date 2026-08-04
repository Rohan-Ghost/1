"""
Unified API Lambda router for Zappora.

Routes:
  POST /signup
  POST /api/v1/onboarding
  POST /api/v1/billing/trial
  POST /api/v1/billing/contact-sales
  POST /api/v1/domains/validate
  POST /api/v1/deploy
  GET  /api/v1/deploy/{deploymentId}
  POST /payments/create-order
  POST /payments/verify
  POST /webhooks/razorpay
"""

import json
import os
import re
from typing import Any, Dict, Optional, Tuple

import boto3

from api.billing import activate_trial, contact_sales
from api.create_order import lambda_handler as create_order_handler
from api.domains import validate_domain
from api.payment_confirm import confirm_payment, payment_already_deployed
from api.projects import create_deployment, create_workspace
from api.razorpay_webhook import lambda_handler as razorpay_webhook_handler
from services.deployments_service import get_deployment, save_deployment
from services.onboarding_service import save_onboarding
from services.step_functions_service import (
    describe_deployment,
    resolve_execution_arn,
    request_production_deployment,
)


def _cors_headers() -> Dict[str, str]:
    return {
        "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
    }


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {**_cors_headers(), "Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def _parse_body(event: Dict[str, Any]) -> Dict[str, Any]:
    try:
        return json.loads(event.get("body") or "{}")
    except json.JSONDecodeError as exc:
        raise ValueError("Request body must be valid JSON.") from exc


def _method(event: Dict[str, Any]) -> str:
    return (
        event.get("httpMethod")
        or (event.get("requestContext") or {}).get("http", {}).get("method", "")
    ).upper()


def _path(event: Dict[str, Any]) -> str:
    raw = event.get("path") or event.get("rawPath") or ""
    stage = (event.get("requestContext") or {}).get("stage")
    if stage and raw.startswith(f"/{stage}/"):
        raw = raw[len(stage) + 1 :]
    return raw.rstrip("/") or "/"


def _route(event: Dict[str, Any]) -> Tuple[str, Optional[str]]:
    path = _path(event)
    match = re.match(r"^/api/v1/deploy/([^/]+)$", path)
    if match:
        return "deploy_status", match.group(1)
    return path, None


def _handle_signup(event: Dict[str, Any], context) -> Dict[str, Any]:
    import boto3

    body = _parse_body(event)
    email = str(body.get("email", "")).strip().lower()
    if not email:
        return _response(400, {"error": "Email is required."})

    table_name = os.environ.get("TABLE_NAME")
    if not table_name:
        return _response(500, {"error": "Early access table is not configured."})

    table = boto3.resource("dynamodb").Table(table_name)
    table.put_item(Item={"email": email})
    return _response(200, {"success": True})


def _start_production_pipeline(payload: Dict[str, Any], payment: Dict[str, Any]) -> Dict[str, Any]:
    order_id = payment.get("razorpayOrderId")
    if order_id:
        existing = payment_already_deployed(order_id)
        if existing:
            deployment = create_deployment(payload)["deployment"]
            deployment.update(
                {
                    "deploymentId": existing["deploymentId"],
                    "id": existing["deploymentId"],
                    "executionArn": existing["executionArn"],
                    "status": "deploying",
                    "percent": 10,
                }
            )
            return deployment

    sf_payload = {
        **payload,
        "payment": payment,
        "source": "api_deploy",
        "region": os.environ.get("AWS_REGION", "us-east-1"),
        "amplifyAppId": os.environ.get("AMPLIFY_APP_ID", "d20kfrefzf4l9a"),
        "cloudFrontDistributionIds": os.environ.get("CLOUDFRONT_DISTRIBUTION_IDS", "E3QNG00FON1BAQ,ER5V9LFDEN3K4").split(","),
        "route53HostedZoneId": os.environ.get("ROUTE53_HOSTED_ZONE_ID", "Z03371671AGZU0W8II65W"),
    }
    razorpay_payment_id = payment.get("razorpayPaymentId") or ""
    execution_name = f"pay-{razorpay_payment_id[-16:]}" if razorpay_payment_id else None

    from services.payment_store import get_by_order_id, mark_sf2_triggered

    payment_record = get_by_order_id(order_id or "") if order_id else None
    execution = request_production_deployment(
        sf_payload,
        execution_name=execution_name,
        payment_id=(payment_record or {}).get("payment_id"),
        razorpay_order_id=order_id,
        razorpay_payment_id=razorpay_payment_id or None,
    )
    if payment_record:
        mark_sf2_triggered(payment_record["payment_id"], execution["deploymentId"], execution.get("eventId"))
    deployment = create_deployment(payload)["deployment"]
    deployment.update(
        {
            "deploymentId": execution["deploymentId"],
            "id": execution["deploymentId"],
            "executionArn": execution["executionArn"],
            "status": "deploying",
            "percent": 5,
            "estimatedSecondsRemaining": 180,
        }
    )
    save_deployment(execution["deploymentId"], deployment, {**payload, "executionArn": execution["executionArn"]})

    return deployment


def handler(event, context):
    try:
        method = _method(event)
        if method == "OPTIONS":
            return _response(204, {})

        route, route_param = _route(event)

        if method == "POST" and route == "/signup":
            return _handle_signup(event, context)

        if method == "POST" and route == "/payments/create-order":
            return create_order_handler(event, context)

        if method == "POST" and route == "/payments/verify":
            body = _parse_body(event)
            result = confirm_payment(body)
            return _response(200, result)

        if method == "POST" and route == "/webhooks/razorpay":
            return razorpay_webhook_handler(event, context)

        if method == "POST" and route == "/api/v1/onboarding":
            body = _parse_body(event)
            result = create_workspace(body)
            save_onboarding(result.get("workspace", {}).get("workspaceId"), body, result)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/billing/trial":
            body = _parse_body(event)
            result = activate_trial(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/billing/contact-sales":
            body = _parse_body(event)
            result = contact_sales(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/domains/validate":
            body = _parse_body(event)
            result = validate_domain(body)
            return _response(200, result)

        if method == "POST" and route == "/api/v1/deploy":
            body = _parse_body(event)
            billing = body.get("billing") or {}
            payment = {
                "razorpayPaymentId": billing.get("razorpayPaymentId"),
                "razorpayOrderId": billing.get("razorpayOrderId"),
                "razorpaySignature": billing.get("razorpaySignature"),
                "paymentStatus": billing.get("paymentStatus"),
                "planId": (body.get("plan") or {}).get("planId"),
            }
            if payment.get("razorpayPaymentId"):
                try:
                    confirm_payment(
                        {
                            "razorpayPaymentId": payment["razorpayPaymentId"],
                            "razorpayOrderId": payment["razorpayOrderId"],
                            "razorpaySignature": payment["razorpaySignature"],
                        }
                    )
                except ValueError as exc:
                    return _response(400, {"error": str(exc)})
            deployment = _start_production_pipeline(body, payment)
            return _response(200, {"success": True, "deployment": deployment})

        if method == "GET" and route == "deploy_status" and route_param:
            stored = get_deployment(route_param)
            execution_arn = (stored or {}).get("executionArn") or resolve_execution_arn(route_param)
            deployment = describe_deployment(execution_arn)
            if stored:
                merged_domain = {**(stored.get("domain") or {}), **(deployment.get("domain") or {})}
                live_domain = deployment.get("domain", {}).get("liveDomain")
                if isinstance(live_domain, str) and live_domain.strip():
                    merged_domain["liveDomain"] = live_domain.strip()
                elif isinstance(merged_domain.get("liveDomain"), dict):
                    nested = merged_domain["liveDomain"]
                    merged_domain["liveDomain"] = (
                        nested.get("liveDomain") or nested.get("customDomain") or nested.get("purchasedDomain") or ""
                    )
                deployment = {
                    **stored,
                    **deployment,
                    "domain": merged_domain,
                    "artifacts": {**(stored.get("artifacts") or {}), **(deployment.get("artifacts") or {})},
                }
            return _response(200, {"success": True, "deployment": deployment})

        return _response(404, {"error": f"No route for {method} {route}"})

    except ValueError as exc:
        return _response(400, {"error": str(exc)})
    except KeyError as exc:
        return _response(404, {"error": str(exc)})
    except Exception as exc:
        return _response(500, {"error": str(exc)})
