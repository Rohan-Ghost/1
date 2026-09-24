#!/usr/bin/env python3
"""Re-publish all week-1 pitch demos so HTML picks up runtime v=20 (feed-first portal)."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]


def _load_deploy(module_name: str, filename: str) -> Any:
    path = ROOT / "scripts" / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


def main() -> int:
    results: List[Dict[str, Any]] = []
    for mod_name, script, attr in (
        ("day2", "deploy-day2-demo-sites.py", "DEMOS"),
        ("day3", "deploy-day3-demo-sites.py", "DEMOS"),
        ("day4", "deploy-day4-demo-sites.py", "DEMOS"),
    ):
        mod = _load_deploy(mod_name, script)
        mod._bootstrap()
        deploy_one = mod.deploy_one
        demos = getattr(mod, attr)
        for row in demos:
            if len(row) == 4:
                tenant_id, project_id, vertical, app_name = row
            else:
                tenant_id, project_id, vertical, plan_id, app_name = row[0], row[1], row[2], row[3], row[4]
            results.append(deploy_one(tenant_id, project_id, vertical, app_name))
    print(json.dumps({"results": results, "count": len(results)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
