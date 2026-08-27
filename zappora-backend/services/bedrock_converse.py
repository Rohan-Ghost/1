"""Bedrock Runtime Converse API — production HTML/backend/mobile generation."""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Dict, List, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

DEFAULT_MODEL = os.environ.get(
    "BEDROCK_MODEL_ID",
    "global.anthropic.claude-opus-4-6-v1",
)
DEFAULT_REGION = os.environ.get("AWS_REGION", os.environ.get("COGNITO_REGION", "us-east-1"))


def _runtime_client():
    config = Config(
        retries={"mode": "standard", "total_max_attempts": 6},
        connect_timeout=10,
        read_timeout=300,
    )
    return boto3.client("bedrock-runtime", region_name=DEFAULT_REGION, config=config)


def converse(
    prompt: str,
    *,
    system: Optional[str] = None,
    max_tokens: int = 16000,
    temperature: float = 0.45,
    model_id: Optional[str] = None,
) -> str:
    """Invoke Bedrock Converse and return assistant text."""
    messages: List[Dict[str, Any]] = [{"role": "user", "content": [{"text": prompt}]}]
    kwargs: Dict[str, Any] = {
        "modelId": model_id or DEFAULT_MODEL,
        "messages": messages,
        "inferenceConfig": {"maxTokens": max_tokens, "temperature": temperature},
    }
    if system:
        kwargs["system"] = [{"text": system}]

    try:
        response = _runtime_client().converse(**kwargs)
        blocks = response.get("output", {}).get("message", {}).get("content", [])
        text = "".join(block.get("text", "") for block in blocks if "text" in block)
        if not text.strip():
            raise ValueError("Bedrock returned empty response")
        return text
    except ClientError as exc:
        logger.warning("Bedrock converse failed: %s", exc)
        raise


def extract_html(raw: str) -> str:
    """Strip markdown fences and return HTML document."""
    text = (raw or "").strip()
    fence = re.search(r"```(?:html)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    if "<!DOCTYPE" in text.upper():
        start = re.search(r"<!DOCTYPE", text, re.IGNORECASE).start()
        end = text.lower().rfind("</html>")
        if end != -1:
            return text[start : end + len("</html>")]
    if "<html" in text.lower():
        start = text.lower().find("<html")
        end = text.lower().rfind("</html>")
        if end != -1:
            return text[start : end + len("</html>")]
    return text


def extract_json(raw: str) -> Dict[str, Any]:
    """Parse JSON from model output."""
    text = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1:
        text = text[start : end + 1]
    return json.loads(text)


def bedrock_enabled() -> bool:
    return os.environ.get("SF2_BEDROCK_ENABLED", "true").lower() in ("1", "true", "yes")
