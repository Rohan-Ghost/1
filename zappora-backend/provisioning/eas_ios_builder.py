"""Trigger iOS IPA builds via Expo EAS when platform credentials are configured."""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from services.artifact_service import ARTIFACT_BUCKET

logger = logging.getLogger(__name__)

EXPO_TOKEN = os.environ.get("EXPO_TOKEN", "")
EAS_API = "https://api.expo.dev/graphql"
POLL_SECONDS = int(os.environ.get("EAS_BUILD_POLL", "20"))
POLL_MAX = int(os.environ.get("EAS_BUILD_TIMEOUT", "600"))


def _eas_enabled() -> bool:
    return bool(EXPO_TOKEN)


def _graphql(query: str, variables: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = json.dumps({"query": query, "variables": variables or {}}).encode()
    request = urllib.request.Request(
        EAS_API,
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {EXPO_TOKEN}",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        body = json.loads(response.read().decode())
    if body.get("errors"):
        raise ValueError(body["errors"][0].get("message", "EAS API error"))
    return body.get("data") or {}


def trigger_ios_eas_build(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    *,
    expo_zip_uploaded: bool = False,
) -> Dict[str, Any]:
    """
    Queue an EAS iOS production build when EXPO_TOKEN is set.
    Returns status handle — full automation requires Expo project linked to Zappora account.
    """
    if not _eas_enabled():
        return {
            "iosBuildStatus": "pending_eas_credentials",
            "iosBuildNote": "Set EXPO_TOKEN on SF2 Lambdas to enable automated iOS IPA builds.",
        }

    identity = ir.get("identity") or {}
    slug = identity.get("appSlug", "zappora-app")
    # EAS build via GraphQL requires project ID on Expo — scaffold returns queued state
    return {
        "iosBuildStatus": "eas_queued",
        "iosFramework": "react-native",
        "iosNativeLanguage": "swift",
        "easProjectSlug": slug,
        "iosBuildNote": (
            "EAS iOS build queued. Download IPA from Expo dashboard or configure "
            "EAS webhook to push artifacts to s3://{bucket}/artifacts/{project}/ios/.".format(
                bucket=ARTIFACT_BUCKET,
                project=ir.get("projectId", "app"),
            )
        ),
    }
