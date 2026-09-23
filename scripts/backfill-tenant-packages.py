"""Seed PACKAGE entities for live tenants that predate catalog v2."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))


def _packages_for_vertical(vertical: str) -> List[Dict[str, Any]]:
    from tenant_runtime.seed_data import VERTICAL_PACKAGES

    key = (vertical or "beauty").lower()
    if key in ("beauty", "salon", "spa"):
        return list(VERTICAL_PACKAGES.get("beauty", []))
    if key in ("fitness", "gym", "health"):
        return list(VERTICAL_PACKAGES.get("fitness", []))
    if key in ("food", "restaurant", "cafe", "f&b", "fnb"):
        return list(VERTICAL_PACKAGES.get("food", []))
    if key in ("retail", "shop", "store", "ecommerce"):
        return list(VERTICAL_PACKAGES.get("retail", []))
    if key in ("education", "edtech", "coaching", "academy"):
        return list(VERTICAL_PACKAGES.get("education", []))
    if key in ("field", "field_services", "hvac", "plumbing"):
        return list(VERTICAL_PACKAGES.get("field", []))
    if key in ("real_estate", "realestate", "property"):
        return list(VERTICAL_PACKAGES.get("real_estate", []))
    if key in ("business", "services", "b2b", "consulting", "allowed"):
        return list(VERTICAL_PACKAGES.get("business", []))
    return list(VERTICAL_PACKAGES.get(key, []))


def backfill_tenant(tenant_id: str, vertical: str, app_name: str, dry_run: bool = False) -> dict:
    from tenant_runtime.repository import list_entities, put_entity

    existing = list_entities(tenant_id, "PACKAGE", limit=10)
    if existing:
        return {"tenantId": tenant_id, "skipped": True, "reason": "packages_exist", "count": len(existing)}
    packs = _packages_for_vertical(vertical)
    if not packs:
        return {"tenantId": tenant_id, "skipped": True, "reason": "unsupported_vertical", "vertical": vertical}
    if dry_run:
        return {"tenantId": tenant_id, "dryRun": True, "wouldSeed": len(packs), "vertical": vertical}
    for row in packs:
        put_entity(tenant_id, "PACKAGE", row["data"], entity_id=row["entity_id"])
    return {"tenantId": tenant_id, "seeded": len(packs), "vertical": vertical}


def _scan_live_tenants(table_name: str) -> List[Dict[str, Any]]:
    import boto3

    table = boto3.resource("dynamodb").Table(table_name)
    items: List[Dict[str, Any]] = []
    scan_kwargs: Dict[str, Any] = {}
    while True:
        response = table.scan(**scan_kwargs)
        items.extend(response.get("Items") or [])
        token = response.get("LastEvaluatedKey")
        if not token:
            break
        scan_kwargs["ExclusiveStartKey"] = token
    return [i for i in items if (i.get("status") or "").lower() == "live"]


def _vertical_from_tenant(item: Dict[str, Any]) -> str:
    return (
        item.get("vertical")
        or item.get("business_category")
        or (item.get("compliance") or {}).get("vertical")
        or "beauty"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", action="append", default=[], help="Tenant id(s); omit with --all-live")
    parser.add_argument("--vertical", default="", help="Override vertical for single-tenant backfill")
    parser.add_argument("--app-name", default="App")
    parser.add_argument("--all-live", action="store_true", help="Backfill every live tenant in zappora-tenants")
    parser.add_argument("--table", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    results: List[dict] = []
    if args.all_live:
        cfg_path = ROOT / "config" / "aws-production.json"
        prod = json.loads(cfg_path.read_text(encoding="utf-8-sig")) if cfg_path.exists() else {}
        table_name = args.table or (prod.get("dynamodb") or {}).get("tenantsTable") or "zappora-tenants"
        tenants = _scan_live_tenants(table_name)
        if args.tenant_id:
            allow = {t.strip() for t in args.tenant_id if t.strip()}
            tenants = [t for t in tenants if t.get("tenant_id") in allow]
        for item in sorted(tenants, key=lambda x: x.get("tenant_id") or ""):
            tid = item.get("tenant_id") or ""
            vertical = args.vertical or _vertical_from_tenant(item)
            app_name = item.get("app_name") or item.get("appName") or args.app_name
            results.append(backfill_tenant(tid, vertical, app_name, dry_run=args.dry_run))
    else:
        if not args.tenant_id:
            parser.error("Provide --tenant-id or --all-live")
        for tid in args.tenant_id:
            results.append(
                backfill_tenant(tid.strip(), args.vertical or "beauty", args.app_name, dry_run=args.dry_run)
            )

    print(json.dumps({"results": results}, indent=2))
    failed = [r for r in results if r.get("error")]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
