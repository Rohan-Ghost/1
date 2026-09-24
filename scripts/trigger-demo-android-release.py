#!/usr/bin/env python3
"""Trigger Expo Android release CodeBuild (installable APK) for a live tenant."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant-id", required=True)
    parser.add_argument("--async-only", action="store_true", help="Start build and return without waiting")
    args = parser.parse_args()

    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    os.environ.setdefault("AWS_REGION", str(cfg.get("region") or "us-east-1"))
    if args.async_only:
        os.environ["MOBILE_CODEBUILD_TIMEOUT"] = "0"

    from provisioning.android_release_builder import build_android_release_artifacts
    from provisioning.mobile_builder import build_expo_project_zip
    from tenant_runtime.repository import get_tenant

    tenant = get_tenant(args.tenant_id)
    if not tenant:
        print(json.dumps({"error": "tenant not found"}))
        return 1
    project_id = tenant.get("project_id") or tenant.get("projectId") or "app"
    slug = str(project_id).replace("proj_", "").replace("app_", "")[:24] or "app"
    ir = {
        "projectId": project_id,
        "appName": tenant.get("app_name") or tenant.get("appName") or "App",
        "identity": {
            "appSlug": slug,
            "shortId": slug[:8] if len(slug) >= 8 else slug,
            "androidPackageName": f"app.zappora.{slug}",
        },
    }
    tenant_config = {
        "tenantId": args.tenant_id,
        "apiUrl": tenant.get("api_url") or tenant.get("apiUrl") or "",
        "apiKey": tenant.get("api_key") or tenant.get("apiKey") or "",
    }
    plan_tier = (tenant.get("plan_id") or tenant.get("planId") or "launch").lower()
    expo_zip = build_expo_project_zip(ir, tenant_config)
    result = build_android_release_artifacts(
        ir, tenant_config, expo_zip=expo_zip, plan_tier=plan_tier
    )
    print(json.dumps({"tenantId": args.tenant_id, "release": result}, indent=2))
    ok = result.get("androidBuildStatus") in (
        "release_ready",
        "codebuild_async",
        "SUCCEEDED",
    ) or bool(result.get("androidApkUrl"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
