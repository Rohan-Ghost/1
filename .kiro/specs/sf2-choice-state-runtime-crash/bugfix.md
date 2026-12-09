# Bugfix Requirements Document

## Introduction

Execution `pay-y_UA0sD85lFJ2y0l` of the live state machine `zappora-sf2-production-v2` (account `343665659284`, `us-east-1`) failed at 2026-12-09T16:25:03Z with:

> `States.Runtime` — An error occurred while executing the state 'CheckPlanning' (entered at the event id #11). Invalid path '$.stage.result.success': The choice state's condition path references an invalid value.

The retry `pay-y_UA0sD85lFJ2y0l-r1` failed at 16:54:53Z with `PipelineFailed` / "One or more SF2 pipeline stages failed".

Root cause analysis (from `GetExecutionHistory` of both executions):

- **Trigger 1 (execution `pay-y_UA0sD85lFJ2y0l`):** `zappora-sf2-stage-planning` was configured with `index.handler` (the platform HTTP router). It returned `{"statusCode":404,"body":"{\"error\": \"No route for  /\"}"}`. That payload has no `success` key, so `CheckPlanning` hit an invalid path and the execution crashed with `States.Runtime`. The execution never reached `MarkFailed`, and no failure checkpoint was written for the deployment.
- **Trigger 2 (execution `-r1`):** the handler was correct, but Planning returned `{"success":false,"error":"'str' object does not support item assignment"}` because agent JSON output was a string. The execution routed correctly to `MarkFailed`.
- Both triggers are already fixed and deployed: commits `66204b3` and `774763b`, and all six stage Lambdas were updated at 2026-12-09T18:38Z with the correct `sf2.handlers.*` handlers. No execution has run since that deploy.
- **Residual defect (this bugfix):** all six live Choice states (`CheckPlanning`, `CheckIR`, `CheckBackend`, `CheckFrontend`, `CheckDeployWeb`, `CheckProductionQA`) read `$.stage.result.success` or `$.qa.result.success` without an `IsPresent` guard. Any future stage payload without a boolean `success` crashes the execution with `States.Runtime` instead of failing through `MarkFailed`. Such payloads come from a wrong handler, a handler that returns `null`, a non-dict return, or an unhandled code path.
- **Contributing defect:** the definition of `zappora-sf2-production-v2` is not in the repository. `infra/step-functions/sf2-production-deployment-v2.asl.json` describes a different 15-state machine, `sf2-production-deployment-v2`, which does not exist in the account. Nothing in the repo can be reviewed or tested against the live Choice states.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a stage Lambda invoked by `zappora-sf2-production-v2` returns a payload without a `success` key (e.g. an HTTP 404 response body from `index.handler`) THEN the system crashes the execution in the following Choice state with `States.Runtime` "Invalid path '$.stage.result.success'"

1.2 WHEN a stage Lambda returns a payload whose `success` value is not a boolean (e.g. `null` or the string `"true"`) THEN the system crashes the execution with `States.Runtime` instead of routing to `MarkFailed`

1.3 WHEN an execution crashes in a Choice state with `States.Runtime` THEN the system ends the execution without passing through `MarkFailed`, and the error does not identify which stage returned the malformed payload

1.4 WHEN a stage handler function returns a value that is not a dict, or a dict without a boolean `success` (outside the `stage_response` paths) THEN the system passes that value unchanged to Step Functions

1.5 WHEN an engineer looks for the live `zappora-sf2-production-v2` definition in the repository THEN the system has no matching ASL file. Only `sf2-production-deployment-v2.asl.json` exists, and it targets Lambda names (`sf2-stage-planning`, …) that the live machine does not use

1.6 WHEN tests run THEN the system has no test that fails if a Choice state of `zappora-sf2-production-v2` reads `success` without first checking that it is present and boolean

### Expected Behavior (Correct)

2.1 WHEN a stage Lambda returns a payload without a `success` key THEN the system SHALL route the execution from the Choice state to a failure path that ends in `MarkFailed` without raising `States.Runtime`

2.2 WHEN a stage Lambda returns a payload whose `success` value is not a boolean THEN the system SHALL route the execution to the failure path that ends in `MarkFailed`

2.3 WHEN an execution fails because a stage returned a malformed payload THEN the system SHALL end with a Fail state whose error identifies a malformed stage result (distinct from `PipelineFailed`), so the stage can be identified from the execution history

2.4 WHEN any SF2 stage or QA handler registered in `sf2StageHandlers` completes, raises, or returns a non-conforming value THEN the system SHALL return a dict containing a boolean `success` key to Step Functions

2.5 WHEN the repository is inspected THEN the system SHALL contain the live `zappora-sf2-production-v2` definition as an ASL file whose Lambda `FunctionName` values match `config/aws-production.json` `sf2StageHandlers` keys

2.6 WHEN tests run THEN the system SHALL fail if any Choice state in the `zappora-sf2-production-v2` ASL file evaluates a `success` path without an `IsPresent` and `IsBoolean` guard on that same path

2.7 WHEN the hardened ASL is ready for production THEN the system SHALL require explicit user approval before `update-state-machine` is run against `zappora-sf2-production-v2`

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a stage returns `{"success": true, ...}` THEN the system SHALL CONTINUE TO advance to the same next state as today (`CheckPlanning` → `IRCompile`, `CheckIR` → `BackendBuild`, `CheckBackend` → `FrontendBuild`, `CheckFrontend` → `DeployWeb`, `CheckDeployWeb` → `ProductionQA`, `CheckProductionQA` → `MarkSucceeded`)

3.2 WHEN a stage returns `{"success": false, ...}` THEN the system SHALL CONTINUE TO route to `MarkFailed` with error `PipelineFailed`

3.3 WHEN a stage Lambda invocation raises an error THEN the system SHALL CONTINUE TO retry `Lambda.ServiceException` and `Lambda.TooManyRequestsException` (3 attempts, backoff 2) and catch `States.ALL` into `$.error` → `MarkFailed`

3.4 WHEN an execution starts THEN the system SHALL CONTINUE TO enforce `ValidatePaymentGate` with the same five allowed conditions, and route all other input to `PaymentGateFailed`

3.5 WHEN `AnnotateDeployment` runs THEN the system SHALL CONTINUE TO set `deploymentId` from `$$.Execution.Name` and pass `pipelineVersion`, `source`, and `project` unchanged

3.6 WHEN the platform Lambda `zappora-platform-api` receives an HTTP API event THEN the system SHALL CONTINUE TO route it through `router.py` unchanged

3.7 WHEN `tests/test_sf2_distributed_asl.py` runs against `sf2-production-deployment-v2.asl.json` THEN the system SHALL CONTINUE TO pass
