# Database

## Overview

Zappora uses **DynamoDB** for runtime data and maintains a **PostgreSQL reference schema** for the target relational model.

## DynamoDB Tables (Runtime)

### EarlyAccess (Amplify CDK)

| Attribute | Type | Key |
|-----------|------|-----|
| email | String | Partition key |

- **Billing:** PAY_PER_REQUEST
- **Created by:** `amplify/backend.ts`
- **Access:** Lambda `ZapporaFunction` read/write

### zappora-projects

| Attribute | Type | Key |
|-----------|------|-----|
| user_id | String | Partition key |
| project_id | String | Sort key |
| data | String (JSON) | — |

- **Access:** `dynamodb_service.py`
- **Purpose:** Store AI-generated project output

### Plans (create_order.py)

| Attribute | Type | Key |
|-----------|------|-----|
| plan_id | String | Partition key |
| amount | Number | — |
| currency | String | — |

- **Env var:** `PLANS_TABLE`
- **Purpose:** Pricing plans for Razorpay checkout

### Payments (`zappora-payments`, accessed only through `services/payment_store.py`)

| Attribute | Type | Key |
|-----------|------|-----|
| pk | String (`PAYMENT#<payment_id>`) | Partition key |
| sk | String (`PAYMENT`) | Sort key |
| payment_id | String (`pay_<hex>`) | — (plain attribute) |
| razorpay_order_id | String | GSI `order-id-index` |
| razorpay_payment_id | String | GSI `payment-id-index` |
| user_sub | String | — |
| plan_id | String | — |
| amount | Number | — |
| currency | String | — |
| status | String | — |
| created_at | String (ISO) | — |

- **Env var:** `PAYMENTS_TABLE`
- **Purpose:** Pending/completed payment records

## Reference Schema (PostgreSQL)

Full DDL in `zappora-backend/infra/database_schema.sql`. See `SCHEMA.md` for table details.

**Status:** Not yet deployed. Represents the target data model for workspaces, subscriptions, deployments, and audit.

## Indexes (Planned for PostgreSQL)

| Table | Index | Columns |
|-------|-------|---------|
| users | UNIQUE | email |
| workspaces | UNIQUE | tenant_id |
| subscriptions | INDEX | workspace_id |
| deployments | INDEX | workspace_id, status |
| audit_logs | INDEX | workspace_id, created_at |

## Relationships (Target Model)

```
users ──┬── workspaces (owner_user_id)
        └── staff_users

organizations ── workspaces (organization_id)

workspaces ──┬── subscriptions
             ├── apps
             ├── deployments
             ├── domains
             ├── developer_accounts
             ├── usage
             └── invitations

subscriptions ──┬── payments
                └── invoices
```

## Migration Strategy

1. **Current:** DynamoDB for early access, projects, plans, payments.
2. **Phase 2:** Introduce PostgreSQL (RDS/Aurora) for workspace/subscription model.
3. **Phase 3:** Dual-write during migration; cutover with data sync.
4. **Phase 4:** Retire DynamoDB project storage or keep as generation cache.

See `MIGRATIONS.md` for migration procedures.

## Enums (Target)

| Enum | Values |
|------|--------|
| subscription.status | trialing, active, past_due, cancelled |
| deployment.status | queued, deploying, live, failed |
| payment.status | pending, completed, failed, refunded |
| domain.mode | subdomain, custom |
| domain.ssl_status | pending, active, failed |
| staff.role | owner, admin, staff |
