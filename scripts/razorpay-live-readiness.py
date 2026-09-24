#!/usr/bin/env python3
"""Day 6 — Razorpay production readiness (Lambda env + webhook). Does not rotate secrets."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    import boto3

    cfg = json.loads((ROOT / "config" / "aws-production.json").read_text(encoding="utf-8-sig"))
    region = cfg.get("region") or "us-east-1"
    fn = cfg.get("lambda", {}).get("orderCreation") or "Order-Creation-Lambda"
    lam = boto3.client("lambda", region_name=region)
    resp = lam.get_function_configuration(FunctionName=fn)
    env = (resp.get("Environment") or {}).get("Variables") or {}
    issues: List[str] = []
    warnings: List[str] = []
    mode = (env.get("RAZORPAY_MODE") or "test").lower()
    if mode != "live":
        warnings.append("RAZORPAY_MODE is not 'live' — set on Order-Creation-Lambda + SF2 Lambdas for real charges")
    for key in ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET", "RAZORPAY_WEBHOOK_SECRET"):
        if not env.get(key):
            issues.append(f"Missing Lambda env {key}")
        elif key == "RAZORPAY_KEY_ID" and str(env[key]).startswith("rzp_test_"):
            warnings.append("RAZORPAY_KEY_ID is still test prefix (rzp_test_)")
    api_base = cfg.get("platformApi", {}).get("baseUrl") or "https://umb7hbo965.execute-api.us-east-1.amazonaws.com"
    report: Dict[str, Any] = {
        "lambda": fn,
        "razorpayMode": mode,
        "webhookUrl": f"{api_base.rstrip('/')}/webhooks/razorpay",
        "issues": issues,
        "warnings": warnings,
        "readyForLive": not issues and mode == "live",
    }
    print(json.dumps(report, indent=2))
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
