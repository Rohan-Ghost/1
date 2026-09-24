#!/usr/bin/env python3
"""Publish Day 2 demo marketing HTML + runtime v17 to CloudFront live paths."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))


def _bootstrap() -> None:
    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    cognito = cfg.get("cognito") or {}
    os.environ.setdefault("COGNITO_USER_POOL_ID", str(cognito.get("userPoolId") or ""))
    os.environ.setdefault("COGNITO_APP_CLIENT_ID", str(cognito.get("appClientId") or ""))
    os.environ.setdefault("AWS_REGION", str(cfg.get("region") or "us-east-1"))


DEMOS: List[Tuple[str, str, str, str]] = [
    ("tenant_zappora_demo_food", "proj_zappora_demo_food", "food", "Spice Route Kitchen"),
    ("tenant_zappora_demo_retail_scale", "proj_zappora_demo_retail_scale", "retail", "Urban Loft Store"),
    ("tenant_zappora_demo_retail_launch", "proj_zappora_demo_retail_launch", "retail", "Quick Shop Retail"),
]


def deploy_one(tenant_id: str, project_id: str, vertical: str, app_name: str) -> Dict[str, Any]:
    import boto3

    from services.artifact_service import PREVIEW_BUCKET, PREVIEW_CLOUDFRONT_DOMAIN
    from services.cognito_oauth_service import sync_tenant_oauth_rbac
    from services.production_vertical_templates import build_vertical_marketing_page
    from services.runtime_config import build_client_runtime_config
    from services.web_deploy_service import inject_production_runtime, post_process_production_html
    from tenant_runtime.repository import get_tenant, put_tenant

    tenant = get_tenant(tenant_id) or {}
    if not tenant.get("api_url"):
        return {"tenantId": tenant_id, "error": "tenant not provisioned — run provision-day2-demo-tenants.py first"}

    category = "Food & Beverage" if vertical == "food" else "Retail"
    branding = {
        "appName": app_name,
        "category": category,
        "vertical": vertical,
        "brandColor": "#ea580c" if vertical == "food" else "#0d9488",
        "city": "Mumbai",
        "email": tenant.get("owner_email") or f"hello@{project_id}.in",
    }
    html = build_vertical_marketing_page(branding)
    live_url = f"https://{PREVIEW_CLOUDFRONT_DOMAIN}/live/{project_id}/index.html"
    tenant_config = {
        "tenantId": tenant_id,
        "apiUrl": tenant.get("api_url"),
        "vertical": vertical,
        "planId": tenant.get("plan_id"),
        "features": tenant.get("features") or [],
        "modules": tenant.get("modules") or {},
    }
    project = {"businessConfiguration": {"businessCategory": category, "businessName": app_name}}
    html = post_process_production_html(html, project=project, tenant_config=tenant_config, live_url=live_url)
    runtime_config = build_client_runtime_config(
        tenant_config=tenant_config,
        app_name=app_name,
        project=project,
    )
    html = inject_production_runtime(html, runtime_config)

    key = f"live/{project_id}/index.html"
    boto3.client("s3").put_object(
        Bucket=PREVIEW_BUCKET,
        Key=key,
        Body=html.encode("utf-8"),
        ContentType="text/html; charset=utf-8",
        CacheControl="max-age=60",
    )
    put_tenant({**tenant, "tenant_id": tenant_id, "live_url": live_url, "status": "live"})
    oauth = sync_tenant_oauth_rbac(
        tenant_id=tenant_id,
        plan_id=(tenant.get("plan_id") or "launch").lower(),
        live_url=live_url.rsplit("/index.html", 1)[0],
        custom_domain="",
    )
    return {"tenantId": tenant_id, "liveUrl": live_url, "s3Key": key, "oauthSync": oauth.get("oauth") or oauth}


def main() -> int:
    _bootstrap()
    results = [deploy_one(*row) for row in DEMOS]
    print(json.dumps({"results": results}, indent=2))
    return 0 if all(not r.get("error") for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
