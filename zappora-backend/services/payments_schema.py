"""
DynamoDB payment record schema — table: zappora-payments

Primary key
  payment_id          Internal id (pay_<hex>)

Global secondary indexes
  by-order            razorpay_order_id  → lookup checkout session
  by-razorpay-payment razorpay_payment_id → webhook / idempotency

Status lifecycle (lowercase strings)
  pending   → order created, checkout not finished
  verified  → Razorpay checkout signature verified (no deploy yet)
  captured  → payment confirmed + deploy_payload saved (triggers sf2 via DynamoDB stream)
  failed    → checkout or webhook failure (optional)

Fields
  deploy_payload  → JSON string: Step Functions input (required before sf2 pipe fires)
"""

from __future__ import annotations

from typing import Final

TABLE_NAME_DEFAULT: Final[str] = "zappora-payments"

GSI_BY_ORDER: Final[str] = "by-order"
GSI_BY_RAZORPAY_PAYMENT: Final[str] = "by-razorpay-payment"

STATUS_PENDING: Final[str] = "pending"
STATUS_VERIFIED: Final[str] = "verified"
STATUS_CAPTURED: Final[str] = "captured"
STATUS_FAILED: Final[str] = "failed"
