"""Tenant AI assistant — Bedrock-backed when enabled, structured fallback otherwise."""

from __future__ import annotations

import json
import logging
import os
import uuid
from typing import Any, Dict

import boto3
from botocore.exceptions import ClientError

from tenant_runtime.repository import get_tenant, put_entity

logger = logging.getLogger(__name__)

BEDROCK_REGION = os.environ.get("AWS_REGION", "us-east-1")


def _bedrock_enabled() -> bool:
    return os.environ.get("SF2_BEDROCK_ENABLED", "").lower() in ("1", "true", "yes")


def _fallback_answer(question: str, tenant: Dict[str, Any]) -> str:
    vertical = tenant.get("vertical") or "business"
    app_name = tenant.get("appName") or tenant.get("tenant_id") or "your business"
    q = question.lower()
    if "book" in q or "appointment" in q:
        return f"You can book services on the {app_name} website using the Book button on each service card."
    if "pay" in q or "razorpay" in q:
        return "Payments are processed securely via Razorpay at checkout. Contact the business owner for refunds."
    if "hour" in q or "open" in q:
        return "Business hours are shown on the website contact section. Reach out via phone or WhatsApp for urgent requests."
    return (
        f"I'm the {app_name} assistant ({vertical}). "
        f"Ask about bookings, services, payments, or contact options."
    )


def ask(tenant_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    question = (body.get("message") or body.get("question") or "").strip()
    if not question:
        raise ValueError("message is required.")
    tenant = get_tenant(tenant_id) or {}
    answer = _fallback_answer(question, tenant)
    source = "template"

    try:
        # Sonnet 4.6 for tenant AI assistant (fast, conversational)
        from services.bedrock_converse import converse_execution
        prompt = (
            f"You are a helpful assistant for {tenant.get('appName', tenant_id)} "
            f"({tenant.get('vertical', 'business')}). Answer concisely in 2-4 sentences.\n\n"
            f"User: {question}"
        )
        answer = converse_execution(prompt, max_tokens=400, temperature=0.5)
        source = "bedrock_sonnet_4_6"
    except Exception as exc:
        logger.warning("Bedrock assistant fallback: %s", exc)

    msg_id = f"ai_{uuid.uuid4().hex[:10]}"
    put_entity(
        tenant_id,
        "AI_MESSAGE",
        {"messageId": msg_id, "question": question[:2000], "answer": answer[:4000], "source": source},
        entity_id=msg_id,
    )
    return {"messageId": msg_id, "answer": answer, "source": source}
