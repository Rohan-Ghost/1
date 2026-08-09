# Payments

## Payment Providers

| Provider | Status | Integration |
|----------|--------|-------------|
| Razorpay | Implemented | `create_order.py`, `payment-api.js` |

## Subscription Plans (INR, monthly)

| Billing Plan ID | Name | Monthly Price | Amount (paise) |
|-----------------|------|---------------|----------------|
| `launch_monthly` | Launch | ₹1,499 | 149900 |
| `growth_monthly` | Growth | ₹2,499 | 249900 |
| `scale_monthly` | Scale | ₹4,999 | 499900 |

**Source of truth:** `zappora-backend/services/plans_catalog.py`  
**Frontend mirror:** `frontend/deploy/api/pricing-api.js`

Client sends only `planId`; server resolves amount from catalog.

## Payment Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: create_order
    pending --> completed: Razorpay webhook (planned)
    pending --> failed: Payment timeout/failure
    completed --> refunded: Refund request (planned)
    failed --> [*]
    refunded --> [*]
    completed --> [*]
```

## Create Order Flow

**Endpoint:** `POST /payments/create-order`  
**Handler:** `zappora-backend/api/create_order.py`

1. Validate Cognito JWT (JWKS, RS256)
2. Parse `planId` from request body
3. Fetch plan from DynamoDB `PLANS_TABLE`
4. Create Razorpay order (amount in paise, auto-capture)
5. Save pending payment to DynamoDB `PAYMENTS_TABLE`
6. Return Razorpay order object + `key` (Razorpay Key ID) to frontend
7. Frontend opens Razorpay Checkout SDK

### Request
```json
{ "planId": "business_monthly" }
```

### Response
```json
{
  "id": "order_...",
  "amount": 99900,
  "currency": "INR",
  "receipt": "rcpt_...",
  "key": "<RAZORPAY_KEY_ID>"
}
```

## Webhook Flow (Planned)

1. Razorpay sends `payment.captured` event to `/webhooks/razorpay`
2. Verify webhook signature (HMAC-SHA256)
3. Update payment status in DynamoDB/PostgreSQL
4. Activate subscription
5. Send confirmation via SES/SNS

## Refund Flow (Planned)

1. Admin initiates refund via dashboard
2. Call Razorpay refund API
3. Update payment status to `refunded`
4. Adjust subscription status
5. Audit log entry

## Order Lifecycle

| Stage | Actor | Action |
|-------|-------|--------|
| Plan selection | User | Choose plan on deploy/pricing page |
| Order creation | Lambda | Razorpay order + pending payment record |
| Checkout | User | Razorpay Checkout SDK |
| Capture | Razorpay | Auto-capture on success |
| Confirmation | Webhook (planned) | Update records, activate subscription |

## Idempotency

- Receipt ID: `rcpt_{uuid12}` — unique per order attempt
- Payment ID: `pay_{uuid12}` — unique per payment record
- Razorpay order ID stored for deduplication
- Webhook handler should check existing payment status before processing (planned)

## Security

| Control | Implementation |
|---------|---------------|
| Auth | Cognito JWT required for order creation |
| Secrets | `RAZORPAY_KEY_SECRET` in Lambda env only |
| Webhook verification | HMAC signature (planned) |
| Amount validation | Plan amount fetched server-side, never from client |
| CORS | `ALLOWED_ORIGIN` env var |

## Required Environment Variables

```
RAZORPAY_KEY_ID
RAZORPAY_KEY_SECRET
PLANS_TABLE
PAYMENTS_TABLE
COGNITO_USER_POOL_ID
COGNITO_REGION
COGNITO_APP_CLIENT_ID
ALLOWED_ORIGIN
```

## Failure Recovery

| Failure | Recovery |
|---------|----------|
| Razorpay API down | Return 500; client retries |
| DynamoDB save fails | Order still created; logged as non-fatal; manual reconciliation |
| Webhook missed | Razorpay dashboard reconciliation + polling job (planned) |
| Duplicate webhook | Idempotent status check before update |
| sf2 stuck at 45% / empty DynamoDB | See **Troubleshooting sf2** below |

## Troubleshooting sf2

### Where to find captured payments

| Resource | Value |
|----------|-------|
| AWS account | `386441242657` (production) |
| Region | `us-east-1` |
| Table | `zappora-payments` |
| Filter | `status = captured` |

Use **Explore table items** on `zappora-payments`. If the table looks empty, confirm you are signed into account **386441242657**, not a personal/sandbox account.

### Why sf2 may not start

1. **DynamoDB stream is Off** — EventBridge Pipe `sf2-trigger-pipe` needs the stream enabled on `zappora-payments`.
2. **Deploy API never called** — Frontend must call `POST /api/v1/deploy` after Razorpay checkout (not just `/payments/verify`).
3. **Polling shows 45% forever** — API returned a synthetic execution ARN before sf2 actually started (fixed: API now starts sf2 directly as fallback).

### Fix commands (production profile)

```powershell
$env:AWS_PROFILE = "zappora"

# 1. Enable DynamoDB stream
.\scripts\enable-payments-stream.ps1

# 2. Recreate/update EventBridge pipe
.\scripts\create-sf2-trigger-pipe.ps1

# 3. Deploy updated API Lambda (direct sf2 fallback)
.\scripts\deploy-lambda-umb7hbo965.ps1
```

### Payment → sf2 flow

```
Razorpay checkout success
  → POST /api/v1/deploy
  → zappora-payments (status=captured, deploy_payload)
  → sf2-production-deployment (direct API fallback + DynamoDB stream pipe)
```

## Supported Payment Methods (Metadata)

Defined in `billing.py`:
`Stripe`, `Razorpay`, `UPI`, `Google Pay`, `Apple Pay`, `Cards`

Trial activation accepts any of these as `paymentMethod` metadata without charging.
