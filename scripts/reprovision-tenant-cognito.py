#!/usr/bin/env python3
"""Re-sync seeded users to Cognito (confirm email, permanent passwords) for live tenants."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))


def _bootstrap_env() -> None:
    cfg_path = ROOT / "config" / "aws-production.json"
    if not cfg_path.exists():
        return
    data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    cognito = data.get("cognito") or {}
    os.environ.setdefault("COGNITO_USER_POOL_ID", str(cognito.get("userPoolId") or ""))
    os.environ.setdefault("COGNITO_APP_CLIENT_ID", str(cognito.get("appClientId") or ""))
    os.environ.setdefault("AWS_REGION", str(data.get("region") or "us-east-1"))


def _scan_live(table_name: str) -> List[Dict[str, Any]]:
    import boto3

    table = boto3.resource("dynamodb").Table(table_name)
    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {}
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items") or [])
        key = resp.get("LastEvaluatedKey")
        if not key:
            break
        kwargs["ExclusiveStartKey"] = key
    return [i for i in items if (i.get("status") or "").lower() == "live"]


def _backfill_staff_if_empty(tenant_id: str, vertical: str) -> int:
    from tenant_runtime.repository import list_entities, put_entity
    from tenant_runtime.seed_data import BEAUTY_STAFF, FITNESS_STAFF

    if list_entities(tenant_id, "STAFF", limit=1):
        return 0
    key = (vertical or "").lower()
    rows = []
    if key in ("beauty", "salon", "spa"):
        rows = BEAUTY_STAFF
    elif key in ("fitness", "gym", "health"):
        rows = FITNESS_STAFF
    for row in rows:
        put_entity(tenant_id, "STAFF", row["data"], entity_id=row["entity_id"])
    return len(rows)


def reprovision_one(tenant_id: str, vertical: str, app_name: str, plan_id: str) -> Dict[str, Any]:
    from tenant_runtime.cognito_provisioner import ensure_cognito_users_for_app
    from tenant_runtime.seed_data import seeds_for_vertical
    from services.provisioned_access import (
        apply_owner_email_to_seeds,
        build_provisioned_access,
        get_provisioned_access,
        persist_provisioned_access,
    )
    from tenant_runtime.repository import get_tenant

    tenant = get_tenant(tenant_id) or {}
    owner = (tenant.get("owner_email") or "").strip().lower()
    seeds = seeds_for_vertical(vertical, app_name, owner_email=owner)
    if owner:
        seeds = apply_owner_email_to_seeds(seeds, owner)
    cognito = ensure_cognito_users_for_app(
        tenant_id,
        vertical,
        app_name,
        owner_email=owner,
        plan_id=plan_id,
    )
    api_url = tenant.get("api_url") or ""
    access = build_provisioned_access(
        seeds,
        app_name=app_name,
        vertical=vertical,
        owner_email=owner,
        api_url=api_url,
    )
    persist_provisioned_access(tenant_id, access)
    staff_seeded = _backfill_staff_if_empty(tenant_id, vertical)
    return {
        "tenantId": tenant_id,
        "vertical": vertical,
        "cognito": cognito,
        "staffSeeded": staff_seeded,
        "provisionedAccess": bool(get_provisioned_access(tenant_id)),
    }


def main() -> int:
    _bootstrap_env()
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", action="append", default=[])
    parser.add_argument("--all-live", action="store_true")
    parser.add_argument("--table", default="")
    args = parser.parse_args()

    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    table_name = args.table or (cfg.get("dynamodb") or {}).get("tenantsTable") or "zappora-tenants"

    targets: List[Dict[str, Any]] = []
    if args.all_live:
        targets = _scan_live(table_name)
        if args.tenant_id:
            allow = {t.strip() for t in args.tenant_id}
            targets = [t for t in targets if t.get("tenant_id") in allow]
    else:
        if not args.tenant_id:
            parser.error("Provide --tenant-id or --all-live")
        for tid in args.tenant_id:
            import boto3

            item = (
                boto3.resource("dynamodb")
                .Table(table_name)
                .get_item(Key={"tenant_id": tid.strip()})
                .get("Item")
                or {"tenant_id": tid.strip()}
            )
            targets.append(item)

    results = []
    for item in sorted(targets, key=lambda x: x.get("tenant_id") or ""):
        tid = item.get("tenant_id") or ""
        vertical = item.get("vertical") or "beauty"
        app_name = item.get("app_name") or item.get("appName") or "App"
        plan_id = (item.get("plan_id") or "launch").lower()
        try:
            results.append(reprovision_one(tid, vertical, app_name, plan_id))
        except Exception as exc:
            results.append({"tenantId": tid, "error": str(exc)})

    print(json.dumps({"results": results}, indent=2))
    return 0 if not any(r.get("error") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
