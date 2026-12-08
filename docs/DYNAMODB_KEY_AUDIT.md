# DynamoDB Key Design Audit — Zappora Production Tables

**Account:** `343665659284` | **Region:** `us-east-1` | **Date:** 2026-08-18

## Summary

| Table | PK Design | Hot Partition Risk | Verdict |
|-------|-----------|-------------------|---------|
| `zappora-payments` | `pk` = `PAYMENT#<payment_id>`, `sk` = `PAYMENT` | Low on PK; GSIs need care | **Good** |
| `zappora-deployments` | `deployment_id` (unique per job) | Low | **Good** |

Both tables use high-cardinality partition keys suitable for on-demand scaling to millions of items per [AWS partition key guidance](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html).

---

## zappora-payments

### Schema

| Key | Attribute | Type |
|-----|-----------|------|
| PK (HASH) | `pk` | `PAYMENT#<payment_id>` — `payment_id` is `pay_<hex>`, unique per checkout |
| SK (RANGE) | `sk` | `PAYMENT` (one item per payment) |
| GSI `order-id-index` | `razorpay_order_id` | One order → one payment (cardinality = orders) |
| GSI `payment-id-index` | `razorpay_payment_id` | One payment id → one row (webhook idempotency) |

`payment_id` is also stored as a plain attribute. Key construction lives in `services/payment_store.payment_key()`.

### Access patterns

| Pattern | Index | Load distribution |
|---------|-------|-------------------|
| Create order | PK write | Uniform (new UUID each time) |
| Webhook lookup | GSI `payment-id-index` | Uniform per payment |
| Checkout resume | GSI `order-id-index` | Uniform per order |
| sf2 trigger check | PK read | Uniform |

### Risks & mitigations

1. **GSI hot partition on sparse keys** — Avoid writing many items with empty `razorpay_payment_id` before capture. Current code only sets `razorpay_payment_id` on verify/capture. **OK.**

2. **Status scans** — Do not add a GSI on `status` alone. Would create hot partitions during flash sales. Use SQS + stream filters instead.

3. **Idempotency** — the SF2 execution name `pay-<razorpay_payment_id[-16:]>` is unique per state machine, so EventBridge retries and SQS redeliveries start at most one execution. `razorpay_payment_id` deduplicates webhooks. **Implemented.**

### Recommendations

- [x] Keep `payment_id` as the identity, encoded in `pk`
- [x] Use GSI for order/payment lookups only
- [ ] Phase 2: Add GSI `by-user` (`user_id` + `created_at`) if billing history UI needs it
- [ ] Enable Point-in-Time Recovery (PITR) for compliance

---

## zappora-deployments

### Schema

| Key | Attribute | Type |
|-----|-----------|------|
| PK | `deployment_id` | `pay-<suffix>` or UUID — unique per deployment |

### Access patterns

| Pattern | Index | Load distribution |
|---------|-------|-------------------|
| Poll deploy status | PK read | Uniform per deployment |
| Save deployment | PK write | Uniform |
| List deployments by workspace | **Not indexed** | N/A today |

### Risks & mitigations

1. **Workspace listing** — Dashboard "all deployments for workspace" would require scan without GSI. Add GSI `by-workspace` (`workspace_id` HASH, `created_at` RANGE) before Phase 2.

2. **Concurrent deploys per tenant** — Multiple `deployment_id` values per workspace is correct; no hot partition.

### Recommendations

- [x] Keep PK as `deployment_id`
- [ ] Add GSI `by-workspace` when dashboard lists deployments by tenant
- [ ] Store `workspace_id` on every deployment record (already in `deployments_service.py`)

---

## Partition throughput reference

Per AWS docs, each DynamoDB partition supports:
- **3,000 RCU/s** (strongly consistent reads)
- **1,000 WCU/s** (writes)

At 10M DAU with ~0.1% daily payments = 10K payments/day ≈ **0.12 writes/sec average** — well within limits. Peak flash events need SQS backpressure (implemented) rather than DynamoDB changes.

---

## Action items completed this sprint

1. Documented schema in `services/payments_schema.py` and `services/deployments_schema.py`
2. sf2 jobs routed through SQS FIFO with `payment_id` deduplication
3. Idempotent sf2 trigger checks `execution_arn` and `sf_triggered_at` before starting
