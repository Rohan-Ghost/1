# Schema

Reference relational schema from `zappora-backend/infra/database_schema.sql`.

> **Note:** This schema is the target model. Runtime currently uses DynamoDB. Do not assume these tables exist in production.

## users

| Column | Type | Constraints |
|--------|------|-------------|
| user_id | VARCHAR(64) | PK |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| full_name | VARCHAR(255) | NOT NULL |
| provider | VARCHAR(32) | NOT NULL |
| email_verified | BOOLEAN | DEFAULT FALSE |
| role | VARCHAR(32) | DEFAULT 'owner' |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## organizations

| Column | Type | Constraints |
|--------|------|-------------|
| organization_id | VARCHAR(64) | PK |
| company_name | VARCHAR(255) | NOT NULL |
| gst_number | VARCHAR(64) | |
| phone | VARCHAR(32) | NOT NULL |
| address | TEXT | NOT NULL |
| website | VARCHAR(255) | |
| country | VARCHAR(128) | NOT NULL |
| currency | VARCHAR(16) | NOT NULL |
| language | VARCHAR(64) | NOT NULL |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## workspaces

| Column | Type | Constraints |
|--------|------|-------------|
| workspace_id | VARCHAR(64) | PK |
| tenant_id | VARCHAR(64) | UNIQUE, NOT NULL |
| organization_id | VARCHAR(64) | NOT NULL, FK → organizations |
| owner_user_id | VARCHAR(64) | NOT NULL, FK → users |
| workspace_name | VARCHAR(255) | NOT NULL |
| business_name | VARCHAR(255) | NOT NULL |
| business_category | VARCHAR(128) | NOT NULL |
| timezone | VARCHAR(128) | NOT NULL |
| preview_url | TEXT | NOT NULL |
| selected_template | VARCHAR(128) | |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## subscriptions

| Column | Type | Constraints |
|--------|------|-------------|
| subscription_id | VARCHAR(64) | PK |
| workspace_id | VARCHAR(64) | NOT NULL, FK → workspaces |
| plan_id | VARCHAR(64) | NOT NULL, FK → plans |
| status | VARCHAR(32) | NOT NULL |
| trial_ends_at | TIMESTAMP | |
| next_billing_at | TIMESTAMP | |
| payment_method | VARCHAR(64) | NOT NULL |
| coupon_code | VARCHAR(64) | |
| promo_code | VARCHAR(64) | |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## plans

| Column | Type | Constraints |
|--------|------|-------------|
| plan_id | VARCHAR(64) | PK |
| plan_name | VARCHAR(128) | NOT NULL |
| currency | VARCHAR(16) | NOT NULL |
| amount | INTEGER | |
| billing_period | VARCHAR(32) | NOT NULL |
| metadata | JSON | NOT NULL |

## payments

| Column | Type | Constraints |
|--------|------|-------------|
| payment_id | VARCHAR(64) | PK |
| subscription_id | VARCHAR(64) | NOT NULL, FK → subscriptions |
| provider | VARCHAR(32) | NOT NULL |
| status | VARCHAR(32) | NOT NULL |
| amount | INTEGER | NOT NULL |
| currency | VARCHAR(16) | NOT NULL |
| paid_at | TIMESTAMP | |
| metadata | JSON | NOT NULL |

## apps

| Column | Type | Constraints |
|--------|------|-------------|
| app_id | VARCHAR(64) | PK |
| workspace_id | VARCHAR(64) | NOT NULL, FK → workspaces |
| app_name | VARCHAR(255) | NOT NULL |
| prompt | TEXT | NOT NULL |
| generated_code | JSON | NOT NULL |
| business_configuration | JSON | NOT NULL |
| assets | JSON | NOT NULL |
| preview_url | TEXT | NOT NULL |
| deployment_settings | JSON | NOT NULL |
| is_primary | BOOLEAN | DEFAULT FALSE |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## deployments

| Column | Type | Constraints |
|--------|------|-------------|
| deployment_id | VARCHAR(64) | PK |
| workspace_id | VARCHAR(64) | NOT NULL, FK → workspaces |
| app_id | VARCHAR(64) | NOT NULL, FK → apps |
| status | VARCHAR(32) | NOT NULL |
| percent_complete | INTEGER | DEFAULT 0 |
| live_domain | VARCHAR(255) | |
| api_url | VARCHAR(255) | |
| stages | JSON | NOT NULL |
| created_at | TIMESTAMP | NOT NULL |
| updated_at | TIMESTAMP | NOT NULL |

## Additional Tables

| Table | Purpose |
|-------|---------|
| domains | Custom/subdomain DNS and SSL tracking |
| developer_accounts | Google Play / App Store connections |
| usage | Metered usage metrics per workspace |
| audit_logs | Security and compliance audit trail |
| notifications | User notification queue |
| invitations | Workspace member invitations |
| staff_users | Workspace RBAC assignments |
| invoices | GST-ready invoice records |

See `database_schema.sql` for full DDL.
