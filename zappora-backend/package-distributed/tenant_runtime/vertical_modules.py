"""Vertical-specific production APIs — cart, KOT, dispatch, enrollments, healthcare consent."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from tenant_runtime.repository import list_entities, put_entity


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _public(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": item.get("entity_id"),
        "type": item.get("entity_type"),
        **{k: v for k, v in item.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id", "passwordHash")},
    }


# --- Retail: Cart & Checkout ---

def get_cart(tenant_id: str, customer_id: str = "guest") -> Dict[str, Any]:
    items = list_entities(tenant_id, "CART_ITEM", limit=200)
    cart = [i for i in items if (i.get("customerId") or "guest") == customer_id]
    total = sum(int(i.get("price", 0)) * int(i.get("qty", 1)) for i in cart)
    return {"items": [_public(i) for i in cart], "total": total, "currency": "INR", "customerId": customer_id}


def add_to_cart(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    sku = body.get("sku") or body.get("productId") or f"prod_{uuid.uuid4().hex[:6]}"
    customer_id = body.get("customerId") or "guest"
    item_id = f"cart_{customer_id}_{sku}"
    qty = int(body.get("qty") or body.get("quantity") or 1)
    item = put_entity(
        tenant_id,
        "CART_ITEM",
        {
            "sku": sku,
            "name": body.get("name", sku),
            "price": int(body.get("price") or 0),
            "qty": qty,
            "customerId": customer_id,
        },
        entity_id=item_id,
    )
    return get_cart(tenant_id, customer_id)


def checkout_cart(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    customer_id = body.get("customerId") or "guest"
    customer_email = body.get("customerEmail") or customer_id
    cart = get_cart(tenant_id, customer_id)
    order_id = f"ord_{uuid.uuid4().hex[:10]}"
    put_entity(
        tenant_id,
        "ORDER",
        {
            "orderId": order_id,
            "type": "retail",
            "items": cart["items"],
            "total": cart["total"],
            "status": "confirmed",
            "customerId": customer_id,
            "customerEmail": customer_email,
        },
        entity_id=order_id,
    )
    return {"orderId": order_id, "status": "confirmed", "total": cart["total"], "placedAt": _now_iso()}


# --- Food: Orders & Kitchen (KOT) ---

def list_orders(
    tenant_id: str,
    status: Optional[str] = None,
    *,
    customer_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    items = list_entities(tenant_id, "ORDER", limit=500)
    if status:
        items = [i for i in items if (i.get("status") or "").lower() == status.lower()]
    if customer_id:
        needle = customer_id.lower()
        items = [
            i
            for i in items
            if (i.get("customerId") or "").lower() == needle
            or (i.get("customerEmail") or "").lower() == needle
        ]
    return [_public(i) for i in items]


def create_order(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    order_id = f"kot_{uuid.uuid4().hex[:8]}"
    items = body.get("items") or []
    total = sum(int(i.get("price", 0)) * int(i.get("qty", 1)) for i in items)
    item = put_entity(
        tenant_id,
        "ORDER",
        {
            "orderId": order_id,
            "type": "food",
            "table": body.get("table") or body.get("tableNumber", ""),
            "items": items,
            "total": total,
            "status": "pending",
            "kitchenStatus": "queued",
            "notes": body.get("notes", ""),
        },
        entity_id=order_id,
    )
    return _public(item)


def update_kitchen_status(tenant_id: str, order_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    status = body.get("kitchenStatus") or body.get("status") or "preparing"
    items = list_entities(tenant_id, "ORDER", limit=500)
    current = next((i for i in items if i.get("entity_id") == order_id or i.get("orderId") == order_id), None)
    if not current:
        raise KeyError(f"Order {order_id} not found")
    updated = put_entity(
        tenant_id,
        "ORDER",
        {
            **{k: v for k, v in current.items() if k not in ("entity_type", "entity_id", "tenant_id")},
            "kitchenStatus": status,
            "status": body.get("status") or current.get("status", "preparing"),
            "updatedAt": _now_iso(),
        },
        entity_id=order_id,
    )
    return _public(updated)


# --- Education: Enrollments ---

def list_enrollments(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "ENROLLMENT", limit=500)]


def create_enrollment(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    enroll_id = f"enr_{uuid.uuid4().hex[:8]}"
    item = put_entity(
        tenant_id,
        "ENROLLMENT",
        {
            "enrollmentId": enroll_id,
            "courseId": body.get("courseId") or body.get("serviceId", ""),
            "studentName": body.get("studentName") or body.get("name", ""),
            "studentEmail": body.get("email", ""),
            "batch": body.get("batch", "default"),
            "status": "enrolled",
            "feePaid": int(body.get("feePaid") or 0),
        },
        entity_id=enroll_id,
    )
    return _public(item)


# --- Field Services: Dispatch ---

def list_jobs(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "JOB", limit=500)]


def create_job(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    job_id = f"job_{uuid.uuid4().hex[:8]}"
    item = put_entity(
        tenant_id,
        "JOB",
        {
            "jobId": job_id,
            "serviceType": body.get("serviceType") or body.get("service", ""),
            "address": body.get("address", ""),
            "lat": body.get("lat"),
            "lng": body.get("lng"),
            "technicianId": body.get("technicianId", ""),
            "status": "open",
            "scheduledAt": body.get("scheduledAt") or _now_iso(),
        },
        entity_id=job_id,
    )
    return _public(item)


def dispatch_job(tenant_id: str, job_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    items = list_entities(tenant_id, "JOB", limit=500)
    current = next((i for i in items if i.get("entity_id") == job_id or i.get("jobId") == job_id), None)
    if not current:
        raise KeyError(f"Job {job_id} not found")
    updated = put_entity(
        tenant_id,
        "JOB",
        {
            **{k: v for k, v in current.items() if k not in ("entity_type", "entity_id", "tenant_id")},
            "technicianId": body.get("technicianId") or current.get("technicianId", ""),
            "status": body.get("status") or "dispatched",
            "dispatchedAt": _now_iso(),
            "etaMinutes": body.get("etaMinutes"),
        },
        entity_id=job_id,
    )
    return _public(updated)


# --- Healthcare: Patient consent ---

def record_patient_consent(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if not body.get("consentGiven"):
        raise ValueError("consentGiven must be true to record healthcare consent.")
    consent_id = f"consent_{uuid.uuid4().hex[:8]}"
    item = put_entity(
        tenant_id,
        "PATIENT_CONSENT",
        {
            "consentId": consent_id,
            "patientName": body.get("patientName") or body.get("name", ""),
            "purpose": body.get("purpose", "treatment"),
            "consentGiven": True,
            "consentVersion": body.get("consentVersion", "1.0"),
            "recordedAt": _now_iso(),
        },
        entity_id=consent_id,
    )
    return _public(item)


def list_patient_consents(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "PATIENT_CONSENT", limit=200)]


def withdraw_patient_consent(tenant_id: str, consent_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    items = list_entities(tenant_id, "PATIENT_CONSENT", limit=200)
    current = next((i for i in items if i.get("entity_id") == consent_id or i.get("consentId") == consent_id), None)
    if not current:
        raise KeyError(f"Consent {consent_id} not found")
    updated = put_entity(
        tenant_id,
        "PATIENT_CONSENT",
        {
            **{k: v for k, v in current.items() if k not in ("entity_type", "entity_id", "tenant_id")},
            "consentGiven": False,
            "withdrawnAt": _now_iso(),
            "withdrawReason": body.get("reason", "patient_request"),
        },
        entity_id=consent_id,
    )
    return _public(updated)


# --- Healthcare: EMR-adjacent patient chart ---

def list_patients(tenant_id: str) -> List[Dict[str, Any]]:
    return [_public(i) for i in list_entities(tenant_id, "PATIENT", limit=500)]


def create_patient(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    patient_id = f"pat_{uuid.uuid4().hex[:8]}"
    item = put_entity(
        tenant_id,
        "PATIENT",
        {
            "patientId": patient_id,
            "name": body.get("name") or body.get("patientName", ""),
            "dateOfBirth": body.get("dateOfBirth") or body.get("dob", ""),
            "gender": body.get("gender", ""),
            "phone": body.get("phone", ""),
            "email": body.get("email", ""),
            "mrn": body.get("mrn") or f"MRN-{patient_id[-6:].upper()}",
            "allergies": body.get("allergies") or [],
            "status": "active",
            "phiClassification": "restricted",
        },
        entity_id=patient_id,
    )
    return _public(item)


def list_encounters(tenant_id: str, patient_id: Optional[str] = None) -> List[Dict[str, Any]]:
    items = list_entities(tenant_id, "ENCOUNTER", limit=500)
    if patient_id:
        items = [i for i in items if i.get("patientId") == patient_id]
    return [_public(i) for i in items]


def create_encounter(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    if not body.get("patientId"):
        raise ValueError("patientId is required for clinical encounter.")
    encounter_id = f"enc_{uuid.uuid4().hex[:8]}"
    item = put_entity(
        tenant_id,
        "ENCOUNTER",
        {
            "encounterId": encounter_id,
            "patientId": body.get("patientId"),
            "encounterType": body.get("encounterType") or body.get("type", "consultation"),
            "chiefComplaint": body.get("chiefComplaint") or body.get("complaint", ""),
            "diagnosis": body.get("diagnosis", ""),
            "vitals": body.get("vitals") or {},
            "clinicalNotes": body.get("clinicalNotes") or body.get("notes", ""),
            "providerId": body.get("providerId") or body.get("provider", ""),
            "status": body.get("status", "completed"),
            "phiClassification": "restricted",
            "recordedAt": _now_iso(),
        },
        entity_id=encounter_id,
    )
    return _public(item)


def anonymize_phi_for_user(tenant_id: str, user_email: str) -> int:
    """Anonymize PHI entities linked to a user email — account deletion compliance."""
    count = 0
    for entity_type in ("PATIENT", "PATIENT_CONSENT", "ENCOUNTER"):
        for item in list_entities(tenant_id, entity_type, limit=500):
            email = (item.get("email") or item.get("patientEmail") or "").lower()
            if email and email == user_email.lower():
                eid = item.get("entity_id")
                put_entity(
                    tenant_id,
                    entity_type,
                    {
                        **{k: v for k, v in item.items() if k not in ("entity_type", "entity_id", "tenant_id")},
                        "name": "Anonymized",
                        "patientName": "Anonymized",
                        "email": f"anon_{eid}@removed.local",
                        "phone": "",
                        "clinicalNotes": "",
                        "diagnosis": "",
                        "chiefComplaint": "",
                        "anonymizedAt": _now_iso(),
                        "status": "anonymized",
                    },
                    entity_id=eid,
                )
                count += 1
    return count
