"""
Verify every Lambda called by the live SF2 state machine runs its stage handler.
Also check for definition drift between repo ASL and live Step Function.

Execution pay-y_UA0sD85lFJ2y0l failed because zappora-sf2-stage-planning ran
``index.handler`` (the HTTP router), returned ``404 No route``, and the Choice
state crashed on ``$.stage.result.success``. Read-only check.

Usage: python scripts/check_sf2_stage_handlers.py [--profile zappora] [--check-definition]
Exit 0 = every referenced function exists in sf2StageHandlers and runs that handler.
Exit 1 = drift detected or handler mismatch.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

import boto3

CONFIG = Path(__file__).resolve().parent.parent / "config" / "aws-production.json"
STATE_MACHINE = "arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2"
REPO_ASL_PATH = Path(__file__).resolve().parent.parent / "infra" / "step-functions" / "zappora-sf2-production-v2.asl.json"


def expected_handlers() -> Dict[str, str]:
    mapping = json.loads(CONFIG.read_text(encoding="utf-8-sig"))["sf2StageHandlers"]
    return {k: v for k, v in mapping.items() if not k.startswith("_")}


def referenced_functions(sfn, arn: str) -> List[str]:
    definition = sfn.describe_state_machine(stateMachineArn=arn)["definition"]
    return sorted(set(re.findall(r"function:([A-Za-z0-9_-]+)", definition)))


def check_definition_drift(sfn, arn: str) -> int:
    """
    Compare repo ASL with live definition.
    
    Returns:
        0 if no drift, 1 if drift detected
    """
    if not REPO_ASL_PATH.exists():
        print(f"ERROR: Repo ASL file not found at {REPO_ASL_PATH}")
        return 1
    
    # Load repo definition
    with open(REPO_ASL_PATH, "r", encoding="utf-8") as f:
        repo_def = json.load(f)
    
    # Load live definition
    live_response = sfn.describe_state_machine(stateMachineArn=arn)
    live_def = json.loads(live_response["definition"])
    
    # Compare states
    repo_states = set(repo_def.get("States", {}).keys())
    live_states = set(live_def.get("States", {}).keys())
    
    # Check for missing or extra states
    missing_in_repo = live_states - repo_states
    extra_in_repo = repo_states - live_states
    
    problems = 0
    
    if missing_in_repo:
        print(f"DRIFT: States in live but missing in repo: {sorted(missing_in_repo)}")
        problems += 1
    
    if extra_in_repo:
        print(f"DRIFT: States in repo but not in live: {sorted(extra_in_repo)}")
        problems += 1
    
    # Compare shared states (skip comment fields)
    shared_states = repo_states & live_states
    for state_name in sorted(shared_states):
        repo_state = repo_def["States"][state_name]
        live_state = live_def["States"][state_name]
        
        # Remove Comment field for comparison if present
        repo_clean = {k: v for k, v in repo_state.items() if k != "Comment"}
        live_clean = {k: v for k, v in live_state.items() if k != "Comment"}
        
        if repo_clean != live_clean:
            print(f"DRIFT {state_name}: repo and live definitions differ")
            # Optional: show diff
            # import difflib
            # repo_str = json.dumps(repo_clean, indent=2, sort_keys=True)
            # live_str = json.dumps(live_clean, indent=2, sort_keys=True)
            # for line in difflib.unified_diff(
            #     live_str.splitlines(),
            #     repo_str.splitlines(),
            #     fromfile=f"live {state_name}",
            #     tofile=f"repo {state_name}",
            #     lineterm=""
            # ):
            #     print(line)
            problems += 1
    
    if problems == 0:
        print("OK: No definition drift detected")
    
    return problems


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=None)
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--state-machine", default=STATE_MACHINE)
    parser.add_argument("--check-definition", action="store_true",
                       help="Check for drift between repo ASL and live definition")
    args = parser.parse_args()
    session = boto3.Session(profile_name=args.profile, region_name=args.region)
    lam, sfn = session.client("lambda"), session.client("stepfunctions")
    
    problems = 0
    
    # Check definition drift if requested
    if args.check_definition:
        problems += check_definition_drift(sfn, args.state_machine)
    
    # Always check handlers
    expected = expected_handlers()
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
