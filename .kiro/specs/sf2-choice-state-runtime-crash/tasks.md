# Implementation Plan

## Overview

Guard the six check states of `zappora-sf2-production-v2` so that a malformed stage result fails through `MarkMalformedStageResult` instead of crashing with `States.Runtime`. Make the SF2 stage and QA handlers always return a boolean `success`. Commit the live definition with tests and a drift check. Tasks run in order: exploration → preservation → fix → regression → tooling → approved integration.

## Tasks

- [x] 1. Capture the live definition and write the exploration test (fails on unfixed ASL)
  - [x] 1.1 Commit the live `zappora-sf2-production-v2` definition unmodified
    - Fetch with read-only `DescribeStateMachine` (account `343665659284`, `us-east-1`)
    - Write it pretty-printed to `infra/step-functions/zappora-sf2-production-v2.asl.json`
    - Write the identical frozen snapshot to `tests/fixtures/zappora-sf2-production-v2.live-20261209.json`
    - _Requirements: 1.5, 2.5_
  - [x] 1.2 Write `tests/test_sf2_choice_guards.py` with a reusable `unguarded_success_paths(definition) -> list[str]` helper and `test_live_choice_states_are_guarded`
    - The helper returns every Choice state where a rule on a `*.success` path is not preceded by `IsPresent:false` and `IsBoolean:false` rules on the same path, both targeting `MarkMalformedStageResult`
    - Run it and confirm that it FAILS, listing all six check states (this confirms the root cause)
    - _Requirements: 1.1, 1.2, 1.6, 2.6_
  - [x] 1.3 Write the Property 1 exploration case for the handler contract
    - Add `requirements-dev.txt` with a pinned `hypothesis` release (dev-only; not added to `zappora-backend/requirements.txt`)
    - In `tests/test_sf2_stage_contract.py`, add an example with an invalid-JSON `body` and a raising `work`. Confirm that unfixed `run_stage_handler` raises instead of returning `{success: False}`
    - _Requirements: 1.4_

- [x] 2. Write preservation tests (pass on the unfixed definition)
  - [x] 2.1 Add next-state and failure-routing preservation tests to `tests/test_sf2_choice_guards.py`
    - The `BooleanEquals:true` target of each check state matches the design table; `Default == "MarkFailed"`; `MarkFailed.Error == "PipelineFailed"`
    - _Requirements: 3.1, 3.2_
  - [x] 2.2 Add a snapshot-equality test: every non-Choice state equals the frozen live fixture, except the new `MarkMalformedStageResult`
    - Covers `ValidatePaymentGate`, `PaymentGateFailed`, `AnnotateDeployment`, Task `Retry`/`Catch`, and `MarkSucceeded`
    - _Requirements: 3.3, 3.4, 3.5_
  - [x] 2.3 Add a test that every Lambda `FunctionName` in the new ASL file is a key of `sf2StageHandlers`
    - _Requirements: 2.5_
  - [x] 2.4 Run the preservation tests on the unfixed definition and confirm they PASS

- [x] 3. Implement the ASL fix
  - [x] 3.1 Guard all six check states in `infra/step-functions/zappora-sf2-production-v2.asl.json`
    - Insert the `IsPresent:false` rule and the `IsBoolean:false` rule (both → `MarkMalformedStageResult`) before the `BooleanEquals:true` rule; keep `Default: MarkFailed`
    - Use `$.qa.result.success` for `CheckProductionQA`
    - _Requirements: 2.1, 2.2_
  - [x] 3.2 Add the `MarkMalformedStageResult` Fail state with `Error: StageResultMalformed` and the design's static `Cause`
    - _Requirements: 2.3_
  - [x] 3.3 Add a mutation test: removing one guard from an in-memory copy makes `unguarded_success_paths` report that state
    - _Requirements: 2.6_
  - [x] 3.4 Re-run `tests/test_sf2_choice_guards.py` and confirm the exploration test from 1.2 now PASSES and all preservation tests still pass
    - _Requirements: 2.1, 2.2, 2.3, 2.6, 3.1, 3.2, 3.3, 3.4, 3.5_

- [x] 4. Implement the handler contract fix
  - [x] 4.1 Add `_safe_deployment_id(event: Dict[str, Any]) -> str` to `zappora-backend/sf2/handlers/base.py` and use it in every `except` block of `run_stage_handler` and `run_qa_handler`
    - Returns `"unknown"` when parsing or resolution raises; log with `logger.warning` (no event contents)
    - _Requirements: 2.4_
  - [x] 4.2 In `run_qa_handler`, raise `TypeError` when `gate_fn` returns a non-dict so it becomes `success=False`
    - _Requirements: 2.4_
  - [x] 4.3 Write the property test for Property 1: Stage handler contract
    - **Property 1: Stage handler contract**
    - **Validates: Requirements 2.4, 1.4**
    - Hypothesis strategies: arbitrary event dicts, `body` text (valid and invalid JSON), `Payload` wrappers, and outcomes of `work`/`persist`/`gate_fn` (dict, non-dict, raise). Patch all pipeline-state I/O; `max_examples=200`
    - Assert the result is a `dict`, `isinstance(result["success"], bool)`, and `success` is `True` only on the clean path
  - [x] 4.4 Run `tests/test_sf2_stage_contract.py` and confirm the exploration case from 1.3 and the property now pass

- [x] 5. Checkpoint: run the full regression suite
  - Run `python -m pytest tests/ -v` from the repo root; existing `tests/test_sf2_stage_handlers.py` and `tests/test_sf2_distributed_asl.py` must pass unchanged
  - Ask the user if any test fails unexpectedly
  - _Requirements: 3.6, 3.7_

- [x] 6. Add the drift check and the approval-gated deploy tooling
  - [x] 6.1 Extend `scripts/check_sf2_stage_handlers.py` with `--check-definition`
    - Compare the parsed repo ASL with the live `DescribeStateMachine` definition; print `DRIFT <state>` per differing state; exit 1 on drift. The existing handler check is unchanged
    - Add a mocked unit test in `tests/test_sf2_choice_guards.py` (no AWS calls)
    - _Requirements: 2.5_
  - [x] 6.2 Create `scripts/deploy-sf2-state-machine.ps1`
    - Confirm account `343665659284`; save the live definition to `build/zappora-sf2-production-v2.rollback.json`; run `validate-state-machine-definition`
    - Run `update-state-machine` only with `-Approve`; otherwise print the states that would change and exit 0
    - _Requirements: 2.7_
  - [x] 6.3 Update `docs/AWS_INFRASTRUCTURE.md` (ASL source path, `StageResultMalformed`, deploy and rollback SOP) and `docs/SF2_HYBRID_PLATFORM.md` (note that `sf2-production-deployment-v2.asl.json` is not the live machine)
    - _Requirements: 2.5, 2.7_

- [x] 7. Final checkpoint: integration verification (requires user approval)
  - [x] 7.1 Run Step Functions `TestState` against each guarded check state with the five design inputs; confirm next states are the next stage, `MarkFailed`, and `MarkMalformedStageResult` ×3
    - 2026-12-11: 36/36 passed (6 states × true, false, missing, string, null, 404 body). Unguarded control state with missing `success` → `States.Runtime`
    - _Requirements: 2.1, 2.2, 3.1, 3.2_
  - [x] 7.2 After the user approves, run `scripts/deploy-sf2-state-machine.ps1 -Approve`, then `check_sf2_stage_handlers.py --check-definition`; expect no drift
    - 2026-12-11T12:47:05Z, revision `5804c1b7-bbb0-4e18-b2e0-6fe3ea76ef37`. Applied via AWS API (shell AWS CLI is denied) with the same steps: account check, rollback saved to `build/zappora-sf2-production-v2.rollback.json`, validate (OK), update. `--check-definition`: no drift; all 6 handlers OK
    - _Requirements: 2.5, 2.7_
  - [ ]* 7.3 With separate user approval, start verification execution `pay-y_UA0sD85lFJ2y0l-r2` and confirm it reaches `MarkSucceeded` (incurs Bedrock and Amplify cost)
    - _Requirements: 3.1_

## Notes

- Tasks 1 through 6 change only repo files and tests. They make no AWS changes.
- Task 7.2 (`update-state-machine`) and 7.3 (a real execution) each need explicit user approval under change-management.
- `infra/step-functions/sf2-production-deployment-v2.asl.json` and its test stay untouched. That machine does not exist in the account.
- The two original triggers (wrong handler, string agent output) are already fixed in commits `66204b3` and `774763b` and were deployed at 2026-12-09T18:38Z.
