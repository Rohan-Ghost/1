#!/usr/bin/env python3
"""AI deploy quality eval — prompt → deploy success rate (Phase C).

Usage:
  python scripts/ai-deploy-quality-eval.py --days 7
  python scripts/ai-deploy-quality-eval.py --golden  # run golden-path prompts only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

GOLDEN_PROMPTS = [
    ("beauty", "Salon booking app for hair and spa services"),
    ("fitness", "Gym membership and class booking studio"),
    ("food", "Restaurant table reservations and menu ordering"),
    ("retail", "Fashion retail shop with catalog and checkout"),
    ("education", "Coaching academy course enrollments"),
    ("field", "HVAC field service dispatch and job booking"),
    ("real_estate", "Property listings and buyer site visits"),
    ("business", "Consulting firm client bookings and CRM"),
]

BACKEND = Path(__file__).resolve().parents[1] / "zappora-backend"
sys.path.insert(0, str(BACKEND))


def eval_golden() -> dict:
    from compliance.domain_packs import check_plan_upgrade_required
    from sf2.orchestrator import run_pipeline

    results = []
    for vertical, prompt in GOLDEN_PROMPTS:
        upgrade, details = check_plan_upgrade_required(prompt, "launch", "A", vertical)
        blocked = details.get("error") == "vertical_not_supported"
        pipeline = run_pipeline(
            {
                "paymentVerified": True,
                "source": "ai_quality_eval",
                "planId": "launch",
                "platforms": ["web"],
                "features": ["auth", "booking"],
                "prompt": prompt,
                "appName": f"Eval {vertical.title()}",
                "project_id": f"eval_{vertical}",
                "user_id": "eval_user",
            }
        )
        results.append(
            {
                "vertical": vertical,
                "blocked": blocked,
                "deploySuccess": bool(pipeline.get("success")),
                "error": pipeline.get("error"),
            }
        )
    ok = sum(1 for r in results if r["deploySuccess"] and not r["blocked"])
    return {"total": len(results), "passed": ok, "rate": ok / len(results) if results else 0, "results": results}


def main() -> int:
    parser = argparse.ArgumentParser(description="Zappora AI deploy quality eval")
    parser.add_argument("--golden", action="store_true", help="Run golden prompt set")
    parser.add_argument("--days", type=int, default=7, help="Days of SF2 logs to analyze (future)")
    args = parser.parse_args()
    report = eval_golden()
    print(json.dumps(report, indent=2))
    target = 0.95
    if report["rate"] < target:
        print(f"FAIL: success rate {report['rate']:.0%} < target {target:.0%}", file=sys.stderr)
        return 1
    print(f"PASS: success rate {report['rate']:.0%} >= {target:.0%}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
