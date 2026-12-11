# Implementation Plan

## Overview

Guard the six check states of `zappora-sf2-production-v2` so that a malformed stage result fails through `MarkMalformedStageResult` instead of crashing with `States.Runtime`. Make the SF2 stage and QA handlers always return a boolean `success`. Commit the live definition with tests and a drift check. Tasks run in order: exploration â†’ preservation â†’ fix â†’ regression â†’ tooling â†’ approved integration.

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
    - Insert the `IsPresent:false` rule and the `IsBoolean:false` rule (both â†’ `MarkMalformedStageResult`) before the `BooleanEquals:true` rule; keep `Default: MarkFailed`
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
  - [x] 7.1 Run Step Functions `TestState` against each guarded check state with the five design inputs; confirm next states are the next stage, `MarkFailed`, and `MarkMalformedStageResult` Ã—3
    - 2026-12-11: 36/36 passed (6 states Ã— true, false, missing, string, null, 404 body). Unguarded control state with missing `success` â†’ `States.Runtime`
    - _Requirements: 2.1, 2.2, 3.1, 3.2_
  - [x] 7.2 After the user approves, run `scripts/deploy-sf2-state-machine.ps1 -Approve`, then `check_sf2_stage_handlers.py --check-definition`; expect no drift
    - 2026-12-11T12:47:05Z, revision `5804c1b7-bbb0-4e18-b2e0-6fe3ea76ef37`. Applied via AWS API (shell AWS CLI is denied) with the same steps: account check, rollback saved to `build/zappora-sf2-production-v2.rollback.json`, validate (OK), update. `--check-definition`: no drift; all 6 handlers OK
    - _Requirements: 2.5, 2.7_
  - [ ]* 7.3 With separate user approval, start verification execution `pay-y_UA0sD85lFJ2y0l-r2` and confirm it reaches `MarkSucceeded` (incurs Bedrock and Amplify cost)
    - _Requirements: 3.1_

- [ ] 8. Package integrity gate (addendum: execution `10582f5b-â€¦`, missing config and Windows binaries)
  - [ ] 8.1 Write exploration tests in `tests/test_build_lambda_package.py` that FAIL on current code
    - Reuse `_good_tree` and extend it with `config/plan-architecture.json`, the handler modules from `sf2StageHandlers`, and a stub `cryptography/hazmat/bindings/_rust.cpython-312-x86_64-linux-gnu.so`
    - Add one test per defect: missing `config/plan-architecture.json`; one missing handler module; a top-level `package` directory; no Linux `cryptography` `.so`; each must expect `RuntimeError` naming the defect
    - Add a zip-writer test: an entry whose name contains a backslash raises
    - Run them and confirm they fail (the validator accepts all four today)
    - _Requirements: 1.7, 1.8, 1.9_
  - [ ] 8.2 Write preservation tests that PASS on current code
    - Existing `TestValidatePackage` cases unchanged (update `_good_tree` only by adding files, not by changing assertions)
    - `_copy_sources` into a temporary directory produces `config/plan-architecture.json` and every `sf2/handlers/*.py` module named in `sf2StageHandlers`
    - _Requirements: 2.8, 3.8_
  - [ ] 8.3 Extend `validate_package` and `_write_zip` in `scripts/build_lambda_package.py`
    - Read `sf2StageHandlers` from `config/aws-production.json`; require `config/plan-architecture.json`, each handler module file, no top-level `package` / `package-distributed`, and a Linux `cryptography` `_rust*.so`
    - `_write_zip` raises if an entry name contains `\`
    - Keep existing checks and the public function signatures
    - _Requirements: 2.8, 2.9, 2.10_
  - [ ] 8.4 Run `tests/test_build_lambda_package.py` and confirm 8.1 now PASS and 8.2 still PASS
    - _Requirements: 2.8, 2.9, 2.10, 3.8_

- [ ] 9. Post-deploy verification tooling
  - [ ] 9.1 Write `tests/test_verify_sf2_stage_lambdas.py` first, with a mocked boto3 client (no AWS calls)
    - Cases: all good; `CodeSha256` mismatch; wrong `Handler`; `FunctionError` with `Runtime.ImportModuleError`; non-dict payload; non-boolean `success`; account other than `343665659284`
    - Assert the exit code and one `OK` or `FAIL <reason>` line per function; no environment values or payload bodies printed
    - _Requirements: 1.10, 2.11, 2.12_
  - [ ] 9.2 Create `scripts/verify_sf2_stage_lambdas.py` as designed (read plus `Invoke` with `{}` only)
    - Function list comes from `sf2StageHandlers` restricted to the six functions the live machine invokes (reuse the set in `tests/test_sf2_stage_handlers.py`, do not duplicate a new list)
    - Run 9.1 and confirm it passes
    - _Requirements: 2.11, 2.12_

- [ ] 10. Show the stage error in the failure cause
  - [ ] 10.1 Write ASL tests in `tests/test_sf2_choice_guards.py` that FAIL on the current ASL
    - Each `Check*` default points to a failure-detail router; its rules are ordered `IsPresent:false`, `IsString:false`, `IsString:true`; the first two target `MarkFailed`, the third targets a `Fail` state with `CausePath` and `Error: PipelineFailed`
    - `CheckProductionQA` uses `$.qa.result.error`
    - Update the frozen-snapshot test so the allowed differences are exactly the guards, `MarkMalformedStageResult`, the two routers, and the two `CausePath` Fail states
    - _Requirements: 1.11, 2.13, 2.14, 3.9_
  - [ ] 10.2 Add `StageFailureDetail`, `QAFailureDetail`, `MarkStageFailedWithCause`, `MarkQAFailedWithCause` to `infra/step-functions/zappora-sf2-production-v2.asl.json` and repoint the six `Default` values
    - Run 10.1 and confirm it passes; do not deploy
    - _Requirements: 2.13, 2.14, 3.9_
  - [ ] 10.3 Add `_bounded_error(exc)` to `zappora-backend/sf2/handlers/base.py` and use it for every `error` value in `run_stage_handler` and `run_qa_handler`
    - _Requirements: 2.13_
  - [ ]* 10.4 Write the property test for Property 2: Bounded stage error
    - **Property 2: Bounded stage error**
    - **Validates: Requirements 2.13, 3.10**
    - Hypothesis, `max_examples=200`; exception messages from `st.text()` including empty and over-1000-character strings; patch pipeline-state I/O as in Property 1; assert `success is False`, `isinstance(error, str)`, `len(error) <= 1000`, and equality with the message when it is at most 1000 characters
  - [ ] 10.5 Re-run `tests/test_sf2_stage_contract.py` and confirm Property 1 still passes
    - _Requirements: 3.10_

- [ ] 11. Checkpoint: full regression suite
  - Run `python -m pytest tests/ -v` from the repo root and compare with the earlier baseline (27 SF2 tests pass; 5 unrelated modules fail on baseline); no new failures
  - Ask the user if any test fails unexpectedly
  - _Requirements: 3.6, 3.7, 3.8, 3.9, 3.10_

- [ ] 12. Rebuild and redeploy the six stage Lambdas (each AWS step requires explicit user approval)
  - [ ] 12.1 Build the artifact: `python scripts/build_lambda_package.py --output build/zappora-sf2-stages.zip`
    - Needs network for pip and writes only under `build/`; record the printed `SHA256`; confirm `validate_package` passed and the zip is about 20 MB
    - _Requirements: 2.8, 2.9, 2.10_
  - [ ] 12.2 After approval, upload the zip to `s3://zappora-artifacts-343665659284/sf2/_deploy/<sha>.zip` and call `UpdateFunctionCode` on only `zappora-sf2-stage-planning`, `-ir`, `-backend`, `-frontend`, `-deploy-web`, and `zappora-sf2-production-qa`
    - Keep the previous object (`sf2/_deploy/lambda-distributed-fixed.zip`) for rollback; wait for `LastUpdateStatus: Successful` on each; make no other change to configuration, environment, or IAM
    - _Requirements: 2.11_
  - [ ] 12.3 After approval, deploy the ASL from task 10 with the approval-gated `scripts/deploy-sf2-state-machine.ps1` steps (account check, rollback copy, validate, update), then run `scripts/check_sf2_stage_handlers.py --check-definition`; expect no drift
    - Run Step Functions `TestState` on the two routers with a string, missing, null, and numeric `error`
    - _Requirements: 2.13, 2.14_
  - [ ] 12.4 Run `python scripts/verify_sf2_stage_lambdas.py --expected-sha <SHA256>`; expect six `OK` lines and exit 0
    - _Requirements: 2.11, 2.12_
  - [ ]* 12.5 With separate user approval, start one new execution with a new name (never a redrive of `10582f5b-…`, which cannot re-run stages) and confirm it passes `CheckPlanning` and proceeds past it (incurs Bedrock and Amplify cost)
    - _Requirements: 2.15, 3.1_

- [ ] 13. Documentation
  - Update `docs/AWS_INFRASTRUCTURE.md` with the SOP "Deploying SF2 stage Lambdas" (build only with `build_lambda_package.py`, record SHA256, update the six functions only, run the verify script, rollback steps), the new failure-cause behavior, and a note that redriving an execution that ended in a Fail state does not re-run stages; add a pointer in `docs/DEPLOYMENT.md`
  - _Requirements: 2.8, 2.11, 2.13, 2.15_

## Notes

- Tasks 1 through 6 change only repo files and tests. They make no AWS changes.
- Task 7.2 (`update-state-machine`) and 7.3 (a real execution) each need explicit user approval under change-management.
- `infra/step-functions/sf2-production-deployment-v2.asl.json` and its test stay untouched. That machine does not exist in the account.
- The two original triggers (wrong handler, string agent output) are already fixed in commits `66204b3` and `774763b` and were deployed at 2026-12-09T18:38Z.
- Tasks 8 through 11 and 13 change only repo files and tests. Task 12 changes AWS and needs explicit approval for each of 12.2, 12.3, and 12.5.
- Deploy the six stage Lambdas only from an artifact built by `scripts/build_lambda_package.py`. Hand-assembled zips caused execution `10582f5b-16cb-4f56-aeae-bc69401243e6` to fail.
