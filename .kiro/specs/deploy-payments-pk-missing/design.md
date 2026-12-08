# Design Document

## Overview

This fix has two parts.

1. **Payment storage.** Make `services/payment_store.py` match the live `zappora-payments` schema: `pk`/`sk` keys and the indexes `order-id-index` and `payment-id-index`. This removes the `Missing the key pk in the item` error on Step 9.
2. **SF2 trigger.** Build a production trigger chain that uses EventBridge and SQS together. After the payment is verified and stored, the platform Lambda publishes an `SF2DeploymentRequested` event. An EventBridge rule sends the event to SQS. A consumer Lambda reads SQS and starts `zappora-sf2-production-v2`.

### Key decisions

- **Chain EventBridge into SQS, not two parallel paths.** If EventBridge and SQS each triggered SF2 independently, every payment would produce two start attempts. Chaining gives one path: EventBridge decouples the producer and allows more subscribers later (notifications, analytics). SQS adds buffering, retries, concurrency control and a dead-letter queue in front of SF2.
- **Reuse existing pieces.** The publisher `emit_sf2_deployment_requested`, the bus `zappora-sf2-trigger`, the queue `zappora-sf2-deploy-queue`, the Lambda `zappora-sf2-trigger` and the idempotent starter `trigger_sf2_for_payment` already exist. The fix wires them together. It adds one consumer module and one CloudFormation template.
- **Keep the queue standard (not FIFO).** The existing queue is standard. Duplicate delivery is handled by idempotency, because SF2 execution names are unique per state machine (`pay-<razorpay_payment_id[-16:]>`) and `trigger_sf2_for_payment` checks for an existing execution first. FIFO would add ordering that this flow does not need, and EventBridge would then need a message group id.
- **Code adapter for keys, no table recreate.** Every access goes through `payment_key()` / `with_keys()`, so one module owns the key layout and the empty table stays as it is.
- **Infrastructure as a CloudFormation template.** The repo's infrastructure is CloudFormation YAML in `infra/cdk/`. The new rule, DLQ, queue policy, event source mapping and IAM permissions go in `infra/cdk/sf2-payment-trigger.yaml`. It references the existing bus, queue and Lambdas by parameter and does not recreate them.
- **No deploy without approval.** Template deployment, Lambda handler changes and code deploys are listed as tasks that need explicit approval.

## Glossary

- **Bug_Condition (C)**: Either (a) a request to `zappora-payments` that uses `payment_id` as the key or the index names `by-order` / `by-razorpay-payment`, or (b) a captured payment with a `deploy_payload` for which no SF2 execution is started.
- **Property (P)**: Payment requests use `pk`/`sk` and the live index names, and each captured payment leads to exactly one SF2 execution through EventBridge → SQS → consumer.
- **Preservation**: Record shape, HMAC verification, status lifecycle, idempotency and other tables stay unchanged.
- **`payment_key(payment_id)`**: Returns `{"pk": "PAYMENT#<payment_id>", "sk": "PAYMENT"}`.
- **`with_keys(item)`**: Returns a copy of `item` with `pk` and `sk` added from `item["payment_id"]`.
- **Publisher**: `emit_sf2_deployment_requested` in `services/eventbridge_service.py`.
- **Consumer**: New module `zappora-backend/sf2_queue_consumer.py`, deployed as the handler of the existing `zappora-sf2-trigger` Lambda.

## Bug Details

### Bug Condition

```
FUNCTION isBugCondition(input)
  INPUT: input, a DynamoDB request to zappora-payments OR a captured payment record
  OUTPUT: boolean

  IF input is a DynamoDB request
     RETURN (input.operation = PutItem AND "pk" NOT IN input.item)
         OR (input.operation IN {GetItem, UpdateItem} AND keys(input.key) != {pk, sk})
         OR (input.operation = Query AND input.indexName IN {"by-order", "by-razorpay-payment"})
  IF input is a captured payment record with deploy_payload
     RETURN count(SF2 executions started for input.payment_id) != 1
  RETURN false
END FUNCTION
```

### Examples

- Deploy Now on Step 9: `save_pending_payment` sends an item with only `payment_id`, and DynamoDB returns `Missing the key pk in the item`. Expected: the item is stored with `pk`, `sk` and `payment_id`.
- Webhook update: `update_payment("pay_abc", ...)` sends `Key={"payment_id": "pay_abc"}`, and DynamoDB rejects the key. Expected: `Key={"pk": "PAYMENT#pay_abc", "sk": "PAYMENT"}`.
- Captured payment today: a message goes to `zappora-sf2-deploy-queue`, nothing reads it, and the wizard shows a constructed execution ARN. Expected: one real execution `pay-<id>` starts, and its ARN is linked to the payment.
- The same webhook arrives twice: expected one execution, and the second delivery returns the existing execution.

## Expected Behavior

### Trigger flow

```mermaid
sequenceDiagram
    participant W as Wizard (Step 9)
    participant API as zappora-platform-api
    participant RZ as Razorpay (test mode)
    participant DB as zappora-payments
    participant EB as EventBridge bus zappora-sf2-trigger
    participant Q as SQS zappora-sf2-deploy-queue
    participant C as zappora-sf2-trigger (consumer)
    participant SF as SF2 zappora-sf2-production-v2

    W->>API: POST /payments/create-order
    API->>RZ: Create order
    API->>DB: Put pending payment (pk/sk)
    W->>RZ: Checkout
    RZ-->>W: razorpay_payment_id + signature
    W->>API: POST /api/v1/deploy (payment + signature)
    API->>API: Verify HMAC signature
    API->>DB: Store captured + razorpay_payment_id + deploy_payload
    API->>EB: PutEvents SF2DeploymentRequested
    API-->>W: 202 queued (no fabricated ARN)
    EB->>Q: Rule delivers event
    Q->>C: Event source mapping (batch)
    C->>DB: Get payment by pk/sk
    C->>SF: StartExecution pay-<id> (idempotent)
    C->>DB: Link execution ARN
    Note over RZ,API: Webhook POST /webhooks/razorpay follows the same verify → store → publish path
```

### Preservation Requirements

**Unchanged behaviors:**
- `_normalize_record` and `build_pending_payment_record` return the same fields.
- HMAC verification still runs before any write or event.
- Status lifecycle and `should_start_sf2` rules are unchanged.
- `trigger_sf2_for_payment` still returns the existing execution when one exists.
- When `SF2_TRIGGER_BUS_NAME` is unset, local development still starts SF2 directly.
- Other tables and routes are untouched.

**Scope:** `payment_store.py`, `payments_schema.py`, `create_order.py`, the new consumer module, the new template, and two operator scripts.

## Hypothesized Root Cause

All items below were confirmed against the live account or the code.

1. **Key schema drift.** The table uses `pk`/`sk`, but the code and `payments_schema.py` assume `payment_id`.
2. **Index name drift.** The table has `order-id-index` and `payment-id-index`. The code uses `by-order` and `by-razorpay-payment`.
3. **Trigger never wired.** The bus has no rules, the queue has no event source mapping, the table has no stream, and there is no pipe. Nothing calls the publisher.
4. **Consumer cannot read SQS or EventBridge.** `sf2_trigger.handler` only parses DynamoDB stream records, and the Lambda's configured handler is `index.handler`.
5. **Fabricated status.** `_queue_sf2_deploy` builds an execution ARN without starting an execution.
6. **Narrow exception handling.** `create_order` catches only `RuntimeError`.

One assumption is not yet verified: that the Razorpay dashboard webhook points to `POST /webhooks/razorpay` on the platform API and that `RAZORPAY_WEBHOOK_SECRET` matches. The checkout-verify path works without the webhook, and the webhook acts as a backup. Verify this during live testing.

## Fix Implementation

### Changes Required

**File**: `zappora-backend/services/payments_schema.py`
- Set `GSI_BY_ORDER = "order-id-index"` and `GSI_BY_RAZORPAY_PAYMENT = "payment-id-index"`.
- Add `PK_PREFIX = "PAYMENT#"` and `SK_VALUE = "PAYMENT"`, and update the docstring.

**File**: `zappora-backend/services/payment_store.py`
- Add `payment_key()` and `with_keys()`. Both raise `ValueError` when `payment_id` is empty.
- Route every `put_item` through `with_keys()`, and every `get_item` / `update_item` through `payment_key()`.
- Replace the SQS send in `_queue_sf2_deploy` with a call to `emit_sf2_deployment_requested(...)`. Return `{"queued": True, "deployment_id": execution_name, "execution_arn": None, "event_id": ...}`.
- When `SF2_TRIGGER_BUS_NAME` is unset, keep the direct `trigger_sf2_for_payment` fallback.
- If `PutEvents` fails, log the error and fall back to `trigger_sf2_for_payment`, so a paid customer is not left without a deployment.

**File**: `zappora-backend/services/eventbridge_service.py`
- No contract change. The event detail includes `paymentId`, `razorpayPaymentId` and `executionName`. `sfPayload` stays in the event for observability. The consumer still reads the stored `deploy_payload` from DynamoDB as the source of truth, because the payload must stay under the 256 KB event size limit.

**File (new)**: `zappora-backend/sf2_queue_consumer.py`
- `handler(event, context)` loops over SQS `Records`. For each record it parses the body, which is the EventBridge envelope, and reads `detail.paymentId`.
- It loads the record with `get_by_payment_id_internal`, then calls `trigger_sf2_for_payment(record, trigger="eventbridge_sqs")`.
- It returns `{"batchItemFailures": [...]}` for failed message ids, so only those messages are retried and others are not redelivered.
- A missing payment record or a malformed body is logged and treated as permanent, so the message is not retried forever. Throttling or Step Functions errors are retried.
- Logs are structured JSON with `payment_id` and `execution_name`. Tokens and payloads are not logged.

**File**: `zappora-backend/api/create_order.py`
- Catch `(RuntimeError, ClientError)` around `_save_pending_payment` and log with `logger.exception`. The caller sees no AWS text.

**File (new)**: `infra/cdk/sf2-payment-trigger.yaml` (CloudFormation)
- Parameters: bus name (`zappora-sf2-trigger`), queue ARN and URL (`zappora-sf2-deploy-queue`), consumer function name (`zappora-sf2-trigger`), platform function name (`zappora-platform-api`), state machine ARN (`zappora-sf2-production-v2`), payments table ARN.
- `AWS::SQS::Queue` `zappora-sf2-deploy-dlq`, with 14-day retention.
- A redrive policy on the main queue: `maxReceiveCount` 5. The existing queue is not in a stack, so the template documents a one-time `SetQueueAttributes` instead of taking over the queue.
- `AWS::Events::Rule` `zappora-sf2-payment-captured` on the bus. Pattern: `source: ["zappora.payments"]`, `detail-type: ["SF2DeploymentRequested"]`. Target: the SQS queue, with a target-level DLQ and retry policy.
- `AWS::SQS::QueuePolicy` that allows `events.amazonaws.com` to `sqs:SendMessage`, only when the source ARN is that rule.
- `AWS::Lambda::EventSourceMapping` from the queue to the consumer. Batch size 5, `ReportBatchItemFailures` on, and maximum concurrency 5, to protect SF2 and Bedrock quotas.
- IAM:
  - Platform role: `events:PutEvents` on the bus ARN only.
  - Consumer role: `sqs:ReceiveMessage`, `sqs:DeleteMessage` and `sqs:GetQueueAttributes` on the queue; `states:StartExecution` on the state machine; `states:DescribeExecution` on its executions; `dynamodb:GetItem` and `dynamodb:UpdateItem` on the payments table.
  - No `*` resources.
- CloudWatch alarm on DLQ `ApproximateNumberOfMessagesVisible > 0`.
- Queue visibility timeout (300 s) stays at least 6 times the consumer timeout. Set the consumer timeout to 30 s or less.

**Lambda configuration (needs approval)**
- Change the handler of `zappora-sf2-trigger` to `sf2_queue_consumer.handler`, and package the backend into it.
- `zappora-platform-api` keeps `SF2_TRIGGER_BUS_NAME=zappora-sf2-trigger`. `SF2_DEPLOY_QUEUE_URL` is no longer used by the producer. Leave it in place until the new path is verified.

**Files**: `scripts/retry-failed-sf2-execution.py`, `scripts/retrigger_stuck_sf2.py`
- Use `pk`/`sk` keys.

**Not edited**: `zappora-backend/package/` and `package-distributed/`, which are generated copies.

**Out of scope, flagged**: `zappora-onboarding` (keyed by `user_id`, code writes `workspace_id`) and `zappora-tenant-data` (keyed by `entity_id`, code writes `entity_sk`) have the same kind of mismatch and will fail later in the deploy flow.

### Cost impact

Assumed volume: about 100 paid deploys a month, with a burst ceiling of 50 an hour.
- EventBridge custom events: about 100 a month at $1 per million, which is under $0.01.
- SQS: about 300 requests a month (send, receive, delete), within the free tier.
- Consumer Lambda: about 100 invocations a month at under 2 s and 256 MB, within the free tier.
- CloudWatch alarm: about $0.10 a month.
- DLQ storage: negligible.
- Estimated total: under $0.20 a month.
- The cost driver is SF2 itself (Bedrock and builds), not the trigger.
- Alternative considered: a DynamoDB stream with an EventBridge Pipe. That would cost about the same and needs no code-side publish, but it triggers on table writes rather than on the verified business event, and it is harder to reason about for retries. Rejected for this flow.

## Testing Strategy

### Validation Approach

Tests are example-based and use `unittest.mock`, with no real AWS calls and no real Razorpay credentials. Property-based testing is not used. The changes are a deterministic key mapping, fixed external names, and an idempotent event handler whose edge cases (duplicates, missing records, partial batch failures) are best listed explicitly. Tests go in `tests/test_payment_store.py`, `tests/test_sf2_queue_consumer.py` and `tests/test_create_order_payment_save.py`.

### Exploratory Bug Condition Checking

Write these before the fix. They must fail on the current code.
- `save_pending_payment` and `put_payment` items lack `pk`/`sk`.
- `update_payment` and `get_by_payment_id_internal` use a `payment_id` key.
- The lookups use the old index names.
- `confirm_and_queue_deploy` publishes no EventBridge event and returns a constructed `execution_arn`.

### Fix Checking

- Every exploratory test passes.
- A captured payment calls `put_events` once with source `zappora.payments`, detail type `SF2DeploymentRequested`, and `paymentId` in the detail.
- The consumer, given an SQS record that wraps that event, calls `trigger_sf2_for_payment` once with the stored record.
- Duplicate messages produce one start, because the second call returns the existing execution.
- A failure on one message returns only that message id in `batchItemFailures`.
- A missing record is logged and not retried.
- `create_order` hides the `ClientError` text.

### Preservation Checking

Write these before the fix. They must pass on both old and new code.
- `_normalize_record` and `build_pending_payment_record` fields are unchanged.
- Captured items keep `payment_id`, `razorpay_order_id`, `razorpay_payment_id`, `status` and `deploy_payload`.
- `trigger_sf2_for_payment` returns the existing execution when `execution_arn` is set.
- An invalid checkout signature raises before any write or event.

### Integration Tests

- Run `python -m pytest tests/ -v` from the repo root.
- Validate the template with `aws cloudformation validate-template`.
- After approved deploy, use a Razorpay test-mode payment on Step 9 and confirm each of the following:
  - The payment item has `pk`, `sk`, `razorpay_payment_id` and `status=captured`.
  - The rule metrics show one matched event.
  - The queue receives and deletes one message.
  - Execution `pay-<id>` is `RUNNING`.
  - The payment item has a real `execution_arn`.
  - The DLQ is empty.
- Replay the same webhook and confirm no second execution starts.

## Correctness Properties

Property 1: Payment table access uses the live schema

_For any_ payment id and item written, read or updated through `payment_store`, the request SHALL use `pk = "PAYMENT#" + payment_id` and `sk = "PAYMENT"`, and any index query SHALL name `order-id-index` or `payment-id-index`.

**Validates: Requirements 2.1, 2.2, 2.3**

Property 2: Captured payment produces exactly one SF2 execution

_For any_ captured payment with a `deploy_payload`, regardless of how many times its event or queue message is delivered, the system SHALL publish the `SF2DeploymentRequested` event, deliver it through SQS, and start exactly one execution named `pay-<razorpay_payment_id[-16:]>` linked to the payment record.

**Validates: Requirements 2.4, 2.5, 2.6, 2.7, 2.8**

Property 3: Write failures do not leak AWS errors

_For any_ DynamoDB `ClientError` raised while saving the pending payment, `create_order` SHALL log it and return a response that does not contain the AWS error text.

**Validates: Requirements 2.9**

Property 4: Preservation of payment record, verification and idempotency

_For any_ input outside the bug condition, the system SHALL produce the same normalized record fields, signature verification results, status transitions and existing-execution responses as before the fix.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7**
