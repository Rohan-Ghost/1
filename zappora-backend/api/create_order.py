"""
Lambda handler for POST /payments/create-order.

Request
-------
Headers:
    Authorization: Bearer <Cognito ID Token>
    Content-Type: application/json

Body:
    { "planId": "business_monthly" }

Response (200)
--------------
Razorpay order object ready for Razorpay Checkout SDK:
    {
        "id": "order_...",
        "amount": 99900,
        "currency": "INR",
        "receipt": "rcpt_...",
        "key": "<RAZORPAY_KEY_ID>"
    }
"""

import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import boto3
import razorpay
from botocore.exceptions import ClientError
from jose import JWTError, jwt
from jose.backends import RSAKey
import urllib.request

from services.payment_store import build_pending_payment_record
from services.plans_catalog import get_plan as get_catalog_plan, normalize_plan_id

# ---------------------------------------------------------------------------
# Logging setup — structured JSON so CloudWatch Insights can query fields
# ---------------------------------------------------------------------------
logger = logging.getLogger()
logger.setLevel(logging.INFO)


def _log(level: str, stage: str, message: str, **extra):
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "level": level,
        "stage": stage,
        "message": message,
        **extra,
    }
    getattr(logger, level.lower())(json.dumps(record))


# ---------------------------------------------------------------------------
# Environment variables — fail fast at cold start if any are missing
# ---------------------------------------------------------------------------
_REQUIRED_ENV = [
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "PAYMENTS_TABLE",
    "COGNITO_USER_POOL_ID",
    "COGNITO_REGION",
    "COGNITO_APP_CLIENT_ID",
]


def _load_env() -> dict:
    missing = [v for v in _REQUIRED_ENV if not os.environ.get(v)]
    if missing:
        raise EnvironmentError(
            f"Missing required environment variables: {', '.join(missing)}"
        )
    return {v: os.environ[v] for v in _REQUIRED_ENV}


# Initialise once per container (warm re-use)
try:
    ENV = _load_env()
except EnvironmentError as _env_err:
    _log("error", "INIT", "Environment variable check failed", error=str(_env_err))
    ENV = {}

# ---------------------------------------------------------------------------
# Cognito JWKS — cached per Lambda container lifetime
# ---------------------------------------------------------------------------
_JWKS_CACHE: dict | None = None


def _get_jwks(region: str, user_pool_id: str) -> dict:
    global _JWKS_CACHE
    if _JWKS_CACHE is not None:
        return _JWKS_CACHE
    url = (
        f"https://cognito-idp.{region}.amazonaws.com"
        f"/{user_pool_id}/.well-known/jwks.json"
    )
    _log("info", "JWKS_FETCH", "Fetching JWKS", url=url)
    with urllib.request.urlopen(url, timeout=5) as resp:  # nosec B310
        _JWKS_CACHE = json.loads(resp.read())
    _log("info", "JWKS_FETCH", "JWKS fetched and cached", key_count=len(_JWKS_CACHE.get("keys", [])))
    return _JWKS_CACHE


# ---------------------------------------------------------------------------
# JWT validation
# ---------------------------------------------------------------------------

def _validate_token(token: str, env: dict) -> dict:
    """
    Verify a Cognito-issued JWT (ID token or Access token).

    Returns the decoded claims dict on success.
    Raises ValueError with a human-readable message on failure.
    """
    _log("info", "JWT_VALIDATE", "Validating Bearer token")

    region = env["COGNITO_REGION"]
    user_pool_id = env["COGNITO_USER_POOL_ID"]
    client_id = env["COGNITO_APP_CLIENT_ID"]
    issuer = f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"

    try:
        # Decode header to find the key id (kid)
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        if not kid:
            raise ValueError("Token header missing 'kid' claim.")

        jwks = _get_jwks(region, user_pool_id)
        matching_key = next(
            (k for k in jwks.get("keys", []) if k["kid"] == kid), None
        )
        if matching_key is None:
            raise ValueError(f"No JWKS key found for kid={kid!r}.")

        # Verify signature, issuer, expiry.
        # at_hash is only verifiable when the access token is also supplied — skip for API auth.
        claims = jwt.decode(
            token,
            matching_key,
            algorithms=["RS256"],
            issuer=issuer,
            options={"verify_aud": False, "verify_at_hash": False},
        )

        # Manually enforce audience for ID tokens (token_use == "id")
        token_use = claims.get("token_use")
        if token_use == "id":
            if claims.get("aud") != client_id:
                raise ValueError(
                    f"Token audience {claims.get('aud')!r} does not match "
                    f"expected client ID {client_id!r}."
                )
        elif token_use == "access":
            # Access tokens: verify client_id claim instead of aud
            if claims.get("client_id") != client_id:
                raise ValueError(
                    f"Access token client_id {claims.get('client_id')!r} does "
                    f"not match expected client ID {client_id!r}."
                )
        else:
            raise ValueError(f"Unexpected token_use claim: {token_use!r}.")

        # Expiry double-check (jose already checks this but be explicit)
        if claims.get("exp", 0) < int(time.time()):
            raise ValueError("Token has expired.")

        user_sub = claims.get("sub") or claims.get("username", "")
        _log("info", "JWT_VALID", "JWT validated successfully", sub=user_sub, token_use=token_use)
        return claims

    except JWTError as exc:
        _log("warning", "JWT_INVALID", "JWT verification failed", error=str(exc))
        raise ValueError(f"JWT verification failed: {exc}") from exc


# ---------------------------------------------------------------------------
# DynamoDB helpers
# ---------------------------------------------------------------------------

def _resolve_plan(plans_table_name: str | None, plan_id: str) -> dict:
    """
    Resolve plan pricing from the authoritative catalog.
    DynamoDB is optional enrichment — amount always comes from catalog.
    """
    normalized_id = normalize_plan_id(plan_id)
    catalog_plan = get_catalog_plan(normalized_id)
    if not catalog_plan:
        _log("warning", "PLAN_NOT_FOUND", "Unknown plan requested", plan_id=plan_id)
        raise KeyError(f"Plan '{plan_id}' not found.")

    plan = {
        "plan_id": catalog_plan["plan_id"],
        "plan_name": catalog_plan["plan_name"],
        "amount": int(catalog_plan["amount"]),
        "currency": catalog_plan.get("currency", "INR"),
        "billing_period": catalog_plan.get("billing_period", "monthly"),
        "catalog_plan_id": catalog_plan.get("catalog_plan_id"),
        "trial_days": catalog_plan.get("trial_days", 14),
    }

    if plans_table_name:
        _log("info", "DYNAMO_PLAN_LOOKUP", "Checking DynamoDB plan metadata", plan_id=normalized_id)
        try:
            dynamodb = boto3.resource("dynamodb")
            table = dynamodb.Table(plans_table_name)
            plan_key = "planId" if plans_table_name.strip().lower() == "plans" else "plan_id"
            response = table.get_item(Key={plan_key: normalized_id})
            item = response.get("Item")
            if item:
                _log("info", "DYNAMO_PLAN_FOUND", "DynamoDB metadata found", plan_id=normalized_id)
                plan["metadata"] = item.get("metadata", {})
        except ClientError as exc:
            _log("warning", "DYNAMO_PLAN_LOOKUP", "DynamoDB lookup failed; using catalog", error=str(exc))

    _log(
        "info",
        "PLAN_RESOLVED",
        "Plan resolved from catalog",
        plan_id=plan["plan_id"],
        amount=plan["amount"],
        currency=plan["currency"],
    )
    return plan


def _save_pending_payment(payments_table_name: str, payment_record: dict) -> None:
    """Persist a pending payment record to DynamoDB."""
    pid_key = "paymentId" if payments_table_name.strip().lower() == "payments" else "payment_id"
    _log("info", "DYNAMO_PAYMENT_SAVE", "Saving pending payment", payment_id=payment_record.get(pid_key))
    dynamodb = boto3.resource("dynamodb")
    table = dynamodb.Table(payments_table_name)
    try:
        table.put_item(Item=payment_record)
    except ClientError as exc:
        _log("error", "DYNAMO_PAYMENT_SAVE", "DynamoDB error saving payment", error=str(exc))
        raise RuntimeError(f"DynamoDB error saving payment: {exc.response['Error']['Message']}") from exc
    _log("info", "DYNAMO_PAYMENT_SAVED", "Pending payment saved", payment_id=payment_record["payment_id"])


# ---------------------------------------------------------------------------
# Razorpay helpers
# ---------------------------------------------------------------------------

def _create_razorpay_order(env: dict, amount_paise: int, currency: str, receipt: str) -> dict:
    """
    Create a Razorpay order.
    amount_paise is the amount in the smallest currency unit (paise for INR).
    """
    _log(
        "info",
        "RAZORPAY_CREATE_ORDER",
        "Creating Razorpay order",
        amount_paise=amount_paise,
        currency=currency,
        receipt=receipt,
    )
    client = razorpay.Client(auth=(env["RAZORPAY_KEY_ID"], env["RAZORPAY_KEY_SECRET"]))
    try:
        order = client.order.create(
            {
                "amount": amount_paise,
                "currency": currency,
                "receipt": receipt,
                "payment_capture": 1,  # auto-capture
            }
        )
    except razorpay.errors.BadRequestError as exc:
        _log("error", "RAZORPAY_BAD_REQUEST", "Razorpay bad request", error=str(exc))
        raise ValueError(f"Razorpay bad request: {exc}") from exc
    except Exception as exc:
        _log("error", "RAZORPAY_ERROR", "Razorpay order creation failed", error=str(exc))
        raise RuntimeError(f"Razorpay error: {exc}") from exc

    _log(
        "info",
        "RAZORPAY_ORDER_CREATED",
        "Razorpay order created",
        order_id=order.get("id"),
        status=order.get("status"),
    )
    return order


# ---------------------------------------------------------------------------
# CORS headers
# ---------------------------------------------------------------------------

def _cors_headers() -> dict:
    return {
        "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "*"),
        "Access-Control-Allow-Headers": "Content-Type,Authorization",
        "Access-Control-Allow-Methods": "POST,OPTIONS",
    }


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------

def _response(status_code: int, body: dict) -> dict:
    return {
        "statusCode": status_code,
        "headers": {**_cors_headers(), "Content-Type": "application/json"},
        "body": json.dumps(body),
    }


# ---------------------------------------------------------------------------
# Lambda entry point
# ---------------------------------------------------------------------------

def lambda_handler(event, context):  # noqa: C901
    request_id = context.aws_request_id if context else str(uuid.uuid4())
    _log("info", "START_REQUEST", "Received event", request_id=request_id,
         raw_path=event.get("rawPath") or event.get("path"),
         route_key=event.get("routeKey"),
         http_method=event.get("httpMethod") or (event.get("requestContext") or {}).get("http", {}).get("method"),
    )

    # ── Handle preflight OPTIONS ──────────────────────────────────────────
    method = (
        event.get("httpMethod")
        or (event.get("requestContext") or {}).get("http", {}).get("method", "")
    ).upper()
    if method == "OPTIONS":
        return _response(204, {})

    # ── Fail fast if environment is not configured ────────────────────────
    if not ENV:
        _log("error", "ENV_MISSING", "Lambda is missing required environment variables")
        return _response(500, {"error": "Server configuration error. Contact support."})

    # ── Extract and validate Authorization header ─────────────────────────
    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    auth_header = headers.get("authorization", "")
    _log("info", "AUTH_HEADER", "Authorization header present", present=bool(auth_header))

    if not auth_header:
        _log("warning", "AUTH_MISSING", "No Authorization header in request")
        return _response(401, {"error": "Missing Authorization header."})

    if not auth_header.lower().startswith("bearer "):
        _log("warning", "AUTH_MALFORMED", "Authorization header is not a Bearer token")
        return _response(401, {"error": "Authorization header must use Bearer scheme."})

    token = auth_header[7:]  # strip "Bearer "

    try:
        claims = _validate_token(token, ENV)
    except ValueError as exc:
        _log("warning", "AUTH_FAILED", "Token validation failed", error=str(exc))
        return _response(401, {"error": "Unauthorized. " + str(exc)})

    user_sub = claims.get("sub", "unknown")

    # ── Parse request body ────────────────────────────────────────────────
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError as exc:
        _log("warning", "BODY_PARSE_ERROR", "Invalid JSON body", error=str(exc))
        return _response(400, {"error": "Request body must be valid JSON."})

    plan_id = body.get("planId", "").strip()
    _log("info", "REQUEST_BODY", "Parsed request body", plan_id=plan_id)

    if not plan_id:
        return _response(400, {"error": "Missing required field: planId."})

    # ── Resolve plan from authoritative catalog ───────────────────────────
    try:
        plan = _resolve_plan(ENV.get("PLANS_TABLE"), plan_id)
    except KeyError as exc:
        return _response(404, {"error": str(exc)})
    except RuntimeError as exc:
        return _response(500, {"error": str(exc)})

    amount_paise: int = int(plan["amount"])
    currency: str = plan.get("currency", "INR")
    _log("info", "PLAN_PRICE", "Plan price resolved", plan_id=plan_id, amount_paise=amount_paise, currency=currency)

    # ── Razorpay: create order ────────────────────────────────────────────
    receipt = f"rcpt_{uuid.uuid4().hex[:12]}"
    try:
        order = _create_razorpay_order(ENV, amount_paise, currency, receipt)
    except ValueError as exc:
        return _response(400, {"error": str(exc)})
    except RuntimeError as exc:
        return _response(500, {"error": str(exc)})

    # ── DynamoDB: save pending payment record ─────────────────────────────
    payment_record = build_pending_payment_record(
        f"pay_{uuid.uuid4().hex[:12]}",
        order["id"],
        user_sub,
        plan,
        amount_paise,
        currency,
        receipt,
    )
    try:
        _save_pending_payment(ENV["PAYMENTS_TABLE"], payment_record)
    except RuntimeError as exc:
        # Non-fatal — order was created; log and continue so checkout can proceed
        _log("error", "PAYMENT_RECORD_SAVE_FAILED", "Could not save pending payment to DynamoDB", error=str(exc))

    # ── Return Razorpay order + key to frontend ───────────────────────────
    response_body = {
        **order,
        "key": ENV["RAZORPAY_KEY_ID"],
        "razorpayKey": ENV["RAZORPAY_KEY_ID"],
        "order_id": order["id"],
        "plan": {
            "planId": plan["plan_id"],
            "planName": plan["plan_name"],
            "amount": amount_paise,
            "currency": currency,
            "billingPeriod": plan.get("billing_period", "monthly"),
            "displayAmount": f"₹{amount_paise // 100:,}",
        },
    }
    _log("info", "RETURNING_RESPONSE", "Order creation successful",
         order_id=order["id"], payment_id=payment_record.get("paymentId") or payment_record.get("payment_id"))
    return _response(200, response_body)
