# Implementation Plan

## Overview

Fix the `Missing the key pk in the item` error on Step 9, then wire the SF2 trigger as EventBridge → SQS → consumer Lambda → SF2. Tasks run in order. Exploration and preservation tests come first, then code, then infrastructure as a template, then approved deploy and live verification.

## Tasks

- [x] 1. Write bug condition exploration tests (must fail on unfixed code)
  - **Property 1: Bug Condition** - Payment table access uses the live schema
  - **Property 2: Bug Condition** - Captured payment produces exactly one SF2 execution
  - **CRITICAL**: These tests MUST FAIL on unfixed code. Do not change the code or the tests to make them pass at this step.
  - Create `tests/test_payment_store.py`. Insert `zappora-backend/` into `sys.path` as the existing tests do, and mock boto3 with `unittest.mock`.
  - Assert that items sent to `put_item` by `save_pending_payment` and `put_payment` contain `pk == "PAYMENT#<payment_id>"` and `sk == "PAYMENT"`.
  - Assert that `update_payment` and `get_by_payment_id_internal` use `Key={"pk": ..., "sk": ...}`.
  - Assert that `get_by_order_id` and `get_by_razorpay_payment_id` use `IndexName` `order-id-index` and `payment-id-index`.
  - Assert that `confirm_and_queue_deploy` and `capture_with_deploy_payload` call `put_events` once with source `zappora.payments` and detail type `SF2DeploymentRequested`, and return no constructed `execution_arn`.
  - Result: 8 tests failed on unfixed code. Counterexamples: no `pk` on items, `Key={'payment_id': ...}`, index names `by-order` / `by-razorpay-payment`, and `put_events` called 0 times.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

- [x] 2. Write preservation tests (must pass on unfixed code)
  - **Property 4: Preservation** - Payment record, verification and idempotency
  - Assert that `_normalize_record` and `build_pending_payment_record` return the same fields.
  - Assert that captured items keep `payment_id`, `razorpay_order_id`, `razorpay_payment_id`, `status` and `deploy_payload`.
  - Assert that without `SF2_TRIGGER_BUS_NAME` the code starts SF2 directly (local development fallback).
  - Assert that `trigger_sf2_for_payment` returns the existing execution when `execution_arn` is set.
  - Assert that HMAC checkout verification accepts a valid signature and that an invalid one raises before any DynamoDB write or event.
  - Result: 7 tests passed on unfixed code.
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [x] 3. Fix payment storage

  - [x] 3.1 Update schema constants
    - `services/payments_schema.py`: `GSI_BY_ORDER = "order-id-index"`, `GSI_BY_RAZORPAY_PAYMENT = "payment-id-index"`, `PK_PREFIX = "PAYMENT#"`, `SK_VALUE = "PAYMENT"`, docstring updated.
    - _Bug_Condition: index query names by-order or by-razorpay-payment_
    - _Requirements: 2.3_

  - [x] 3.2 Add key helpers and route all table access through them
    - `services/payment_store.py`: added `payment_key()` and `with_keys()`. Every `put_item`, `get_item` and `update_item` goes through them.
    - _Bug_Condition: PutItem without pk, or Get/Update key not pk+sk_
    - _Expected_Behavior: pk = "PAYMENT#" + payment_id, sk = "PAYMENT"_
    - _Preservation: normalized record fields unchanged_
    - _Requirements: 2.1, 2.2, 3.1_

  - [x] 3.3 Handle DynamoDB errors in create_order
    - **Property 3: Bug Condition** - Write failures do not leak AWS errors
    - `api/create_order.py` catches `(RuntimeError, ClientError)` and logs only the error type and code through the module's `_log` helper.
    - Added `tests/test_create_order_payment_save.py`.
    - _Requirements: 2.9_

  - [x] 3.4 Update operator scripts
    - `scripts/retry-failed-sf2-execution.py` and `scripts/retrigger_stuck_sf2.py` now use `pk`/`sk`. The retry script also uses `payment-id-index`.
    - _Requirements: 2.2_

- [x] 4. Publish the EventBridge event after payment confirmation

  - [x] 4.1 Replace the SQS send with an EventBridge publish
    - `_queue_sf2_deploy` calls `emit_sf2_deployment_requested` with a small payload summary. The full `deploy_payload` stays in DynamoDB, which keeps the event under the 256 KB limit.
    - It returns `execution_arn: None` until SF2 starts. `routes_deploy` status polling already rebuilds the ARN from `deploymentId` and reports `queued` until the execution exists.
    - Without `SF2_TRIGGER_BUS_NAME`, or if `PutEvents` fails, it falls back to `trigger_sf2_for_payment`.
    - _Bug_Condition: captured payment with no SF2 execution started_
    - _Expected_Behavior: one SF2DeploymentRequested event per verified capture_
    - _Preservation: HMAC verification and status lifecycle unchanged_
    - _Requirements: 2.4, 2.8, 3.2, 3.3, 3.7_

  - [x] 4.2 Write the SQS consumer
    - Added `zappora-backend/sf2_queue_consumer.py`. It reads the EventBridge envelope (and the legacy `payment_id` message shape), loads the record, and calls `trigger_sf2_for_payment`.
    - Change from the design: a missing record and a record that is not startable are retried, because they can be a brief read-after-write race. After 3 receives they go to the DLQ and raise the alarm. Only a malformed body is dropped.
    - Added `tests/test_sf2_queue_consumer.py` (7 cases, including a duplicate-delivery test that uses the real `trigger_sf2_for_payment`).
    - _Requirements: 2.6, 2.7_

  - [x] 4.3 Verify the exploration tests now pass
    - **Property 1: Expected Behavior** - Payment table access uses the live schema
    - **Property 2: Expected Behavior** - Captured payment produces exactly one SF2 execution
    - All 8 pass without changes to the tests.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.6, 2.7, 2.8_

  - [x] 4.4 Verify the preservation tests still pass
    - **Property 4: Preservation** - Payment record, verification and idempotency
    - All 7 still pass.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [x] 5. Add the trigger infrastructure template
  - Added `infra/cdk/sf2-payment-trigger.yaml`. It references the existing bus, queue, DLQ (`zappora-sf2-deploy-dlq`, already attached with `maxReceiveCount` 3, 14-day retention), consumer Lambda, state machine and table.
  - It creates:
    - rule `zappora-sf2-payment-captured`, targeting the queue with a target DLQ and retry policy;
    - a queue policy scoped to the rule ARN;
    - `zappora-sf2-consumer-role` with no `*` resources;
    - the event source mapping (batch 5, `ReportBatchItemFailures`, max concurrency 5);
    - alarms for DLQ depth and rule failed invocations.
  - `ValidateTemplate` passed. It requires `CAPABILITY_NAMED_IAM`.
  - Not done here: scoping the shared `zappora-lambda-execution-role`. It has broad managed policies (DynamoDB, SQS, Step Functions, EventBridge, S3 and Bedrock full access) that many routes depend on.
  - _Requirements: 2.5, 2.6_

- [x] 6. Checkpoint - full test suite and docs
  - The test suite was run per module with `unittest` (pytest is not installed). The only changes from the baseline are the 3 new modules, all passing (23 tests). Pre-existing failures are unchanged: 9 failing modules and 2 that time out.
  - Docs updated: `docs/AWS_INFRASTRUCTURE.md` (trigger chain, queue, Lambda, gaps table), `docs/DATABASE.md` and `docs/DYNAMODB_KEY_AUDIT.md` (`pk`/`sk`, live index names).
  - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7_

- [ ] 7. Deploy and verify live (requires explicit approval for each step)
  - Confirm the account is `343665659284` in `us-east-1` before each step.
  - Set `SF2_STATE_MACHINE_ARN_V2=arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2` on `zappora-platform-api` and `zappora-sf2-trigger`. Without it the v2 start resolves to the non-existent `sf2-production-deployment-v2` (verified by simulation).
  - Confirm that the Lambda package includes `setuptools`, because `razorpay==1.4.1` imports `pkg_resources`.
  - Deploy `infra/cdk/sf2-payment-trigger.yaml` with `CAPABILITY_NAMED_IAM`.
  - Package the backend into `zappora-sf2-trigger`. Set its handler to `sf2_queue_consumer.handler`, its timeout to 30 s, and its role to the `ConsumerRoleArn` output.
  - Deploy `zappora-platform-api` with the code fix. Confirm that `SF2_TRIGGER_BUS_NAME`, `PAYMENTS_TABLE`, `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` and `RAZORPAY_WEBHOOK_SECRET` are set, without printing secret values.
  - Confirm that the Razorpay dashboard webhook points to `POST /webhooks/razorpay` on the platform API.
  - Run a Razorpay test-mode payment on Step 9, then confirm each of the following:
    - The payment item has `pk`, `sk`, `razorpay_payment_id` and `status=captured`.
    - The rule matched one event.
    - The queue received and deleted one message.
    - Execution `pay-<id>` is `RUNNING`.
    - The payment has a real `execution_arn`.
    - The DLQ is empty.
  - Replay the webhook and confirm that no second execution starts.
  - _Requirements: 2.2, 2.4, 2.5, 2.6, 2.7_

## Notes

- Tasks 1 to 6 made no AWS changes. All AWS calls were read-only (describe, list, validate).
- `zappora-onboarding` (`user_id` key vs. `workspace_id` write) and `zappora-tenant-data` (`entity_id` key vs. `entity_sk` write) have the same kind of mismatch. They are out of scope here and will likely be the next failures in the deploy flow.
- The state machine name guard in `step_functions_service.start_production_deployment` only accepts names containing `sf2-production-deployment-v2`. With the env fix it falls back to `production_state_machine_arn()`, which resolves correctly, but that depends on two env vars agreeing. Worth cleaning up separately.
- Tests mock all AWS calls and use no real Razorpay credentials.
- Estimated trigger cost at about 100 deploys a month is under $0.20 a month.
