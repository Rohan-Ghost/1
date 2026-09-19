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

BEDROCK_MODEL = os.environ.get("SF2_BEDROCK_MODEL_ID", "anthropic.claude-3-haiku-20240307-v1:0")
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

    if _bedrock_enabled():
        try:
            client = boto3.client("bedrock-runtime", region_name=BEDROCK_REGION)
            prompt = (
                f"You are a helpful assistant for {tenant.get('appName', tenant_id)} "
                f"({tenant.get('vertical', 'business')}). Answer concisely in 2-4 sentences.\n\n"
                f"User: {question}"
            )
            response = client.invoke_model(
                modelId=BEDROCK_MODEL,
                body=json.dumps({
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 400,
                    "messages": [{"role": "user", "content": prompt}],
                }),
                contentType="application/json",
                accept="application/json",
            )
            payload = json.loads(response["body"].read())
            content = payload.get("content") or []
            if content and isinstance(content[0], dict):
                answer = content[0].get("text") or answer
                source = "bedrock"
        except (ClientError, KeyError, json.JSONDecodeError) as exc:
            logger.warning("Bedrock assistant fallback: %s", exc)

    msg_id = f"ai_{uuid.uuid4().hex[:10]}"
    put_entity(
        tenant_id,
        "AI_MESSAGE",
        {"messageId": msg_id, "question": question[:2000], "answer": answer[:4000], "source": source},
        entity_id=msg_id,
    )
    return {"messageId": msg_id, "answer": answer, "source": source}
