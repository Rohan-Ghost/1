#!/usr/bin/env python3
"""Presentation gate for Beauty vertical (TRUEsaLON / tenant_truesalon or --api-url)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))

DEFAULT_LIVE = "https://main.d5ptwhbsnhxov.amplifyapp.com"
DEFAULT_TENANT = "tenant_truesalon"


def _resolve_tenant(tenant_id: str) -> Dict[str, Any]:
    import boto3

    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    table = (cfg.get("dynamodb") or {}).get("tenantsTable") or "zappora-tenants"
    item = boto3.resource("dynamodb").Table(table).get_item(Key={"tenant_id": tenant_id}).get("Item") or {}
    return item


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", default=DEFAULT_TENANT)
    parser.add_argument("--vertical", default="beauty", help="Vertical label for tenant_config (beauty, fitness, food, …)")
    parser.add_argument("--live-url", default="")
    parser.add_argument("--api-url", default="")
    args = parser.parse_args()

    tenant = _resolve_tenant(args.tenant_id) if not args.api_url else {}
    api_url = (args.api_url or tenant.get("api_url") or tenant.get("apiUrl") or "").rstrip("/")
    live_url = (args.live_url or tenant.get("live_url") or tenant.get("liveUrl") or DEFAULT_LIVE).rstrip("/")
    vertical = (
        args.vertical
        or tenant.get("vertical")
        or tenant.get("business_category")
        or "beauty"
    )

    from services.provisioned_access import get_provisioned_access
    from services.web_deploy_service import PRODUCTION_RUNTIME_VERSION
    from sf2.production_e2e_gate import run_production_e2e_gate

    provisioned = get_provisioned_access(args.tenant_id) if args.tenant_id else {}
    plan_id = (tenant.get("plan_id") or tenant.get("planId") or "launch") if tenant else "launch"
    api_key = (tenant.get("api_key") or tenant.get("apiKey") or "") if tenant else ""
    tenant_config = {
        "provisionedAccess": provisioned,
        "vertical": vertical,
        "planId": plan_id,
        "apiKey": api_key,
        "features": tenant.get("features") or [],
        "modules": tenant.get("modules") or {},
    }

    gate = run_production_e2e_gate(api_url=api_url, live_url=live_url, tenant_config=tenant_config)
    report: Dict[str, Any] = {
        "presentationVertical": vertical,
        "tenantId": args.tenant_id,
        "liveUrl": live_url,
        "apiUrl": api_url,
        "expectedRuntime": PRODUCTION_RUNTIME_VERSION,
        "passed": gate.get("passed"),
        "issues": gate.get("issues") or [],
        "warnings": gate.get("warnings") or [],
        "checks": gate.get("checks") or {},
    }
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
