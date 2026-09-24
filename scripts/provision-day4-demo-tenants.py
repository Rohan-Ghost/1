#!/usr/bin/env python3
"""Day 4 — Real Estate (Growth + Scale) and Business / Professional Services (Growth + Launch)."""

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
    os.environ.setdefault("GROWTH_TENANT_API_BASE_URL", "https://unqwouw33f.execute-api.us-east-1.amazonaws.com/api/v1/apps")
    os.environ.setdefault("SCALE_TENANT_API_BASE_URL", "https://ftwpksh8dj.execute-api.us-east-1.amazonaws.com/api/v1/apps")
    os.environ.setdefault("LAUNCH_TENANT_API_BASE_URL", "https://a98tu4d6c9.execute-api.us-east-1.amazonaws.com/api/v1/apps")


DEMOS: List[Tuple[str, str, str, str, str, str]] = [
    (
        "tenant_zappora_demo_realestate",
        "proj_zappora_demo_realestate",
        "real_estate",
        "growth",
        "Skyline Properties",
        "owner.realestate@zappora.co",
    ),
    (
        "tenant_zappora_demo_realestate_scale",
        "proj_zappora_demo_realestate_scale",
        "real_estate",
        "scale",
        "Premier Estates Group",
        "owner.realestate.scale@zappora.co",
    ),
    (
        "tenant_zappora_demo_business",
        "proj_zappora_demo_business",
        "business",
        "growth",
        "Apex Consulting Partners",
        "owner.business@zappora.co",
    ),
    (
        "tenant_zappora_demo_business_launch",
        "proj_zappora_demo_business_launch",
        "business",
        "launch",
        "QuickConsult Services",
        "owner.business.launch@zappora.co",
    ),
]

_CATEGORY = {
    "real_estate": "Real Estate",
    "business": "Professional Services",
}


def provision_one(
    tenant_id: str,
    project_id: str,
    vertical: str,
    plan_id: str,
    app_name: str,
    owner_email: str,
) -> Dict[str, Any]:
    from sf2.plan_architecture import get_plan_architecture, plan_features
    from tenant_runtime.provisioner import provision_tenant_runtime
    from tenant_runtime.repository import get_tenant

    existing = get_tenant(tenant_id)
    if existing and existing.get("status") == "live" and existing.get("api_url"):
        return {
            "tenantId": tenant_id,
            "skipped": True,
            "apiUrl": existing.get("api_url"),
            "planId": existing.get("plan_id"),
        }

    plan_arch = get_plan_architecture(plan_id)
    features = plan_features(plan_arch)
    category = _CATEGORY.get(vertical, vertical)
    project = {
        "organization": {"email": owner_email, "name": app_name},
        "ownerEmail": owner_email,
        "businessConfiguration": {"businessName": app_name, "businessCategory": category},
    }
    ir = {
        "projectId": project_id,
        "userId": tenant_id,
        "vertical": vertical,
        "businessCategory": category,
        "appName": app_name,
        "planId": plan_id,
        "features": features,
        "platforms": ["web", "android"],
    }
    return provision_tenant_runtime(
        project,
        ir,
        features=features,
        compliance_zone=plan_arch.get("complianceZone", "A"),
        scale_profile=plan_arch.get("scaleProfile", "SP-100K"),
        plan_architecture=plan_arch,
    )


def main() -> int:
    _bootstrap()
    results = []
    for row in DEMOS:
        results.append(dict(provision_one(*row), vertical=row[2], appName=row[4]))
    print(json.dumps({"demos": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
