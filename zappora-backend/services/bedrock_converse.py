"""
Bedrock Runtime Converse API — production generation using Claude Opus 4.6 + Sonnet 4.6.

Model assignment:
  PLANNING_MODEL  = anthropic.claude-opus-4-6-v1   (business classification, architecture, IR)
  EXECUTION_MODEL = anthropic.claude-sonnet-4-6     (frontend HTML, backend code, mobile, QA)

Override via env vars:
  BEDROCK_PLANNING_MODEL_ID
  BEDROCK_EXECUTION_MODEL_ID
  BEDROCK_REGION
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, List, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

logger = logging.getLogger(__name__)

# ── Model IDs ────────────────────────────────────────────────────────────────
PLANNING_MODEL = os.environ.get(
    'BEDROCK_PLANNING_MODEL_ID',
    'us.anthropic.claude-opus-4-6-v1',
)
EXECUTION_MODEL = os.environ.get(
    'BEDROCK_EXECUTION_MODEL_ID',
    'us.anthropic.claude-sonnet-4-6',
)
# Legacy single-model env var — maps to execution model for backward compat
_LEGACY_MODEL = os.environ.get('BEDROCK_MODEL_ID')
if _LEGACY_MODEL:
    EXECUTION_MODEL = _LEGACY_MODEL

BEDROCK_REGION = os.environ.get(
    'BEDROCK_REGION',
    os.environ.get('AWS_REGION', os.environ.get('COGNITO_REGION', 'us-east-1')),
)


def _client():
    config = Config(
        retries={'mode': 'standard', 'total_max_attempts': 6},
        connect_timeout=10,
        read_timeout=300,
    )
    return boto3.client('bedrock-runtime', region_name=BEDROCK_REGION, config=config)


def converse(
    prompt: str,
    *,
    system: Optional[str] = None,
    max_tokens: int = 16000,
    temperature: float = 0.4,
    model_id: Optional[str] = None,
    use_planning_model: bool = False,
) -> str:
    """
    Invoke Bedrock Converse and return assistant text.

    Args:
        prompt: User message.
        system: System prompt (optional).
        max_tokens: Max output tokens.
        temperature: Sampling temperature.
        model_id: Explicit model override.
        use_planning_model: If True, use Opus 4.6 (planning). Default: Sonnet 4.6 (execution).
    """
    if model_id is None:
        model_id = PLANNING_MODEL if use_planning_model else EXECUTION_MODEL

    messages: List[Dict[str, Any]] = [
        {'role': 'user', 'content': [{'text': prompt}]}
    ]
    kwargs: Dict[str, Any] = {
        'modelId': model_id,
        'messages': messages,
        'inferenceConfig': {'maxTokens': max_tokens, 'temperature': temperature},
    }
    if system:
        kwargs['system'] = [{'text': system}]

    logger.info('Bedrock Converse: model=%s max_tokens=%d', model_id, max_tokens)

    try:
        response = _client().converse(**kwargs)
        blocks = response.get('output', {}).get('message', {}).get('content', [])
        text = ''.join(block.get('text', '') for block in blocks if 'text' in block)
        if not text.strip():
            raise ValueError('Bedrock returned empty response')
        return text
    except ClientError as exc:
        logger.warning('Bedrock converse failed: %s', exc)
        raise


def converse_planning(
    prompt: str,
    *,
    system: Optional[str] = None,
    max_tokens: int = 8000,
    temperature: float = 0.3,
) -> str:
    """
    Use Claude Opus 4.6 for planning tasks:
    business classification, architecture design, IR generation,
    compliance analysis, vertical detection.
    """
    return converse(
        prompt,
        system=system,
        max_tokens=max_tokens,
        temperature=temperature,
        use_planning_model=True,
    )


def converse_execution(
    prompt: str,
    *,
    system: Optional[str] = None,
    max_tokens: int = 16000,
    temperature: float = 0.45,
) -> str:
    """
    Use Claude Sonnet 4.6 for execution tasks:
    HTML generation, backend code, mobile components,
    QA validation, response synthesis.
    """
    return converse(
        prompt,
        system=system,
        max_tokens=max_tokens,
        temperature=temperature,
        use_planning_model=False,
    )


def extract_html(raw: str) -> str:
    """Strip markdown fences and return clean HTML document."""
    text = (raw or '').strip()
    fence = re.search(r'```(?:html)?\s*([\s\S]*?)```', text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    if '<!DOCTYPE' in text.upper():
        start = re.search(r'<!DOCTYPE', text, re.IGNORECASE).start()
        end = text.lower().rfind('</html>')
        if end != -1:
            return text[start: end + len('</html>')]
    if '<html' in text.lower():
        start = text.lower().find('<html')
        end = text.lower().rfind('</html>')
        if end != -1:
            return text[start: end + len('</html>')]
    return text


def extract_json(raw: str) -> str:
    """Extract JSON block from model output."""
    text = (raw or '').strip()
    fence = re.search(r'```(?:json)?\s*([\s\S]*?)```', text, re.IGNORECASE)
    if fence:
        return fence.group(1).strip()
    brace = re.search(r'\{[\s\S]+\}', text)
    if brace:
        return brace.group(0)
    return text


def bedrock_enabled() -> bool:
    """
    Backward-compatibility helper.
    Always True — Bedrock Converse is always available when env vars are set.
    Returns False only if BEDROCK_REGION or model IDs are explicitly unset.
    """
    return bool(EXECUTION_MODEL and BEDROCK_REGION)
