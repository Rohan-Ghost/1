#!/usr/bin/env python3
"""Day 5 — Regenerate feed-first mobile artifacts (Expo TS + Kotlin + Swift) for pitch tenants."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))

DEMO_TENANTS: List[str] = [
    "tenant_truesalon",
    "tenant_zappora_demo_food",
    "tenant_zappora_demo_retail_scale",
    "tenant_zappora_demo_retail_launch",
    "tenant_zappora_demo_education",
    "tenant_zappora_demo_field_scale",
    "tenant_zappora_demo_field_launch",
    "tenant_zappora_demo_fitness",
    "tenant_zappora_demo_realestate",
    "tenant_zappora_demo_realestate_scale",
    "tenant_zappora_demo_business",
    "tenant_zappora_demo_business_launch",
]


def _bootstrap() -> None:
    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    os.environ.setdefault("AWS_REGION", str(cfg.get("region") or "us-east-1"))


def _ir_for_tenant(tenant: Dict[str, Any]) -> Dict[str, Any]:
    project_id = tenant.get("project_id") or tenant.get("projectId") or "app"
    slug = str(project_id).replace("proj_", "").replace("app_", "")[:24] or "app"
    return {
        "projectId": project_id,
        "appName": tenant.get("app_name") or tenant.get("appName") or "Zappora App",
        "platforms": ["android", "ios"],
        "identity": {
            "appSlug": slug,
            "shortId": slug[:8],
            "androidPackageName": f"app.zappora.{slug}",
            "iosBundleId": f"com.zappora.{slug}",
        },
    }


def build_one(tenant_id: str) -> Dict[str, Any]:
    from provisioning.mobile_builder import upload_mobile_artifacts
    from sf2.native_mobile_codegen import build_kotlin_android_zip, build_swift_ios_zip
    from tenant_runtime.repository import get_tenant

    tenant = get_tenant(tenant_id)
    if not tenant:
        return {"tenantId": tenant_id, "error": "tenant not found"}
    ir = _ir_for_tenant(tenant)
    tenant_config = {
        "tenantId": tenant_id,
        "apiUrl": tenant.get("api_url") or tenant.get("apiUrl") or "",
        "apiKey": tenant.get("api_key") or tenant.get("apiKey") or "",
        "privacyPolicyUrl": "https://zappora.co/privacy",
        "termsUrl": "https://zappora.co/terms",
        "refundPolicyUrl": "https://zappora.co/refund",
    }
    project = {"color": tenant.get("brand_color") or "#6d28d9"}
    kotlin_zip = build_kotlin_android_zip(ir, tenant_config, project)
    swift_zip = build_swift_ios_zip(ir, tenant_config, project)
    from provisioning.mobile_builder import build_expo_project_zip

    artifacts = upload_mobile_artifacts(
        ir,
        tenant_config,
        ["android", "ios"],
        use_expo_native=True,
        kotlin_android_zip=kotlin_zip,
        swift_ios_zip=swift_zip,
    )
    release: Dict[str, Any] = {}
    try:
        from provisioning.android_release_builder import build_android_release_artifacts

        plan_tier = (tenant.get("plan_id") or tenant.get("planId") or "growth").lower()
        expo_zip = build_expo_project_zip(ir, tenant_config)
        os.environ.setdefault("MOBILE_CODEBUILD_TIMEOUT", "0")
        release = build_android_release_artifacts(
            ir, tenant_config, expo_zip=expo_zip, plan_tier=plan_tier
        )
        artifacts.update(release)
    except Exception as exc:
        release = {"androidBuildStatus": "release_skipped", "error": str(exc)}
    return {
        "tenantId": tenant_id,
        "projectId": ir["projectId"],
        "mobileArtifacts": artifacts,
        "androidRelease": release,
    }


def main() -> int:
    _bootstrap()
    results = [build_one(tid) for tid in DEMO_TENANTS]
    print(json.dumps({"demos": results}, indent=2))
    failed = [r for r in results if r.get("error")]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
