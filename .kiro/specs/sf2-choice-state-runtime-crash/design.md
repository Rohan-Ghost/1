# SF2 Choice State Runtime Crash Bugfix Design

## Overview

Every Choice state in the live `zappora-sf2-production-v2` state machine dereferences `$.stage.result.success` (or `$.qa.result.success`) directly. When a stage Lambda returns a payload without that key, Step Functions raises `States.Runtime`. Choice states have no `Catch`, so the execution dies outside `MarkFailed`. Execution `pay-y_UA0sD85lFJ2y0l` failed this way after `zappora-sf2-stage-planning` returned an HTTP 404 body from `index.handler`.

The triggering causes (wrong handler, string agent output) are fixed and deployed. This design closes the remaining gap at both layers:

1. **ASL layer:** each Choice state checks the path before it compares it. A missing or non-boolean `success` routes to a new Fail state, `MarkMalformedStageResult`.
2. **Handler layer:** `run_stage_handler` and `run_qa_handler` return a dict with a boolean `success` in every path, including failures inside their own `except` blocks.
3. **Source control:** the live definition is committed as `infra/step-functions/zappora-sf2-production-v2.asl.json`, with static tests and a read-only drift check against the live machine.

### Key decisions

| Decision | Chosen | Alternative | Reason |
|----------|--------|-------------|--------|
| Guard style | Ordered rules: `IsPresent:false` → malformed, `IsBoolean:false` → malformed, `BooleanEquals:true` → next | Single `And`/`Not` compound rule | Choice rules are evaluated in order and stop at the first match. Once `IsPresent` has been checked, later rules only see an existing path. Easier to read and to test statically. |
| Malformed target | One shared Fail state, `Error: StageResultMalformed` | One Fail state per stage | Execution history already shows which `Check*` state preceded the failure. One state keeps the definition small. |
| Source file | New `zappora-sf2-production-v2.asl.json` | Rewrite `sf2-production-deployment-v2.asl.json` | The existing file belongs to the 15-state machine `sf2-production-deployment-v2`, which does not exist in the account, and is still used by `deploy-sf2-distributed.ps1` and `test_sf2_distributed_asl.py`. Leaving it alone limits blast radius (3.7). |
| ASL deploy | Separate approval-gated script step | Fold into `deploy-lambda-umb7hbo965.ps1` | Step Functions changes require explicit approval (change-management). |
| Handler PBT library | Hypothesis (dev-only, pinned in new `requirements-dev.txt`) | Hand-rolled random loop | Shrinking gives minimal counterexamples. It is not shipped in the Lambda package, so there is no cold-start impact. |

## Glossary

| Term | Meaning |
|------|---------|
| Stage result | The `Payload` a stage Lambda returns, stored by `ResultSelector` at `$.stage.result` (or `$.qa.result` for ProductionQA) |
| Check state | One of the six Choice states that read the stage result's `success` |
| Malformed stage result | A stage result where `success` is missing or not a boolean |
| Live definition | The `zappora-sf2-production-v2` definition returned by `DescribeStateMachine` on 2026-12-09 |

## Bug Details

### Bug Condition

A stage Task state completes (no Lambda error), but `$.<resultPath>.result.success` is absent or not a boolean.

```
isBugCondition(stateInput, path):
    v = lookup(stateInput, path)          # path = $.stage.result.success | $.qa.result.success
    return v is MISSING or type(v) != bool
```

Concrete inputs that satisfy it:

| Source | `$.stage.result` |
|--------|------------------|
| `index.handler` on a stage Lambda (observed 16:25Z) | `{"statusCode":404,"headers":{…},"body":"{\"error\": \"No route for  /\"}"}` |
| Handler returns `None` | `null` |
| Handler returns a string / list | `"ok"` / `[]` |
| `success` serialized as string | `{"success":"true"}` |

## Hypothesized Root Cause

Confirmed from `GetExecutionHistory` (events #9 to #12 of `pay-y_UA0sD85lFJ2y0l`) and `DescribeStateMachine`:

- **Primary:** the Choice states have no presence or type guard (`CheckPlanning`, `CheckIR`, `CheckBackend`, `CheckFrontend`, `CheckDeployWeb`, `CheckProductionQA`).
- **Contributing:** the live definition is not in the repository, so the unguarded Choice states could not be reviewed or tested.
- **Contributing (handler):** inside the `except` blocks of `run_stage_handler` / `run_qa_handler`, `resolve_deployment_id(parse_event(event))` can raise again (for example `json.loads` on an invalid `body`). The Lambda then errors. Today the Task `Catch` handles that safely, but the handler contract ("always return `{success: bool}`") is not guaranteed.

## Expected Behavior

- A malformed stage result routes every check state to `MarkMalformedStageResult` (`Error: StageResultMalformed`) and never raises `States.Runtime` (bugfix 2.1, 2.2, 2.3).
- `success: true` advances to the same next state as today. `success: false` routes to `MarkFailed` / `PipelineFailed` (3.1, 3.2).
- Every SF2 stage and QA handler returns a dict with a boolean `success` for any input (2.4).
- The live definition is in the repository, is tested, and has a drift check (2.5, 2.6). Deploying it requires `-Approve` (2.7).

## Architecture

```mermaid
flowchart LR
    T[Task: stage Lambda] -->|Lambda error| C1[Catch States.ALL] --> MF[MarkFailed<br/>PipelineFailed]
    T -->|payload| CH{Check*}
    CH -->|success IsPresent=false| MM[MarkMalformedStageResult<br/>StageResultMalformed]
    CH -->|success IsBoolean=false| MM
    CH -->|success == true| N[Next stage]
    CH -->|Default: success == false| MF
```

## Fix Implementation

### 1. `infra/step-functions/zappora-sf2-production-v2.asl.json` (new)

A copy of the live definition, captured with `DescribeStateMachine` on 2026-12-09. Only the Choice states change, and one Fail state is added.

Guarded Choice template (shown for `CheckPlanning`; same shape for all six, using `$.qa.result.success` for `CheckProductionQA`):

```json
"CheckPlanning": {
  "Type": "Choice",
  "Choices": [
    { "Variable": "$.stage.result.success", "IsPresent": false, "Next": "MarkMalformedStageResult" },
    { "Variable": "$.stage.result.success", "IsBoolean": false, "Next": "MarkMalformedStageResult" },
    { "Variable": "$.stage.result.success", "BooleanEquals": true, "Next": "IRCompile" }
  ],
  "Default": "MarkFailed"
},
"MarkMalformedStageResult": {
  "Type": "Fail",
  "Error": "StageResultMalformed",
  "Cause": "A stage Lambda returned a payload without a boolean 'success'. Check the preceding Check* state in execution history and the stage Lambda handler (config/aws-production.json sf2StageHandlers)."
}
```

Next-state table (must match live; 3.1):

| Choice | Path | Next on true |
|--------|------|--------------|
| CheckPlanning | `$.stage.result.success` | IRCompile |
| CheckIR | `$.stage.result.success` | BackendBuild |
| CheckBackend | `$.stage.result.success` | FrontendBuild |
| CheckFrontend | `$.stage.result.success` | DeployWeb |
| CheckDeployWeb | `$.stage.result.success` | ProductionQA |
| CheckProductionQA | `$.qa.result.success` | MarkSucceeded |

All other states (`ValidatePaymentGate`, `PaymentGateFailed`, `AnnotateDeployment`, six Task states with their `Retry`/`Catch`, `MarkSucceeded`, `MarkFailed`) are copied byte-for-byte from live.

### 2. `zappora-backend/sf2/handlers/base.py` (modify)

- Add `_safe_deployment_id(event) -> str`. It wraps `resolve_deployment_id(parse_event(event))` and returns `"unknown"` on any exception.
- Use it in every `except` block of `run_stage_handler` and `run_qa_handler`.
- In `run_qa_handler`, treat a non-dict `report` as failure: raise `TypeError`, which is caught → `success=False`.
- Signatures and the success paths stay the same.

### 3. `scripts/check_sf2_stage_handlers.py` (extend, read-only)

Add `--check-definition`. It loads the repo ASL file, fetches the live definition with `DescribeStateMachine`, and reports `DRIFT` when the parsed JSON differs. Exits 1 on drift. The existing handler check is unchanged.

### 4. `scripts/deploy-sf2-state-machine.ps1` (new, approval-gated)

- Confirms account `343665659284`.
- Saves the current live definition to `build/zappora-sf2-production-v2.rollback.json`.
- Validates the repo file with `stepfunctions validate-state-machine-definition`.
- Runs `update-state-machine` only when `-Approve` is passed. Otherwise it prints a diff summary and exits 0.

### 5. Docs

- `docs/AWS_INFRASTRUCTURE.md`: point the `zappora-sf2-production-v2` entry at the new ASL file, document `StageResultMalformed`, and add a deploy/rollback SOP.
- `docs/SF2_HYBRID_PLATFORM.md`: note that `sf2-production-deployment-v2.asl.json` is not the live machine.

## Data Models

Stage result contract (unchanged; now enforced at both layers):

```python
class StageResult(TypedDict):
    success: bool              # required, boolean
    deploymentId: str
    summary: dict
    artifactKeys: list[str]
    error: str | None
```

No DynamoDB or S3 schema changes.

## Error Handling

| Situation | Before | After |
|-----------|--------|-------|
| Stage payload lacks `success` | `States.Runtime`, execution dies in Choice | `StageResultMalformed` via `MarkMalformedStageResult` |
| `success` not boolean | `States.Runtime` | `StageResultMalformed` |
| `success == false` | `PipelineFailed` | `PipelineFailed` (unchanged) |
| Lambda raises | Catch → `PipelineFailed` | unchanged |
| Exception inside handler `except` block | Lambda error → Catch | `{success:false, deploymentId:"unknown" or real id}` |

`error` strings in stage results go only to Step Functions history (internal). They are never returned to external API callers.

## Correctness Properties

### Property 1: Stage handler contract

*For any* event (a dict with arbitrary keys, a `body` string that may be invalid JSON, a `Payload` wrapper, missing or present `deploymentId`), and *for any* outcome of `work` / `persist` / `gate_fn` (returns a dict, returns a non-dict, raises any `Exception` subclass), `run_stage_handler` and `run_qa_handler` return a `dict` whose `success` value is a `bool`. `success` is `True` only when `work` and `persist` completed without raising (stage) or `gate_fn` returned a dict with truthy `passed` (QA).

**Validates: Requirements 2.4, 1.4**

## Testing Strategy

### Exploratory (fails on unfixed code)

- `tests/test_sf2_choice_guards.py::test_live_choice_states_are_guarded` loads `zappora-sf2-production-v2.asl.json` (first committed as the unmodified live copy). It asserts that every Choice rule referencing a `*.success` path is preceded by `IsPresent:false` and `IsBoolean:false` rules on that path. **Expected to fail** on the unmodified live copy, which confirms the root cause.
- Property 1 run against the unmodified `base.py` with an event whose `body` is invalid JSON plus a raising `work`. Expected to surface the counterexample where the `except` path re-raises.

### Fix checking (static, example-based)

- Every Choice state with a `success` path has the two guard rules, in order, both targeting `MarkMalformedStageResult` (2.1, 2.2, 2.6).
- `MarkMalformedStageResult` is a `Fail` state with `Error == "StageResultMalformed"` (2.3).
- Every Lambda `FunctionName` in the file is a key of `sf2StageHandlers` (2.5).
- Mutation check: deleting one guard from an in-memory copy makes the guard checker report that state (2.6).

### Preservation checking (static, example-based; pass before and after)

- The next-on-true table equals the one above. Every `Default` is `MarkFailed`. `MarkFailed.Error == "PipelineFailed"` (3.1, 3.2).
- Non-Choice states equal a frozen snapshot of the live definition, `tests/fixtures/zappora-sf2-production-v2.live-20261209.json` (3.3, 3.4, 3.5).
- Existing `tests/test_sf2_stage_handlers.py` and `tests/test_sf2_distributed_asl.py` pass unchanged (3.6, 3.7).

### Property-based

- Library: Hypothesis (pinned in `requirements-dev.txt`), `@settings(max_examples=200)`, with `checkpoint`, `init_pipeline`, `load_context`, `load_state`, `save_qa_report`, `bind_lambda_context` and `_ensure_payment_verified` patched (no AWS calls).
- One test implements Property 1, tagged `Feature: sf2-choice-state-runtime-crash, Property 1: Stage handler contract`.

### Integration (manual, after approval)

- Step Functions `TestState` (no execution, no cost) on each guarded Choice state with inputs `{stage:{result:{success:true}}}`, `{…false}`, the observed 404 body, `{stage:{result:null}}`, and `{stage:{result:{success:"true"}}}`. Expected next states: next stage / `MarkFailed` / `MarkMalformedStageResult` ×3.
- After the ASL deploy, run `check_sf2_stage_handlers.py --check-definition`. Expect no drift.
- A real verification execution (`pay-y_UA0sD85lFJ2y0l-r2`) only with separate user approval, because it invokes Bedrock and Amplify.

### Cost note

The ASL change adds no states to the success path; it only adds rules to existing Choice states. Standard workflow billing is per state transition, so transitions per successful run stay the same (≈ $0.000025 per transition, ~20 transitions per run). `TestState` calls are free. No new AWS resources.
