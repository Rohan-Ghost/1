"""Normalize web deploy artifacts loaded from S3."""

from __future__ import annotations

from typing import Any, Dict, Tuple


def normalize_web_deploy_artifact(doc: Dict[str, Any] | None) -> Tuple[Dict[str, Any], str]:
    """
    web-deploy.json is persisted as {web_compile, web_deploy, live_url}.
    Return the inner deploy dict and resolved live URL.
    """
    payload = dict(doc or {})
    deploy = payload.get("web_deploy")
    if isinstance(deploy, dict) and deploy:
        inner = deploy
    else:
        inner = payload

    live_url = (
        payload.get("live_url")
        or inner.get("liveUrl")
        or inner.get("websiteUrl")
        or inner.get("url")
        or ""
    )
    return inner, str(live_url).strip()
