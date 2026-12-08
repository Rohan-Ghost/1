# Bugfix Requirements Document

## Introduction

In the deploy wizard, clicking **Deploy Now** on Step 9 of 11 (Review) fails with:

`An error occurred (ValidationException) when calling the PutItem operation: One or more parameter values were invalid: Missing the key pk in the item.`

The intended flow is: Deploy Now → Razorpay checkout (test mode) → Razorpay confirms the payment → the system verifies the checkout signature and stores the Razorpay payment id against the payment record → SF2 (`zappora-sf2-production-v2`) starts.

Read-only checks against account `343665659284` (`us-east-1`) show that this flow breaks in two places:

- **Payment storage.** The `zappora-payments` table is keyed by `pk` (HASH) + `sk` (RANGE), with indexes `order-id-index` and `payment-id-index`. The code writes, reads and updates by `payment_id` and queries indexes named `by-order` and `by-razorpay-payment`.
- **SF2 trigger.** The bus `zappora-sf2-trigger` has no rules. The queue `zappora-sf2-deploy-queue` (standard, not FIFO) has no consumer and no dead-letter queue. The table has no stream, and the account has no EventBridge Pipe. The `zappora-sf2-trigger` Lambda handler is `index.handler`. The EventBridge publisher `emit_sf2_deployment_requested` exists in `services/eventbridge_service.py`, but nothing calls it.

The target trigger design uses both services in a chain. After the payment is confirmed, the platform Lambda publishes an EventBridge event. An EventBridge rule delivers the event to SQS. A consumer Lambda reads SQS and starts SF2.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN a payment item is written (`save_pending_payment`, `put_payment`, `confirm_and_queue_deploy`, `mark_verified_checkout`, `capture_with_deploy_payload`) THEN the system sends a PutItem request without `pk`/`sk`, and DynamoDB rejects it with `Missing the key pk in the item`.

1.2 WHEN a payment is read or updated by `payment_id` (`get_by_payment_id_internal`, `update_payment`) THEN the system sends `Key={"payment_id": ...}`, which does not match the table key schema.

1.3 WHEN a payment is looked up by Razorpay order id or Razorpay payment id THEN the system queries indexes `by-order` and `by-razorpay-payment`, which do not exist.

1.4 WHEN a payment is captured with a `deploy_payload` THEN the system sends a message to an SQS queue that nothing consumes, publishes no EventBridge event, and SF2 never starts.

1.5 WHEN a deploy is queued THEN the system returns an execution ARN that it built itself, even though no execution was started, so the wizard can show "deploying" for a deployment that does not exist.

1.6 WHEN the pending-payment write fails with a DynamoDB `ClientError` in `create_order` THEN the system catches only `RuntimeError`, and the raw AWS error text reaches the wizard.

### Expected Behavior (Correct)

2.1 WHEN a payment item is written to `zappora-payments` THEN the system SHALL include `pk = "PAYMENT#<payment_id>"` and `sk = "PAYMENT"` together with the existing `payment_id` attribute.

2.2 WHEN a payment is read or updated by `payment_id` THEN the system SHALL use the `pk`/`sk` key built from that `payment_id`.

2.3 WHEN a payment is looked up by Razorpay order id or Razorpay payment id THEN the system SHALL query `order-id-index` or `payment-id-index`.

2.4 WHEN the Razorpay checkout signature (or webhook signature) is verified and the payment record is stored as `captured` with its `razorpay_payment_id` and `deploy_payload` THEN the system SHALL publish one `SF2DeploymentRequested` event (source `zappora.payments`) to the `zappora-sf2-trigger` bus containing the `payment_id` and `razorpay_payment_id`.

2.5 WHEN an `SF2DeploymentRequested` event is published THEN an EventBridge rule SHALL deliver it to `zappora-sf2-deploy-queue`, and messages that fail repeatedly SHALL move to a dead-letter queue.

2.6 WHEN the consumer Lambda receives a queue message THEN the system SHALL load the payment record by `payment_id`, start SF2 through `trigger_sf2_for_payment` with the execution name `pay-<last 16 characters of razorpay_payment_id>`, and link the real execution ARN to the payment record.

2.7 WHEN the same payment is delivered more than once (EventBridge retry, SQS redelivery or a repeated webhook) THEN the system SHALL start at most one SF2 execution for that payment.

2.8 WHEN a deploy is accepted but SF2 has not started yet THEN the system SHALL report a queued status without a fabricated execution ARN.

2.9 IF the pending-payment write fails with a DynamoDB `ClientError` THEN the system SHALL log the error server-side and return a generic, structured error without the raw AWS message.

### Unchanged Behavior (Regression Prevention)

3.1 WHEN a payment record is built or normalized THEN the system SHALL CONTINUE TO expose the same snake_case fields (`payment_id`, `status`, `amount_paise`, `plan_id`, `user_id`, `razorpay_order_id`, `razorpay_payment_id`, `deployment_id`, `execution_arn`).

3.2 WHEN Razorpay checkout or webhook signatures are verified THEN the system SHALL CONTINUE TO use the same HMAC-SHA256 verification and reject invalid signatures before any payment write or event is published.

3.3 WHEN payment status changes THEN the system SHALL CONTINUE TO follow the lifecycle `pending` → `verified` → `captured`.

3.4 WHEN a payment record already has an `execution_arn` or `sf_triggered_at` THEN `trigger_sf2_for_payment` SHALL CONTINUE TO return the existing execution instead of starting a new one.

3.5 WHEN the platform admin catalog scans the payments table THEN the system SHALL CONTINUE TO list payment records.

3.6 WHEN other tables (`zappora-deployments`, `zappora-tenants`, `zappora-projects`) are accessed THEN the system SHALL CONTINUE TO use their existing key schemas.

3.7 WHEN `SF2_TRIGGER_BUS_NAME` is not set (local development) THEN the system SHALL CONTINUE TO fall back to starting SF2 directly with `trigger_sf2_for_payment`.
