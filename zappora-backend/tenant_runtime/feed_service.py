"""Unified activity feed for web + mobile clients (MNC feed-first app pattern)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from tenant_runtime.auth_rbac import normalize_role
from tenant_runtime.repository import get_tenant, list_entities


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sort_key(item: Dict[str, Any]) -> str:
    return str(item.get("timestamp") or item.get("sortAt") or "")


def _vertical_label(vertical: str) -> str:
    key = (vertical or "business").lower().replace(" ", "_")
    labels = {
        "beauty": "Beauty & wellness",
        "fitness": "Fitness",
        "food": "Food & beverage",
        "retail": "Retail",
        "education": "Education",
        "field": "Field services",
        "real_estate": "Real estate",
        "business": "Professional services",
    }
    return labels.get(key, "Your business")


def _welcome_announcement(tenant: Dict[str, Any], vertical: str) -> Dict[str, Any]:
    name = tenant.get("app_name") or tenant.get("appName") or "Your app"
    return {
        "id": "feed-welcome",
        "type": "announcement",
        "title": f"Welcome to {name}",
        "subtitle": _vertical_label(vertical),
        "body": "Book, pay, and track activity from this feed — web portal and native mobile use the same API.",
        "timestamp": _now_iso(),
        "cta": {"label": "Book now", "action": "book"},
    }


def build_activity_feed(
    tenant_id: str,
    *,
    role: str = "",
    actor: str = "",
    vertical: str = "",
    limit: int = 40,
) -> Dict[str, Any]:
    tenant = get_tenant(tenant_id) or {}
    vertical = vertical or tenant.get("vertical") or tenant.get("business_category") or "business"
    normalized = normalize_role(role) if role else ""
    items: List[Dict[str, Any]] = [_welcome_announcement(tenant, vertical)]

    services = list_entities(tenant_id, "SERVICE", limit=12)
    for svc in services:
        data = svc.get("data") or svc
        if data.get("active") is False:
            continue
        items.append(
            {
                "id": f"service-{svc.get('entity_id') or data.get('id') or data.get('name')}",
                "type": "service",
                "title": data.get("name") or "Service",
                "subtitle": "Catalog",
                "body": f"₹{int(data.get('price') or 0)} · {int(data.get('durationMin') or data.get('duration') or 30)} min",
                "timestamp": data.get("updatedAt") or data.get("createdAt") or _now_iso(),
                "cta": {"label": "Book", "action": "book"},
                "meta": {"serviceId": data.get("id") or svc.get("entity_id")},
            }
        )

    packages = list_entities(tenant_id, "PACKAGE", limit=8)
    for pkg in packages:
        data = pkg.get("data") or pkg
        if data.get("active") is False:
            continue
        items.append(
            {
                "id": f"package-{pkg.get('entity_id') or data.get('id')}",
                "type": "package",
                "title": data.get("name") or "Plan",
                "subtitle": "Membership",
                "body": f"₹{int(data.get('price') or 0)}/mo",
                "timestamp": data.get("updatedAt") or _now_iso(),
                "cta": {"label": "View plans", "action": "open", "view": "membership"},
            }
        )

    bookings = list_entities(tenant_id, "BOOKING", limit=80)
    booking_entities = [b.get("data") or b for b in bookings]
    if normalized == "customer" and actor:
        from tenant_runtime.api import _booking_matches_actor

        booking_entities = [b for b in booking_entities if _booking_matches_actor(b, actor)]
    elif normalized == "trainer":
        booking_entities = booking_entities[:12]
    elif normalized in ("admin", "owner"):
        booking_entities = booking_entities[:16]
    else:
        booking_entities = booking_entities[:6]

    for book in booking_entities:
        items.append(
            {
                "id": f"booking-{book.get('id') or book.get('bookingId') or book.get('start')}",
                "type": "booking",
                "title": book.get("serviceName") or "Booking",
                "subtitle": book.get("status") or "scheduled",
                "body": f"{book.get('customer') or 'Guest'} · ₹{int(book.get('amount') or 0)}",
                "timestamp": book.get("start") or book.get("createdAt") or _now_iso(),
                "cta": {"label": "View bookings", "action": "open", "view": "bookings"},
            }
        )

    vkey = (vertical or "").lower()
    if vkey in ("food", "restaurant"):
        for order in list_entities(tenant_id, "ORDER", limit=8):
            data = order.get("data") or order
            items.append(
                {
                    "id": f"order-{order.get('entity_id')}",
                    "type": "order",
                    "title": f"Order {data.get('table') or data.get('orderId') or ''}".strip(),
                    "subtitle": data.get("kitchenStatus") or data.get("status") or "open",
                    "body": f"{len(data.get('items') or [])} items",
                    "timestamp": data.get("createdAt") or _now_iso(),
                    "cta": {"label": "Orders", "action": "open", "view": "orders"},
                }
            )
    if vkey == "field":
        for job in list_entities(tenant_id, "JOB", limit=8):
            data = job.get("data") or job
            items.append(
                {
                    "id": f"job-{job.get('entity_id')}",
                    "type": "job",
                    "title": data.get("serviceType") or "Service job",
                    "subtitle": data.get("status") or "open",
                    "body": data.get("address") or "",
                    "timestamp": data.get("scheduledAt") or _now_iso(),
                    "cta": {"label": "Jobs", "action": "open", "view": "jobs"},
                }
            )

    items.sort(key=_sort_key, reverse=True)
    trimmed = items[: max(1, limit)]
    return {
        "feedVersion": 1,
        "tenantId": tenant_id,
        "vertical": vertical,
        "role": normalized or "public",
        "generatedAt": _now_iso(),
        "items": trimmed,
    }
