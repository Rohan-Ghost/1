"""Business Associate Agreement (BAA) workflow — HIPAA-ready, not HIPAA-certified."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from tenant_runtime.repository import get_entity, list_entities, put_entity

BAA_VERSION = "2026-09-13"
BAA_TEMPLATE_ID = "zappora-hipaa-baa-v1"

BAA_REQUIRED_COUNTERPARTIES = [
    {"id": "aws", "name": "Amazon Web Services", "note": "AWS BAA via AWS Artifact (customer action)"},
    {"id": "zappora", "name": "Zappora Platform", "note": "Accepted via tenant API"},
]

BAA_SUMMARY = (
    "Zappora acts as a Business Associate for covered entities using Scale healthcare features. "
    "This agreement governs PHI handling, minimum necessary access, audit logging, and breach notification. "
    "Full HIPAA compliance requires customer AWS BAA, legal counsel review, and operational controls."
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_baa_status(tenant_id: str) -> Dict[str, Any]:
    record = get_entity(tenant_id, f"BAA#{BAA_TEMPLATE_ID}")
    counterparty_records = list_entities(tenant_id, "BAA_COUNTERPARTY", limit=20)
    accepted = bool(record and record.get("accepted"))
    return {
        "baaVersion": BAA_VERSION,
        "templateId": BAA_TEMPLATE_ID,
        "accepted": accepted,
        "acceptedAt": record.get("acceptedAt") if record else None,
        "acceptedBy": record.get("acceptedBy") if record else None,
        "summary": BAA_SUMMARY,
        "requiredCounterparties": BAA_REQUIRED_COUNTERPARTIES,
        "counterpartyStatus": [
            {
                "id": c.get("counterpartyId"),
                "name": c.get("name"),
                "status": c.get("status", "pending"),
                "updatedAt": c.get("updatedAt"),
            }
            for c in counterparty_records
        ],
        "hipaaCertified": False,
        "hipaaReady": accepted,
        "disclaimer": "HIPAA-ready controls only. Third-party HIPAA certification requires legal audit.",
    }


def accept_baa(tenant_id: str, body: Dict[str, Any], actor: str = "admin") -> Dict[str, Any]:
    if not body.get("accept"):
        raise ValueError("accept=true is required to sign BAA.")
    signer = body.get("signerName") or body.get("signer") or actor
    signer_title = body.get("signerTitle") or "Authorized Representative"
    org = body.get("organizationName") or body.get("organization") or tenant_id
    record = put_entity(
        tenant_id,
        "BAA",
        {
            "templateId": BAA_TEMPLATE_ID,
            "baaVersion": BAA_VERSION,
            "accepted": True,
            "acceptedAt": _now_iso(),
            "acceptedBy": signer,
            "signerTitle": signer_title,
            "organizationName": org,
            "actorEmail": actor,
        },
        entity_id=BAA_TEMPLATE_ID,
    )
    put_entity(
        tenant_id,
        "BAA_COUNTERPARTY",
        {
            "counterpartyId": "zappora",
            "name": "Zappora Platform",
            "status": "accepted",
            "updatedAt": _now_iso(),
            "signer": signer,
        },
        entity_id="zappora",
    )
    return {
        "status": "accepted",
        "baaVersion": BAA_VERSION,
        "acceptedAt": record.get("acceptedAt"),
        "acceptedBy": signer,
        "hipaaReady": True,
        "hipaaCertified": False,
    }


def update_counterparty_status(
    tenant_id: str,
    counterparty_id: str,
    status: str,
    *,
    reference: Optional[str] = None,
) -> Dict[str, Any]:
    allowed = {"pending", "accepted", "not_applicable"}
    if status not in allowed:
        raise ValueError(f"status must be one of {sorted(allowed)}")
    name = next((c["name"] for c in BAA_REQUIRED_COUNTERPARTIES if c["id"] == counterparty_id), counterparty_id)
    item = put_entity(
        tenant_id,
        "BAA_COUNTERPARTY",
        {
            "counterpartyId": counterparty_id,
            "name": name,
            "status": status,
            "reference": reference or "",
            "updatedAt": _now_iso(),
        },
        entity_id=counterparty_id,
    )
    return {"counterpartyId": counterparty_id, "status": status, "updatedAt": item.get("updatedAt")}
