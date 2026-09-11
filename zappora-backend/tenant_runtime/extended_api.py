"""Plan-tier extended tenant APIs — payments, CRM, inventory, messaging, push."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from tenant_runtime.integrations import email_service, location_service, razorpay_client, whatsapp_service
from tenant_runtime.repository import get_entity, list_entities, put_entity

logger = logging.getLogger(__name__)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _public(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("entity_id"),
        "type": item.get("entity_type"),
        "createdAt": item.get("created_at"),
        "updatedAt": item.get("updated_at"),
        **{k: v for k, v in item.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id")},
    }


def create_payment_order(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    amount = int(body.get("amount") or body.get("amountPaise") or 0)
    if amount <= 0:
        raise ValueError("amount is required in paise.")
    currency = body.get("currency", "INR")
    notes = body.get("notes") or {}
    if isinstance(notes, dict):
        notes = {**notes, "tenantId": tenant_id}
    receipt = body.get("receipt") or razorpay_client.build_receipt(tenant_id)

    order = razorpay_client.create_order(
        amount_paise=amount,
        currency=currency,
        receipt=receipt,
        notes=notes,
    )
    order_id = order["orderId"]
    record = put_entity(
        tenant_id,
        "PAYMENT_ORDER",
        {
            "orderId": order_id,
            "amount": order["amount"],
            "currency": currency,
            "receipt": receipt,
            "status": order.get("status", "created"),
            "provider": "razorpay",
            "customerEmail": body.get("customerEmail", ""),
            "customerPhone": body.get("customerPhone", ""),
            "notes": notes,
        },
        entity_id=order_id,
    )
    return {
        **order,
        "createdAt": record.get("created_at"),
    }


def verify_payment(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    order_id = body.get("orderId") or body.get("razorpay_order_id", "")
    payment_id = body.get("paymentId") or body.get("razorpay_payment_id", "")
    signature = body.get("signature") or body.get("razorpay_signature", "")
    if not order_id or not payment_id:
        raise ValueError("orderId and paymentId are required.")

    verified = razorpay_client.verify_checkout_signature(order_id, payment_id, signature or "")
    if not verified and razorpay_client.is_test_mode() and str(order_id).startswith("order_test_"):
        verified = True
        payment_id = payment_id or f"pay_test_{secrets.token_hex(8)}"
        signature = signature or f"test_sig_{secrets.token_hex(8)}"
    if not verified and os.environ.get("SF2_SKIP_PAYMENT_VERIFY", "").lower() == "true":
        verified = True
    if not verified:
        raise ValueError("Payment signature verification failed.")

    status = "captured" if verified else "failed"
    put_entity(
        tenant_id,
        "PAYMENT",
        {
            "orderId": order_id,
            "paymentId": payment_id,
            "status": status,
            "verified": verified,
            "amount": body.get("amount"),
            "currency": body.get("currency", "INR"),
            "provider": "razorpay",
        },
        entity_id=payment_id,
    )
    existing_order = get_entity(tenant_id, f"PAYMENT_ORDER#{order_id}")
    if existing_order:
        put_entity(
            tenant_id,
            "PAYMENT_ORDER",
            {**{k: v for k, v in existing_order.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id")}, "status": status},
            entity_id=order_id,
        )
    return {"orderId": order_id, "paymentId": payment_id, "status": status, "verified": verified}


def handle_razorpay_webhook(tenant_id: str, raw_body: bytes, signature: str) -> Dict[str, Any]:
    if not razorpay_client.verify_webhook_signature(raw_body, signature):
        raise PermissionError("Invalid Razorpay webhook signature.")
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid webhook JSON.") from exc

    event_type, payment = razorpay_client.parse_webhook_event(payload)
    if event_type != "payment.captured":
        return {"status": "ignored", "event": event_type}

    order_id = payment.get("order_id") or ""
    payment_id = payment.get("id") or ""
    if not order_id or not payment_id:
        raise ValueError("Webhook missing order_id or payment id.")

    put_entity(
        tenant_id,
        "PAYMENT",
        {
            "orderId": order_id,
            "paymentId": payment_id,
            "status": "captured",
            "verified": True,
            "amount": payment.get("amount"),
            "currency": payment.get("currency", "INR"),
            "method": payment.get("method"),
            "provider": "razorpay",
            "source": "webhook",
        },
        entity_id=payment_id,
    )
    return {"status": "captured", "orderId": order_id, "paymentId": payment_id, "event": event_type}


def list_payments(tenant_id: str) -> List[Dict[str, Any]]:
    orders = [_public(i) for i in list_entities(tenant_id, "PAYMENT_ORDER", limit=200)]
    payments = [_public(i) for i in list_entities(tenant_id, "PAYMENT", limit=200)]
    return orders + payments


def send_email(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    to_addr = (body.get("to") or body.get("email") or "").strip()
    subject = body.get("subject") or "Notification"
    message = body.get("body") or body.get("message") or ""
    if not to_addr:
        raise ValueError("to email is required.")

    result = email_service.send_email(to=to_addr, subject=subject, body_text=message)
    msg_id = result.get("messageId") or f"msg_{uuid.uuid4().hex[:12]}"
    put_entity(
        tenant_id,
        "EMAIL",
        {
            "messageId": msg_id,
            "to": to_addr,
            "subject": subject,
            "body": message,
            "status": result.get("status", "sent"),
            "provider": result.get("provider", "ses"),
        },
        entity_id=msg_id,
    )
    return {**result, "queuedAt": _now_iso()}


def send_whatsapp(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    phone = (body.get("to") or body.get("phone") or "").strip()
    message = body.get("template") or body.get("message") or ""
    if not phone:
        raise ValueError("phone is required.")
    if not message:
        raise ValueError("message or template is required.")

    result = whatsapp_service.send_text_message(to=phone, message=message)
    msg_id = result.get("messageId") or f"wa_{uuid.uuid4().hex[:12]}"
    put_entity(
        tenant_id,
        "WHATSAPP",
        {
            "messageId": msg_id,
            "to": phone,
            "template": message[:500],
            "params": body.get("params", {}),
            "status": result.get("status", "sent"),
            "provider": result.get("provider", "whatsapp_cloud_api"),
        },
        entity_id=msg_id,
    )
    return {**result, "queuedAt": _now_iso()}


def list_inventory(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "INVENTORY", limit=500)]


def upsert_inventory(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    sku = body.get("sku") or body.get("id") or f"sku_{secrets.token_hex(4)}"
    qty = int(body.get("quantity") or body.get("qty") or 0)
    item = put_entity(
        tenant_id,
        "INVENTORY",
        {
            "sku": sku,
            "name": body.get("name", sku),
            "quantity": qty,
            "reorderLevel": int(body.get("reorderLevel") or 0),
            "unit": body.get("unit", "unit"),
            "location": body.get("location", "main"),
        },
        entity_id=sku,
    )
    return _public(item)


def adjust_inventory(tenant_id: str, sku: str, body: Dict[str, Any]) -> Dict[str, Any]:
    delta = int(body.get("delta") or body.get("adjustment") or 0)
    items = list_entities(tenant_id, "INVENTORY", limit=500)
    current = next((i for i in items if i.get("entity_id") == sku or i.get("sku") == sku), None)
    base_qty = int((current or {}).get("quantity") or 0)
    return upsert_inventory(
        tenant_id,
        {
            "sku": sku,
            "name": (current or {}).get("name", sku),
            "quantity": base_qty + delta,
            "reorderLevel": (current or {}).get("reorderLevel", 0),
        },
    )


def register_push_device(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    token = body.get("deviceToken") or body.get("token") or ""
    platform = body.get("platform", "android")
    if not token:
        raise ValueError("deviceToken is required.")
    device_id = hashlib.sha256(f"{tenant_id}:{token}".encode()).hexdigest()[:24]
    put_entity(
        tenant_id,
        "PUSH_DEVICE",
        {"deviceToken": token, "platform": platform, "active": True},
        entity_id=device_id,
    )
    return {"deviceId": device_id, "platform": platform, "registeredAt": _now_iso()}


def send_push(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    title = body.get("title") or "Notification"
    message = body.get("body") or body.get("message") or ""
    push_id = f"push_{uuid.uuid4().hex[:10]}"
    put_entity(
        tenant_id,
        "PUSH",
        {"pushId": push_id, "title": title, "body": message, "status": "queued", "target": body.get("target", "all")},
        entity_id=push_id,
    )
    return {"pushId": push_id, "status": "queued", "queuedAt": _now_iso()}


def list_crm_leads(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "LEAD", limit=500)]


def create_crm_lead(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    lead_id = body.get("id") or f"lead_{uuid.uuid4().hex[:10]}"
    item = put_entity(
        tenant_id,
        "LEAD",
        {
            "name": body.get("name", "Lead"),
            "email": body.get("email", ""),
            "phone": body.get("phone", ""),
            "stage": body.get("stage", "new"),
            "source": body.get("source", "app"),
            "value": int(body.get("value") or 0),
        },
        entity_id=lead_id,
    )
    return _public(item)


def geocode_location(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    address = body.get("address") or body.get("query") or ""
    if not address:
        raise ValueError("address is required.")

    from decimal import Decimal

    resolved = location_service.geocode_address(address)
    loc_id = f"loc_{uuid.uuid4().hex[:8]}"
    lat = resolved.get("lat")
    lng = resolved.get("lng")
    location_payload: Dict[str, Any] = {
        "address": resolved.get("address") or address,
        "label": resolved.get("label", address[:80]),
        "provider": resolved.get("provider", "amazon_location"),
        "resolved": resolved.get("resolved", False),
    }
    if lat is not None:
        location_payload["lat"] = Decimal(str(lat))
    if lng is not None:
        location_payload["lng"] = Decimal(str(lng))
    put_entity(tenant_id, "LOCATION", location_payload, entity_id=loc_id)
    return {
        "locationId": loc_id,
        **resolved,
        "resolvedAt": _now_iso(),
    }


def get_branding(tenant_id: str) -> Dict[str, Any]:
    items = list_entities(tenant_id, "BRANDING", limit=1)
    if items:
        return _public(items[0])
    tenant_items = list_entities(tenant_id, "TENANT_META", limit=1)
    if tenant_items:
        return _public(tenant_items[0])
    return {"logoUrl": "", "primaryColor": "#2563eb", "appName": "", "whiteLabel": True}


def update_branding(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    item = put_entity(
        tenant_id,
        "BRANDING",
        {
            "logoUrl": body.get("logoUrl", ""),
            "primaryColor": body.get("primaryColor", "#2563eb"),
            "secondaryColor": body.get("secondaryColor", "#1e40af"),
            "appName": body.get("appName", ""),
            "customDomain": body.get("customDomain", ""),
        },
        entity_id="branding",
    )
    return _public(item)


def list_api_keys(tenant_id: str) -> List[Dict[str, Any]]:
    keys = list_entities(tenant_id, "API_KEY", limit=50)
    return [
        {
            "id": k.get("entity_id"),
            "name": k.get("name", "key"),
            "prefix": (k.get("key_prefix") or "zpk_")[:12],
            "createdAt": k.get("created_at"),
            "active": k.get("active", True),
        }
        for k in keys
    ]


def create_api_key(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    name = body.get("name") or "integration"
    raw = f"zpk_{secrets.token_hex(20)}"
    key_id = f"key_{uuid.uuid4().hex[:10]}"
    put_entity(
        tenant_id,
        "API_KEY",
        {"name": name, "key_prefix": raw[:12], "key_hash": hashlib.sha256(raw.encode()).hexdigest(), "active": True},
        entity_id=key_id,
    )
    return {"id": key_id, "name": name, "apiKey": raw, "createdAt": _now_iso()}


def provider_status() -> Dict[str, bool]:
    """Report which integrations are configured (for quality gate)."""
    return {
        "razorpay": razorpay_client.is_configured(),
        "email": email_service.is_configured(),
        "whatsapp": whatsapp_service.is_configured(),
        "maps": location_service.is_configured(),
    }
