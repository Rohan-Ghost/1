"""Tenant business API — bookings, services, customers, auth, analytics."""

from __future__ import annotations

import hmac
import hashlib
import os
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import boto3
from botocore.exceptions import ClientError

from tenant_runtime import extended_api
from tenant_runtime.plan_gate import check_route_access
from tenant_runtime.repository import get_tenant, list_entities, put_entity

COGNITO_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
COGNITO_CLIENT_ID = os.environ.get("COGNITO_APP_CLIENT_ID", "")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _validate_tenant_access(tenant_id: str, headers: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    tenant = get_tenant(tenant_id)
    if not tenant or tenant.get("status") != "live":
        return None, "Tenant not found or not active."
    api_key = headers.get("x-tenant-api-key") or headers.get("X-Tenant-Api-Key", "")
    auth = headers.get("authorization") or headers.get("Authorization", "")
    if not api_key and not auth:
        return None, "Unauthorized."
    if api_key and hmac.compare_digest(api_key, tenant.get("api_key", "")):
        return tenant, None
    if auth.startswith("Bearer ") and COGNITO_POOL_ID:
        token = auth[7:].strip()
        if _verify_cognito_token(token, tenant_id):
            return tenant, None
    return None, "Unauthorized."


def _verify_cognito_token(token: str, tenant_id: str) -> bool:
    try:
        client = boto3.client("cognito-idp")
        response = client.get_user(AccessToken=token)
        attrs = {a["Name"]: a["Value"] for a in response.get("UserAttributes", [])}
        return attrs.get("custom:tenant_id", tenant_id) == tenant_id
    except ClientError:
        return False


def get_config(tenant_id: str) -> Dict[str, Any]:
    tenant = get_tenant(tenant_id)
    if not tenant:
        raise KeyError("Tenant not found.")
    return {
        "tenantId": tenant_id,
        "appName": tenant.get("app_name"),
        "vertical": tenant.get("vertical"),
        "planId": tenant.get("plan_id"),
        "features": tenant.get("features", []),
        "modules": tenant.get("modules", {}),
        "apiUrl": tenant.get("api_url"),
        "status": tenant.get("status"),
    }


def list_services(tenant_id: str) -> List[Dict[str, Any]]:
    items = list_entities(tenant_id, "SERVICE")
    return [_public_entity(item) for item in items]


def list_bookings(tenant_id: str) -> List[Dict[str, Any]]:
    items = list_entities(tenant_id, "BOOKING")
    return [_public_entity(item) for item in items]


def create_booking(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    service_name = body.get("serviceName") or body.get("service", "Service")
    customer = body.get("customer") or body.get("customerName", "Walk-in")
    start = body.get("start") or body.get("scheduledAt") or _now_iso()
    amount = int(body.get("amount") or body.get("price") or 0)
    item = put_entity(
        tenant_id,
        "BOOKING",
        {
            "serviceName": service_name,
            "customer": customer,
            "start": start,
            "status": body.get("status", "confirmed"),
            "amount": amount,
            "currency": body.get("currency", "INR"),
            "notes": body.get("notes", ""),
        },
    )
    return _public_entity(item)


def list_customers(tenant_id: str) -> List[Dict[str, Any]]:
    items = list_entities(tenant_id, "CUSTOMER")
    return [_public_entity(item) for item in items]


def create_customer(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    item = put_entity(
        tenant_id,
        "CUSTOMER",
        {
            "name": body.get("name", "Customer"),
            "email": body.get("email", ""),
            "phone": body.get("phone", ""),
            "tags": body.get("tags", []),
        },
    )
    return _public_entity(item)


def analytics_summary(tenant_id: str) -> Dict[str, Any]:
    bookings = list_entities(tenant_id, "BOOKING", limit=500)
    services = list_entities(tenant_id, "SERVICE", limit=100)
    customers = list_entities(tenant_id, "CUSTOMER", limit=500)
    revenue = sum(int(b.get("amount") or 0) for b in bookings if b.get("status") != "cancelled")
    return {
        "bookings": len(bookings),
        "services": len(services),
        "customers": len(customers),
        "revenue": revenue,
        "currency": "INR",
        "updatedAt": _now_iso(),
    }


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def _find_local_user(tenant_id: str, email: str) -> Optional[Dict[str, Any]]:
    email = email.strip().lower()
    for item in list_entities(tenant_id, "USER", limit=50):
        if (item.get("email") or "").lower() == email:
            return item
    return None


def signup(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    name = body.get("name") or email.split("@")[0]
    role = body.get("role") or "customer"
    if not email or not password:
        raise ValueError("email and password are required.")
    if not COGNITO_POOL_ID or not COGNITO_CLIENT_ID:
        user_id = str(uuid.uuid4())
        put_entity(
            tenant_id,
            "USER",
            {"email": email, "name": name, "role": role, "passwordHash": _hash_password(password)},
            entity_id=user_id,
        )
        token = f"local_{secrets.token_hex(16)}"
        return {
            "userId": user_id,
            "email": email,
            "name": name,
            "role": role,
            "token": token,
            "accessToken": token,
            "mode": "local",
            "message": "Account created.",
        }

    client = boto3.client("cognito-idp")
    try:
        response = client.sign_up(
            ClientId=COGNITO_CLIENT_ID,
            Username=email,
            Password=password,
            UserAttributes=[
                {"Name": "email", "Value": email},
                {"Name": "name", "Value": name},
                {"Name": "custom:tenant_id", "Value": tenant_id},
                {"Name": "custom:role", "Value": role},
            ],
        )
        return {"userSub": response.get("UserSub"), "email": email, "role": role, "mode": "cognito"}
    except ClientError as exc:
        raise ValueError(exc.response["Error"].get("Message", "Signup failed.")) from exc


def signin(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    role_hint = body.get("role") or ""
    if not email or not password:
        raise ValueError("email and password are required.")
    if not COGNITO_POOL_ID or not COGNITO_CLIENT_ID:
        user = _find_local_user(tenant_id, email)
        if not user:
            raise ValueError("Invalid email or password.")
        stored_hash = user.get("passwordHash") or ""
        if stored_hash and not hmac.compare_digest(stored_hash, _hash_password(password)):
            raise ValueError("Invalid email or password.")
        token = f"local_{secrets.token_hex(16)}"
        role = user.get("role") or role_hint or "customer"
        return {
            "email": email,
            "name": user.get("name") or email.split("@")[0],
            "role": role,
            "userId": user.get("entity_id"),
            "token": token,
            "accessToken": token,
            "expiresIn": 3600,
            "mode": "local",
        }

    client = boto3.client("cognito-idp")
    try:
        response = client.initiate_auth(
            ClientId=COGNITO_CLIENT_ID,
            AuthFlow="USER_PASSWORD_AUTH",
            AuthParameters={"USERNAME": email, "PASSWORD": password},
        )
        result = response.get("AuthenticationResult", {})
        role = role_hint or "customer"
        try:
            user_info = client.get_user(AccessToken=result.get("AccessToken", ""))
            attrs = {a["Name"]: a["Value"] for a in user_info.get("UserAttributes", [])}
            role = attrs.get("custom:role") or role
        except ClientError:
            pass
        return {
            "accessToken": result.get("AccessToken"),
            "idToken": result.get("IdToken"),
            "refreshToken": result.get("RefreshToken"),
            "expiresIn": result.get("ExpiresIn"),
            "email": email,
            "role": role,
            "mode": "cognito",
        }
    except ClientError as exc:
        raise ValueError(exc.response["Error"].get("Message", "Sign in failed.")) from exc


def _public_entity(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("entity_id"),
        "type": item.get("entity_type"),
        "createdAt": item.get("created_at"),
        "updatedAt": item.get("updated_at"),
        **{k: v for k, v in item.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id")},
    }


def dispatch_tenant_request(
    tenant_id: str,
    method: str,
    sub_path: str,
    body: Dict[str, Any],
    headers: Dict[str, str],
) -> Tuple[int, Dict[str, Any]]:
    path = sub_path.strip("/")
    segments = [s for s in path.split("/") if s]

    if segments and segments[0] == "health":
        return 200, {"status": "ok", "tenantId": tenant_id, "timestamp": _now_iso()}

    if not segments and method == "GET":
        return 200, get_config(tenant_id)

    public_read = segments and segments[0] in ("config", "services", "health") and method == "GET"
    public_auth = segments and segments[0] == "auth" and len(segments) > 1 and segments[1] in ("signup", "signin") and method == "POST"
    if not public_read and not public_auth:
        tenant, error = _validate_tenant_access(tenant_id, headers)
        if error:
            return 401, {"error": error}
    else:
        tenant = get_tenant(tenant_id)
        if not tenant:
            return 404, {"error": "Tenant not found."}

    resource = segments[0] if segments else ""
    allowed, gate_error = check_route_access(tenant or {}, resource)
    if not allowed:
        return 403, {"error": gate_error, "upgradeRequired": True}

    try:
        if resource == "config" and method == "GET":
            return 200, get_config(tenant_id)
        if resource == "services" and method == "GET":
            return 200, {"services": list_services(tenant_id)}
        if resource == "bookings":
            if method == "GET":
                return 200, {"bookings": list_bookings(tenant_id)}
            if method == "POST":
                return 201, create_booking(tenant_id, body)
        if resource == "customers":
            if method == "GET":
                return 200, {"customers": list_customers(tenant_id)}
            if method == "POST":
                return 201, create_customer(tenant_id, body)
        if resource == "analytics" and len(segments) > 1 and segments[1] == "summary" and method == "GET":
            return 200, analytics_summary(tenant_id)
        if resource == "auth" and len(segments) > 1:
            if segments[1] == "signup" and method == "POST":
                return 201, signup(tenant_id, body)
            if segments[1] == "signin" and method == "POST":
                return 200, signin(tenant_id, body)
        if resource == "payments":
            if method == "GET":
                return 200, {"payments": extended_api.list_payments(tenant_id)}
            if method == "POST" and len(segments) > 1 and segments[1] == "verify":
                return 200, extended_api.verify_payment(tenant_id, body)
            if method == "POST":
                return 201, extended_api.create_payment_order(tenant_id, body)
        if resource == "email" and method == "POST":
            return 202, extended_api.send_email(tenant_id, body)
        if resource == "whatsapp" and method == "POST":
            return 202, extended_api.send_whatsapp(tenant_id, body)
        if resource == "inventory":
            if method == "GET":
                return 200, {"inventory": extended_api.list_inventory(tenant_id)}
            if method == "POST":
                return 201, extended_api.upsert_inventory(tenant_id, body)
            if len(segments) > 2 and segments[1] == "adjust" and method == "POST":
                return 200, extended_api.adjust_inventory(tenant_id, segments[2], body)
        if resource == "push":
            if method == "POST" and len(segments) > 1 and segments[1] == "register":
                return 201, extended_api.register_push_device(tenant_id, body)
            if method == "POST":
                return 202, extended_api.send_push(tenant_id, body)
        if resource == "crm":
            if method == "GET" and (len(segments) == 1 or segments[1] == "leads"):
                return 200, {"leads": extended_api.list_crm_leads(tenant_id)}
            if method == "POST" and (len(segments) == 1 or segments[1] == "leads"):
                return 201, extended_api.create_crm_lead(tenant_id, body)
        if resource == "maps" and method == "POST":
            return 200, extended_api.geocode_location(tenant_id, body)
        if resource == "branding":
            if method == "GET":
                return 200, extended_api.get_branding(tenant_id)
            if method == "PUT" or method == "PATCH" or method == "POST":
                return 200, extended_api.update_branding(tenant_id, body)
        if resource == "api-keys":
            if method == "GET":
                return 200, {"apiKeys": extended_api.list_api_keys(tenant_id)}
            if method == "POST":
                return 201, extended_api.create_api_key(tenant_id, body)
        return 404, {"error": f"No route for {method} /{path}"}
    except KeyError as exc:
        return 404, {"error": str(exc)}
    except ValueError as exc:
        return 400, {"error": str(exc)}
