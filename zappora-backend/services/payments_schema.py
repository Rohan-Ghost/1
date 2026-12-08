"""
DynamoDB payment record schema — table: zappora-payments

Primary key (matches the live table)
  pk                  "PAYMENT#<payment_id>"  (HASH)
  sk                  "PAYMENT"               (RANGE, one item per payment)
  payment_id          Internal id (pay_<hex>), kept as a plain attribute

Global secondary indexes
  order-id-index      razorpay_order_id   → lookup checkout session
  payment-id-index    razorpay_payment_id → webhook / idempotency

Status lifecycle (lowercase strings)
  pending   → order created, checkout not finished
  verified  → Razorpay checkout signature verified (no deploy yet)
  captured  → payment confirmed + deploy_payload saved; publishes
              SF2DeploymentRequested to EventBridge (bus → SQS → consumer → sf2)
  failed    → checkout or webhook failure (optional)

Fields
  deploy_payload  → JSON string: Step Functions input (required before sf2 starts)
"""

from __future__ import annotations

from typing import Final

TABLE_NAME_DEFAULT: Final[str] = "zappora-payments"

PK_PREFIX: Final[str] = "PAYMENT#"
SK_VALUE: Final[str] = "PAYMENT"

GSI_BY_ORDER: Final[str] = "order-id-index"
GSI_BY_RAZORPAY_PAYMENT: Final[str] = "payment-id-index"

STATUS_PENDING: Final[str] = "pending"
STATUS_VERIFIED: Final[str] = "verified"
STATUS_CAPTURED: Final[str] = "captured"
STATUS_FAILED: Final[str] = "failed"
