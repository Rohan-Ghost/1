# Bugfix Requirements Document

## Introduction

Execution `pay-y_UA0sD85lFJ2y0l` of the live state machine `zappora-sf2-production-v2` (account `343665659284`, `us-east-1`) failed at 2026-12-09T16:25:03Z with:

> `States.Runtime` â€” An error occurred while executing the state 'CheckPlanning' (entered at the event id #11). Invalid path '$.stage.result.success': The choice state's condition path references an invalid value.

The retry `pay-y_UA0sD85lFJ2y0l-r1` failed at 16:54:53Z with `PipelineFailed` / "One or more SF2 pipeline stages failed".

Root cause analysis (from `GetExecutionHistory` of both executions):

- **Trigger 1 (execution `pay-y_UA0sD85lFJ2y0l`):** `zappora-sf2-stage-planning` was configured with `index.handler` (the platform HTTP router). It returned `{"statusCode":404,"body":"{\"error\": \"No route for  /\"}"}`. That payload has no `success` key, so `CheckPlanning` hit an invalid path and the execution crashed with `States.Runtime`. The execution never reached `MarkFailed`, and no failure checkpoint was written for the deployment.
- **Trigger 2 (execution `-r1`):** the handler was correct, but Planning returned `{"success":false,"error":"'str' object does not support item assignment"}` because agent JSON output was a string. The execution routed correctly to `MarkFailed`.
- Both triggers are already fixed and deployed: commits `66204b3` and `774763b`, and all six stage Lambdas were updated at 2026-12-09T18:38Z with the correct `sf2.handlers.*` handlers. No execution has run since that deploy.
- **Residual defect (this bugfix):** all six live Choice states (`CheckPlanning`, `CheckIR`, `CheckBackend`, `CheckFrontend`, `CheckDeployWeb`, `CheckProductionQA`) read `$.stage.result.success` or `$.qa.result.success` without an `IsPresent` guard. Any future stage payload without a boolean `success` crashes the execution with `States.Runtime` instead of failing through `MarkFailed`. Such payloads come from a wrong handler, a handler that returns `null`, a non-dict return, or an unhandled code path.
- **Contributing defect:** the definition of `zappora-sf2-production-v2` is not in the repository. `infra/step-functions/sf2-production-deployment-v2.asl.json` describes a different 15-state machine, `sf2-production-deployment-v2`, which does not exist in the account. Nothing in the repo can be reviewed or tested against the live Choice states.

### Addendum: execution `10582f5b-16cb-4f56-aeae-bc69401243e6` (2026-12-11)

After the ASL guards (2026-12-11T12:47Z) and a handler-code update to the six `zappora-sf2-*` stage Lambdas (14:16Z to 14:17Z), a new execution failed at 15:05:00Z with `PipelineFailed` / "One or more SF2 pipeline stages failed". The Choice-state guards and the handler contract worked as designed. The failure came from the deployment artifact.

Root cause analysis (from `GetExecutionHistory`, `DescribeStateMachine`, and inspection of the deployed zip `build/sf2-pkg-20261211185437/lambda-distributed.zip`):

- `Planning` ran in about 5 seconds and returned `{"success": false, "error": "plan-architecture.json not found. Bundle config/plan-architecture.json into the Lambda package or set PLAN_ARCHITECTURE_CONFIG."}`. `CheckPlanning` saw a boolean `false` and took `Default` to `MarkFailed`. This is the intended routing for `success:false`.
- **Cause 1, missing config:** the zip was assembled by hand and has no `config/plan-architecture.json`. The `config` folder in the build tree held only `zappora-platform-admin.json`, copied from `zappora-backend/config`. `sf2/plan_architecture.py` reads the file from `/var/task/config/`. `scripts/build_lambda_package.py` copies it from the repository-root `config/`, but that builder was not used.
- **Cause 2, wrong-platform binaries (latent, would fail next):** the hand build ran pip with the Windows host interpreter (Python 3.14). The zip contains 8 Windows `.pyd` files, including `cryptography/hazmat/bindings/_rust.pyd`, and no Linux `.so` files. On Lambda (`python3.12`, Linux) any stage that imports `cryptography`, `jose`, or `_cffi_backend` fails with `Runtime.ImportModuleError`. This is the Step 9 outage class that `build_lambda_package.py` was written to prevent.
- **Cause 3, packaging noise:** the zip has 3,021 entries under a stale nested `package\` prefix (old code, without the handler fix) and uses backslash path separators. It is 138 MB, against about 20 MB for the platform package built by the builder.
- **Cause 4, no post-deploy check:** the only verification run was handler-to-module mapping tests and a code-size comparison. Nothing invoked a deployed stage Lambda, so the defect surfaced on a real execution.
- **Redrive at 2026-12-11T17:31:59Z is not a retry of the work:** the execution ended in the `MarkFailed` Fail state. Redriving it produced `ExecutionRedriven` (event 15) and `ExecutionFailed` (event 16) 63 ms later. No state was re-entered and no stage Lambda was invoked (the Planning log's last event is still 15:05Z). The six Lambdas still have the original defective package (`CodeSha256` `Djy2PMp6â€¦`, handler settings unchanged), so the redrive proved nothing about any fix. A new execution is required to test a fix.
- **Contributing, diagnosability:** `MarkFailed` has a static `Cause`. The real reason is visible only by opening the `Planning` exit event, so the console message gave no hint of the missing file.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a stage Lambda invoked by `zappora-sf2-production-v2` returns a payload without a `success` key (e.g. an HTTP 404 response body from `index.handler`) THEN the system crashes the execution in the following Choice state with `States.Runtime` "Invalid path '$.stage.result.success'"

1.2 WHEN a stage Lambda returns a payload whose `success` value is not a boolean (e.g. `null` or the string `"true"`) THEN the system crashes the execution with `States.Runtime` instead of routing to `MarkFailed`

1.3 WHEN an execution crashes in a Choice state with `States.Runtime` THEN the system ends the execution without passing through `MarkFailed`, and the error does not identify which stage returned the malformed payload

1.4 WHEN a stage handler function returns a value that is not a dict, or a dict without a boolean `success` (outside the `stage_response` paths) THEN the system passes that value unchanged to Step Functions

1.5 WHEN an engineer looks for the live `zappora-sf2-production-v2` definition in the repository THEN the system has no matching ASL file. Only `sf2-production-deployment-v2.asl.json` exists, and it targets Lambda names (`sf2-stage-planning`, â€¦) that the live machine does not use

1.6 WHEN tests run THEN the system has no test that fails if a Choice state of `zappora-sf2-production-v2` reads `success` without first checking that it is present and boolean

1.7 WHEN the six `zappora-sf2-*` stage Lambdas are updated from a package that lacks `config/plan-architecture.json` THEN the system lets the deploy succeed, and the Planning stage returns `success:false` with "plan-architecture.json not found" on the first real execution (execution `10582f5b-â€¦`)

1.8 WHEN a Lambda package is built outside `scripts/build_lambda_package.py` on a Windows host THEN the system accepts a zip that contains Windows `.pyd` binaries and no Linux `.so` files, a nested `package\` prefix, and backslash path separators, and the Lambda would fail with `Runtime.ImportModuleError` in any stage that imports `cryptography`, `jose`, or `_cffi_backend`

1.9 WHEN `validate_package` runs THEN the system does not check for `config/plan-architecture.json`, for the handler modules named in `sf2StageHandlers`, for a nested `package` or `package-distributed` directory, for Linux compiled dependencies, or for backslash entry names in the written zip

1.10 WHEN stage Lambdas are deployed THEN the system has no step that confirms the deployed `CodeSha256` equals the built artifact, or that invokes each stage Lambda to confirm its handler imports and returns a boolean `success`

1.11 WHEN a stage returns `{"success": false, "error": "<text>"}` THEN the system ends the execution in `MarkFailed` with the static `Cause` "One or more SF2 pipeline stages failed", and the stage `error` text is visible only in the stage state's exit event

1.12 WHEN an execution that ended in `MarkFailed` is redriven THEN the system ends it again with the same `PipelineFailed` error within milliseconds, without re-running any stage Lambda, and the console shows a second failure that looks like the fix did not work

### Expected Behavior (Correct)

2.1 WHEN a stage Lambda returns a payload without a `success` key THEN the system SHALL route the execution from the Choice state to a failure path that ends in `MarkFailed` without raising `States.Runtime`

2.2 WHEN a stage Lambda returns a payload whose `success` value is not a boolean THEN the system SHALL route the execution to the failure path that ends in `MarkFailed`

2.3 WHEN an execution fails because a stage returned a malformed payload THEN the system SHALL end with a Fail state whose error identifies a malformed stage result (distinct from `PipelineFailed`), so the stage can be identified from the execution history

2.4 WHEN any SF2 stage or QA handler registered in `sf2StageHandlers` completes, raises, or returns a non-conforming value THEN the system SHALL return a dict containing a boolean `success` key to Step Functions

2.5 WHEN the repository is inspected THEN the system SHALL contain the live `zappora-sf2-production-v2` definition as an ASL file whose Lambda `FunctionName` values match `config/aws-production.json` `sf2StageHandlers` keys

2.6 WHEN tests run THEN the system SHALL fail if any Choice state in the `zappora-sf2-production-v2` ASL file evaluates a `success` path without an `IsPresent` and `IsBoolean` guard on that same path

2.7 WHEN the hardened ASL is ready for production THEN the system SHALL require explicit user approval before `update-state-machine` is run against `zappora-sf2-production-v2`

2.8 WHEN a Lambda package is built for the SF2 stage Lambdas THEN the system SHALL include `config/plan-architecture.json` and the module file of every handler listed in `sf2StageHandlers`

2.9 WHEN a Lambda package is built THEN the system SHALL contain Linux compiled dependencies (`.so`), no Windows binaries, no nested `package` or `package-distributed` directory, and only forward-slash entry names

2.10 WHEN `validate_package` or the zip writer detects any defect from 2.8 or 2.9 THEN the system SHALL raise `RuntimeError` naming each defect and SHALL NOT write or return a deployable zip

2.11 WHEN stage Lambdas are updated THEN the system SHALL confirm that the deployed `CodeSha256` of each of the six functions equals the SHA256 of the built artifact, and SHALL report any mismatch

2.12 WHEN stage Lambdas are updated THEN the system SHALL invoke each of the six functions with an empty event and report a failure if the invocation returns a `FunctionError` (including `Runtime.ImportModuleError`), a non-dict payload, or a payload whose `success` is not a boolean

2.13 WHEN a stage returns `success:false` with a string `error` THEN the system SHALL end the execution with Error `PipelineFailed` and a `Cause` that contains the stage `error` text, truncated to at most 1000 characters

2.14 WHEN a stage returns `success:false` and `error` is missing or not a string THEN the system SHALL end the execution with Error `PipelineFailed` and the static `Cause`, without raising `States.Runtime`

2.15 WHEN a fix to a stage Lambda or the state machine is verified THEN the system SHALL use `verify_sf2_stage_lambdas.py` and a new execution with a new name, and the documented SOP SHALL state that redriving an execution that ended in a Fail state does not re-run stages and is not verification

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a stage returns `{"success": true, ...}` THEN the system SHALL CONTINUE TO advance to the same next state as today (`CheckPlanning` â†’ `IRCompile`, `CheckIR` â†’ `BackendBuild`, `CheckBackend` â†’ `FrontendBuild`, `CheckFrontend` â†’ `DeployWeb`, `CheckDeployWeb` â†’ `ProductionQA`, `CheckProductionQA` â†’ `MarkSucceeded`)

3.2 WHEN a stage returns `{"success": false, ...}` THEN the system SHALL CONTINUE TO route to `MarkFailed` with error `PipelineFailed`

3.3 WHEN a stage Lambda invocation raises an error THEN the system SHALL CONTINUE TO retry `Lambda.ServiceException` and `Lambda.TooManyRequestsException` (3 attempts, backoff 2) and catch `States.ALL` into `$.error` â†’ `MarkFailed`

3.4 WHEN an execution starts THEN the system SHALL CONTINUE TO enforce `ValidatePaymentGate` with the same five allowed conditions, and route all other input to `PaymentGateFailed`

3.5 WHEN `AnnotateDeployment` runs THEN the system SHALL CONTINUE TO set `deploymentId` from `$$.Execution.Name` and pass `pipelineVersion`, `source`, and `project` unchanged

3.6 WHEN the platform Lambda `zappora-platform-api` receives an HTTP API event THEN the system SHALL CONTINUE TO route it through `router.py` unchanged

3.7 WHEN `tests/test_sf2_distributed_asl.py` runs against `sf2-production-deployment-v2.asl.json` THEN the system SHALL CONTINUE TO pass

3.8 WHEN the platform package is built with `scripts/build_lambda_package.py` and the existing `tests/test_build_lambda_package.py` cases run THEN the system SHALL CONTINUE TO pass them and SHALL CONTINUE TO build `zappora-platform-api` with the same contents

3.9 WHEN a stage returns `success:false` THEN the system SHALL CONTINUE TO end with Error `PipelineFailed`

3.10 WHEN any SF2 stage or QA handler receives any input THEN the system SHALL CONTINUE TO return a dict with a boolean `success` (Property 1)
