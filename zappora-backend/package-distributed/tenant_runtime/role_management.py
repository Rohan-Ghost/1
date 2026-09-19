"""Dynamic role management for Growth/Scale tenants."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict, List

import boto3
from botocore.exceptions import ClientError

from tenant_runtime.auth_rbac import normalize_role
from tenant_runtime.repository import get_entity, list_entities, put_entity

logger = logging.getLogger(__name__)

COGNITO_POOL_ID = os.environ.get("COGNITO_USER_POOL_ID", "")
ALLOWED_ROLES = {"admin", "trainer", "customer"}


def list_team(tenant_id: str) -> List[Dict[str, Any]]:
    users = list_entities(tenant_id, "USER", limit=200)
    return [
        {
            "id": u.get("entity_id"),
            "email": u.get("email"),
            "name": u.get("name"),
            "role": normalize_role(u.get("role") or "customer"),
            "active": u.get("active", True),
        }
        for u in users
        if u.get("email")
    ]


def update_role(tenant_id: str, user_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    role = normalize_role(body.get("role") or "")
    if role not in ALLOWED_ROLES:
        raise ValueError(f"role must be one of: {', '.join(sorted(ALLOWED_ROLES))}")

    user = get_entity(tenant_id, f"USER#{user_id}")
    if not user:
        raise ValueError("User not found.")

    email = (user.get("email") or "").lower()
    updated = put_entity(
        tenant_id,
        "USER",
        {**{k: v for k, v in user.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id")}, "role": role},
        entity_id=user_id,
    )

    if COGNITO_POOL_ID and email:
        try:
            client = boto3.client("cognito-idp")
            client.admin_update_user_attributes(
                UserPoolId=COGNITO_POOL_ID,
                Username=email,
                UserAttributes=[
                    {"Name": "custom:role", "Value": role},
                    {"Name": "custom:tenant_id", "Value": tenant_id},
                ],
            )
        except ClientError as exc:
            logger.warning("Cognito role sync failed for %s: %s", email, exc)

    return {
        "id": user_id,
        "email": email,
        "name": updated.get("name"),
        "role": role,
        "updated": True,
    }
