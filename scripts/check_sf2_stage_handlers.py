"""
Verify every Lambda called by the live SF2 state machine runs its stage handler.

Execution pay-y_UA0sD85lFJ2y0l failed because zappora-sf2-stage-planning ran
``index.handler`` (the HTTP router), returned ``404 No route``, and the Choice
state crashed on ``$.stage.result.success``. Read-only check.

Usage: python scripts/check_sf2_stage_handlers.py [--profile zappora]
Exit 0 = every referenced function exists in sf2StageHandlers and runs that handler.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict

import boto3

CONFIG = Path(__file__).resolve().parent.parent / "config" / "aws-production.json"
STATE_MACHINE = "arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2"


def expected_handlers() -> Dict[str, str]:
    mapping = json.loads(CONFIG.read_text(encoding="utf-8-sig"))["sf2StageHandlers"]
    return {k: v for k, v in mapping.items() if not k.startswith("_")}


def referenced_functions(sfn, arn: str) -> list[str]:
    definition = sfn.describe_state_machine(stateMachineArn=arn)["definition"]
    return sorted(set(re.findall(r"function:([A-Za-z0-9_-]+)", definition)))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=None)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--state-machine", default=STATE_MACHINE)
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    lam, sfn = session.client("lambda"), session.client("stepfunctions")

    expected = expected_handlers()
    problems = 0
    for fn in referenced_functions(sfn, args.state_machine):
        want = expected.get(fn)
        if not want:
            print(f"UNMAPPED {fn}: add it to config/aws-production.json sf2StageHandlers")
            problems += 1
            continue
        live = lam.get_function_configuration(FunctionName=fn)["Handler"]
        ok = live == want
        problems += 0 if ok else 1
        print(f"{'OK      ' if ok else 'WRONG   '}{fn}: live={live} expected={want}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
