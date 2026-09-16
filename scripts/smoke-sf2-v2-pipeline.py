#!/usr/bin/env python3
"""Smoke test SF2 v2 distributed pipeline — start execution with test payload."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("SF2_PIPELINE_VERSION", "v2")
os.environ.setdefault(
    "PLAN_ARCHITECTURE_CONFIG",
    str(Path(__file__).resolve().parents[1] / "config" / "plan-architecture.json"),
)

from services.step_functions_service import describe_deployment, start_production_deployment


def main() -> int:
    parser = argparse.ArgumentParser(description="Start SF2 v2 smoke execution")
    parser.add_argument("--dry-run", action="store_true", help="Validate payload only, do not start SFN")
    parser.add_argument("--local", action="store_true", help="Run in-process orchestrator instead of Step Functions")
    args = parser.parse_args()

    payload = {
        "paymentVerified": True,
        "source": "api_deploy",
        "pipelineVersion": "v2",
        "planId": "launch",
        "platforms": ["web"],
        "features": ["auth", "booking"],
        "appName": "SF2 V2 Smoke Test",
        "prompt": "Beauty salon booking app in Mumbai",
        "vertical": "beauty",
        "color": "#7c3aed",
    }

    if args.dry_run:
        print(json.dumps({"valid": True, "payload": payload}, indent=2))
        return 0

    if args.local:
        from sf2.orchestrator import run_pipeline

        result = run_pipeline(payload)
        print(json.dumps({"success": result.get("success"), "status": result.get("status")}, indent=2))
        return 0 if result.get("success") else 1

    execution = start_production_deployment(payload, pipeline_version="v2")
    print(json.dumps(execution, indent=2, default=str))
    status = describe_deployment(execution["executionArn"])
    print(json.dumps({"deployment": status}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
