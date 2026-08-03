# Billing

## Overview

Zappora offers subscription-based billing with a **14-day free trial**. Billing is partially implemented — trial activation uses mock logic; Razorpay handles paid checkout.

## Plans

Plans are stored in DynamoDB (`PLANS_TABLE`) with reference definitions in the PostgreSQL `plans` table schema.

| Field | Description |
|-------|-------------|
| plan_id | Unique identifier (e.g., `business_monthly`) |
| plan_name | Display name |
| currency | ISO currency code (INR, USD, etc.) |
| amount | Price in smallest unit (paise for INR) |
| billing_period | `monthly`, `annual` |
| metadata | JSON (features, limits) |

## Subscription Lifecycle

```mermaid
stateDiagram-v2
    [*] --> trialing: activate_trial (14 days)
    trialing --> active: Trial ends + payment success
    trialing --> cancelled: User cancels during trial
    active --> past_due: Payment failure
    past_due --> active: Payment recovered
    past_due --> cancelled: Grace period expired
    active --> cancelled: User cancellation
    cancelled --> [*]
```

## Trial Activation

**Handler:** `billing.py` → `activate_trial`  
**Frontend:** `deploy-api.js` → `startTrial`

### Request
```json
{
  "planId": "starter",
  "planName": "Starter",
  "paymentMethod": "Razorpay",
  "trialDays": 14,
  "coupon": "",
  "promoCode": "",
  "gstNumber": "",
  "invoicePreference": "gst-ready"
}
```

### Response
```json
{
  "success": true,
  "subscription": {
    "subscriptionId": "sub_...",
    "status": "trialing",
    "trialDays": 14,
    "chargeToday": 0,
    "activatedAt": "ISO8601",
    "nextBillingDate": "ISO8601",
    "paymentMethod": "Razorpay"
  }
}
```

## Coupons and Promo Codes

- Validated before trial activation (planned server-side validation)
- Stored on subscription record as `coupon_code` / `promo_code`
- Frontend passes values through onboarding billing step

## GST / Invoicing

- `gstNumber` collected during onboarding for Indian businesses
- `invoicePreference`: `gst-ready` (default)
- Invoices stored in `invoices` table (target schema)
- Invoice URL generated post-payment (planned)

## Contact Sales

**Handler:** `billing.py` → `contact_sales`

For enterprise/custom plans. Creates a lead record with status `queued`.

## Pricing Page

- `frontend/deploy/components/pricing.js` — plan display and selection
- `frontend/deploy/api/pricing-api.js` — pricing data fetch
- `frontend/deploy/components/checkout.js` — checkout flow integration

## Billing Integration Points

| Event | Trigger | Action |
|-------|---------|--------|
| Trial start | Onboarding complete | `activate_trial` |
| Trial end | Scheduled job (planned) | Charge payment method |
| Plan upgrade | Dashboard (planned) | New Razorpay order |
| Cancellation | Dashboard (planned) | Update subscription status |
| Invoice generation | Payment success | Create invoice record |

## Multi-Currency

Onboarding supports: INR, USD, AED, EUR, GBP, SGD. Plan amounts stored per currency in DynamoDB.

## Billing State Storage

| Storage | Key | Purpose |
|---------|-----|---------|
| sessionStorage | `zappora_onboarding_state` | In-progress onboarding billing data |
| localStorage | `zappora_dashboard_state` | Active subscription summary |
| DynamoDB | `PAYMENTS_TABLE` | Payment records |
| PostgreSQL (planned) | `subscriptions`, `invoices` | Persistent billing |
