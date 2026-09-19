"""
Bedrock agent invocation with AWS-recommended retry/backoff for 429 and 503.
"""

from __future__ import annotations

import random
import time
from typing import Any, Dict, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

_MAX_ATTEMPTS = 6
_BASE_DELAY_SECONDS = 1.0
_MAX_DELAY_SECONDS = 32.0

_RETRYABLE_CODES = frozenset(
    {
        "ThrottlingException",
        "ServiceUnavailableException",
        "ModelStreamErrorException",
        "ModelTimeoutException",
    }
)
_RETRYABLE_HTTP = frozenset({429, 503})


def _client():
    config = Config(
        retries={
            "mode": "standard",
            "total_max_attempts": _MAX_ATTEMPTS,
        },
        connect_timeout=10,
        read_timeout=300,
    )
    return boto3.client("bedrock-agent-runtime", config=config)


def _is_retryable(exc: ClientError) -> bool:
    error = exc.response.get("Error", {}) or {}
    code = error.get("Code", "")
    if code in _RETRYABLE_CODES:
        return True
    status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
    return status in _RETRYABLE_HTTP


def _backoff_delay(attempt: int) -> float:
    delay = min(_BASE_DELAY_SECONDS * (2 ** attempt), _MAX_DELAY_SECONDS)
    jitter = random.uniform(0, delay * 0.25)
    return delay + jitter


def invoke_agent(
    agent_id: str,
    session_id: str,
    input_text: str,
    *,
    agent_alias_id: str = "TSTALIASID",
) -> str:
    last_error: Optional[Exception] = None

    for attempt in range(_MAX_ATTEMPTS):
        try:
            response = _client().invoke_agent(
                agentId=agent_id,
                agentAliasId=agent_alias_id,
                sessionId=session_id,
                inputText=input_text,
            )
            output = ""
            for event in response["completion"]:
                if "chunk" in event:
                    output += event["chunk"]["bytes"].decode()
            return output
        except ClientError as exc:
            last_error = exc
            if not _is_retryable(exc) or attempt >= _MAX_ATTEMPTS - 1:
                raise
            time.sleep(_backoff_delay(attempt))

    if last_error:
        raise last_error
    raise RuntimeError("Bedrock invoke failed without exception.")
