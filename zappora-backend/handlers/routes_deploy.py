"""Deploy domain routes: onboarding, domains, production deployment."""

from __future__ import annotations

import os
from typing import Any, Dict

from api.domains import validate_domain
from api.payment_confirm import confirm_and_queue_deploy_from_checkout, payment_already_deployed
from api.projects import create_deployment, create_workspace
from router import parse_body, register, response
from services.deployments_service import get_deployment, save_deployment
from services.onboarding_service import save_onboarding
from services.step_functions_service import describe_deployment, resolve_execution_arn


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
        "cloudFrontDistributionIds": os.environ.get(
            "CLOUDFRONT_DISTRIBUTION_IDS", "E3QNG00FON1BAQ,ER5V9LFDEN3K4"
        ).split(","),
        "route53HostedZoneId": os.environ.get("ROUTE53_HOSTED_ZONE_ID", "Z03371671AGZU0W8II65W"),
    }

    checkout = {
        "razorpayOrderId": payment.get("razorpayOrderId"),
        "razorpayPaymentId": payment.get("razorpayPaymentId"),
        "razorpaySignature": payment.get("razorpaySignature"),
    }
    queued = confirm_and_queue_deploy_from_checkout(checkout, sf_payload)

    deployment = create_deployment(payload)["deployment"]
    deployment.update(
        {
            "deploymentId": queued["deploymentId"],
            "id": queued["deploymentId"],
            "executionArn": queued["executionArn"],
            "status": "queued",
            "percent": 2,
            "estimatedSecondsRemaining": 180,
        }
    )
    save_deployment(
        queued["deploymentId"],
        deployment,
        {**payload, "executionArn": queued["executionArn"]},
    )
    return deployment


def _handle_onboarding(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    result = create_workspace(body)
    save_onboarding(result.get("workspace", {}).get("workspaceId"), body, result)
    return response(200, result)


def _handle_validate_domain(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    result = validate_domain(body)
    return response(200, result)


def _handle_deploy(event: Dict[str, Any], context) -> Dict[str, Any]:
    body = parse_body(event)
    billing = body.get("billing") or {}
    payment = {
        "razorpayPaymentId": billing.get("razorpayPaymentId"),
        "razorpayOrderId": billing.get("razorpayOrderId"),
        "razorpaySignature": billing.get("razorpaySignature"),
        "paymentStatus": billing.get("paymentStatus"),
        "planId": (body.get("plan") or {}).get("planId"),
    }
    if payment.get("razorpayPaymentId") and not payment.get("razorpaySignature"):
        payment["razorpaySignature"] = billing.get("razorpaySignature")
    try:
        deployment = _start_production_pipeline(body, payment)
    except ValueError as exc:
        return response(400, {"error": str(exc)})
    return response(200, {"success": True, "deployment": deployment})


def _handle_deploy_status(event: Dict[str, Any], context) -> Dict[str, Any]:
    route_param = event.get("_route_param")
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
    return response(200, {"success": True, "deployment": deployment})


def register_deploy_routes() -> None:
    register("POST", "/api/v1/onboarding", _handle_onboarding)
    register("POST", "/api/v1/domains/validate", _handle_validate_domain)
    register("POST", "/api/v1/deploy", _handle_deploy)
    register("GET", "deploy_status", _handle_deploy_status)


DEPLOY_PREFIXES = [
    "/api/v1/onboarding",
    "/api/v1/domains/",
    "/api/v1/deploy",
    "deploy_status",
]
