"""Cognito OAuth / JWT helpers — avoid GetUser when access tokens lack admin scope."""

from __future__ import annotations

import base64
import json
import logging
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.cognito_oauth_service import cognito_domain_prefix, hosted_ui_base, normalize_cognito_domain

logger = logging.getLogger(__name__)


def decode_jwt_payload(token: str) -> Dict[str, Any]:
    if not token or token.count(".") < 2:
        return {}
    segment = token.split(".")[1]
    padded = segment + "=" * ((4 - len(segment) % 4) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(padded))
    except Exception:
        return {}


def fetch_oauth_userinfo(access_token: str, domain: str) -> Dict[str, Any]:
    base = hosted_ui_base(normalize_cognito_domain(domain) or domain)
    if not base or not access_token:
        return {}
    request = urllib.request.Request(
        f"{base}/oauth2/userInfo",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        logger.warning("Cognito userInfo failed: %s", exc.read()[:300])
    except Exception as exc:
        logger.warning("Cognito userInfo failed: %s", exc)
    return {}


def resolve_user_from_cognito_tokens(
    *,
    access_token: str,
    id_token: str = "",
    region: str = "us-east-1",
    domain: str = "",
) -> Dict[str, Any]:
    """
    Resolve email, name, role, sub from Cognito tokens.
    OAuth access tokens often cannot call GetUser (missing aws.cognito.signin.user.admin).
    """
    domain = normalize_cognito_domain(domain) or cognito_domain_prefix() or domain
    claims = decode_jwt_payload(id_token) if id_token else {}
    if not claims.get("email"):
        claims = fetch_oauth_userinfo(access_token, domain)
    if not claims.get("email") and access_token:
        try:
            client = boto3.client("cognito-idp", region_name=region)
            user_info = client.get_user(AccessToken=access_token)
            attrs = {a["Name"]: a["Value"] for a in user_info.get("UserAttributes", [])}
            claims = {**claims, **attrs, "sub": user_info.get("Username") or claims.get("sub")}
        except ClientError as exc:
            logger.debug("GetUser fallback skipped: %s", exc.response["Error"].get("Code"))

    email = (claims.get("email") or "").lower()
    name = claims.get("name") or (email.split("@")[0] if email else "User")
    role = claims.get("custom:role") or claims.get("role") or "customer"
    user_sub = claims.get("sub") or email
    return {"email": email, "name": name, "role": role, "userSub": user_sub, "claims": claims}
