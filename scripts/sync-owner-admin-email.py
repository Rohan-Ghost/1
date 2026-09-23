"""Align provisioned admin + USER seed with business owner email on live tenants."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))

from services.provisioned_access import (
    _owner_email_from_project,
    apply_owner_email_to_seeds,
    build_provisioned_access,
    get_provisioned_access,
    persist_provisioned_access,
)
from tenant_runtime.repository import get_tenant, list_entities, put_entity, put_tenant
from tenant_runtime.seed_data import seeds_for_vertical


def sync_tenant(tenant_id: str, owner_email: str = "", dry_run: bool = False) -> dict:
    tenant = get_tenant(tenant_id) or {}
    project = {
        "organization": {"email": owner_email or tenant.get("owner_email") or ""},
        "ownerEmail": owner_email or tenant.get("owner_email") or "",
        "businessConfiguration": {"email": owner_email or tenant.get("owner_email") or ""},
    }
    email = _owner_email_from_project(project)
    if not email:
        return {"tenantId": tenant_id, "skipped": True, "reason": "no_owner_email"}
    vertical = tenant.get("vertical") or "beauty"
    app_name = tenant.get("app_name") or "App"
    api_url = tenant.get("api_url") or ""
    if dry_run:
        return {"tenantId": tenant_id, "dryRun": True, "ownerEmail": email}
    for item in list_entities(tenant_id, "USER", limit=20):
        if (item.get("role") or "").lower() in ("admin", "owner"):
            put_entity(
                tenant_id,
                "USER",
                {**{k: v for k, v in item.items() if k not in ("tenant_id", "entity_sk", "entity_type", "entity_id")}, "email": email},
                entity_id=item.get("entity_id"),
            )
            break
    seed_list = apply_owner_email_to_seeds(
        seeds_for_vertical(vertical, app_name, owner_email=email),
        email,
    )
    access = build_provisioned_access(seed_list, app_name=app_name, vertical=vertical, owner_email=email, api_url=api_url)
    persist_provisioned_access(tenant_id, access)
    tenant["owner_email"] = email
    put_tenant(tenant)
    return {"tenantId": tenant_id, "ownerEmail": email, "admin": access.get("admin")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--owner-email", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    print(sync_tenant(args.tenant_id, args.owner_email, dry_run=args.dry_run))


if __name__ == "__main__":
    main()
