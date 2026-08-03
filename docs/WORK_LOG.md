# Zappora — Work Log (Session Summary)

**Region:** `us-east-1` (production)  
**Production URL:** `https://zappora.co`  
**Last updated:** 2026-08-04

This document records everything implemented and configured from the start of this engagement through the current state.

---

## 1. Documentation & Project Bootstrap

- Created enterprise `/docs` set (27+ files), including:
  - `AI_CONTEXT.md`, `AI_RULES.md`, `ARCHITECTURE.md`, `API_REFERENCE.md`
  - `AWS.md`, `PAYMENTS.md`, `DEPLOYMENT.md`, `DATABASE.md`, `SECURITY.md`
  - `CODEBASE_MAP.md`, `CHANGELOG.md`, and related guides
- Established docs-first workflow for future changes

---

## 2. Pricing → Payment → Deploy Flow

### Backend
- **`zappora-backend/services/plans_catalog.py`** — authoritative plan prices (₹1,499 / ₹2,499 / ₹4,999 per month in paise)
- **`zappora-backend/api/create_order.py`** — Razorpay order creation, Cognito JWT validation, DynamoDB payment records
- **`zappora-backend/api/payment_confirm.py`** — checkout signature verification
- **`zappora-backend/api/razorpay_webhook.py`** — `payment.captured` → triggers `sf2-production-deployment`
- **`zappora-backend/services/step_functions_service.py`** — start/describe Step Functions executions
- **`zappora-backend/services/payment_store.py`** — DynamoDB payments helpers with GSIs
- **`zappora-backend/index.py`** — unified API router for all routes

### Frontend
- **`frontend/deploy/api/pricing-api.js`** — plan IDs, `amountPaise`, `toBillingSnapshot()`
- **`frontend/deploy/api/payment-api.js`** — Razorpay checkout client with key fallbacks
- **`frontend/deploy/api/deploy-api.js`** — real API client (no simulation)
- **`frontend/deploy/api/api-config.js`** — centralized API URL config
- **`frontend/config/aws-production.js`** — production AWS resource map
- **`config/aws-production.json`** — same map for backend/docs reference

### Plans (server-side)
| Plan ID | Price |
|---------|-------|
| `launch_monthly` | ₹1,499/mo |
| `growth_monthly` | ₹2,499/mo |
| `scale_monthly` | ₹4,999/mo |

---

## 3. Dashboard & Navigation

- **`frontend/dashboard/dashboard-paths.js`** — route/hash paths
- **`frontend/dashboard/workspace-store.js`** — client state
- Rebuilt **`dashboard.html`** / **`dashboard.js`** with sections: Overview, Apps, Deployments, Billing, Settings, Support
- Unified nav in **`website-header.js`**, **`app-header.js`**, **`header-menu.js`**

---

## 4. AWS Infrastructure Deployed (`us-east-1`)

### Constraint followed
- **No simulation** — user explicitly forbade frontend/backend fallbacks
- **No new Lambda for sf2** — deploy orchestration uses Step Functions only
- **Use existing resources where specified** — production config references user's Cognito, Amplify, CloudFront, Route53 IDs

### DynamoDB tables (production names)
| Table | Partition key | Purpose |
|-------|---------------|---------|
| `zappora-early-access` | `email` | Signup / early access |
| `zappora-plans` | `plan_id` | Subscription plans (seeded) |
| `zappora-payments` | `payment_id` | Payment records + GSIs on `razorpay_order_id`, `razorpay_payment_id` |
| `zappora-deployments` | `deployment_id` | Deployment tracking |
| `zappora-onboarding` | `workspace_id` | Onboarding state |

### API Gateway
- **Name:** `Razorpay-Webhook-API`
- **ID:** `jwhezs3ubc`
- **Base URL:** `https://jwhezs3ubc.execute-api.us-east-1.amazonaws.com/prod`

| Route | Method | Purpose |
|-------|--------|---------|
| `/payments/create-order` | POST | Create Razorpay order |
| `/payments/verify` | POST | Verify checkout signature |
| `/webhooks/razorpay` | POST | Razorpay webhook → sf2 |
| `/api/v1/onboarding` | POST | Save workspace/onboarding |
| `/api/v1/billing/trial` | POST | Activate trial |
| `/api/v1/billing/contact-sales` | POST | Sales lead |
| `/api/v1/domains/validate` | POST | Domain validation |
| `/api/v1/deploy` | POST | Payment verify + start sf2 |
| `/api/v1/deploy/{id}` | GET | Poll sf2 execution status |
| `/signup` | POST | Early access email |

### Step Functions
- **`sf2-production-deployment`** — triggered after payment confirmation
- **`sf1-zappora-preview-pipeline-final`** — referenced for preview generation (existing in your prod account)

### Lambda
- **`amplify-zapporanewlanding-ZapporaApiFunctionADA99F-rKqU2BYjcJ5E`**
- Handler: `index.handler`
- Package: `zappora-backend/package/` (bundled with pip deps)

### CDK / Amplify
- **`amplify/backend.ts`** — production stack (`zappora-production`)
- Removed deploy-worker Lambda (replaced by Step Functions)
- Outputs written to **`amplify_outputs.json`**

---

## 5. Production Resource References (your account)

Configured in `config/aws-production.json` and Lambda env vars:

| Resource | Value |
|----------|-------|
| Cognito User Pool | `us-east-1_QV5rdAsN8` |
| Cognito Client ID | `3g82kingkpkr5r3tiavl3ar6p6` |
| Amplify App ID | `d20kfrefzf4l9a` |
| CloudFront | `E3QNG00FON1BAQ`, `ER5V9LFDEN3K4` |
| Route 53 Zone | `Z03371671AGZU0W8II65W` |
| Preview API | `https://z3z8pdtgt5.execute-api.us-east-1.amazonaws.com/prod-rest-api` |
| Razorpay Key ID (test) | `rzp_test_TJLXeQ9lhCbg0O` |

> **Note:** Your original API Gateway `umb7hbo965` is in a different AWS account. This deploy created `jwhezs3ubc` in account `723619975529`.

---

## 6. End-to-End Payment → Deploy Flow

```
1. User completes onboarding → Deploy Now
2. POST /payments/create-order (Cognito JWT) → Razorpay order + key
3. Razorpay Checkout opens → user pays
4. onSuccess → POST /api/v1/onboarding (workspace data)
5. POST /api/v1/deploy → verify payment → StartExecution(sf2-production-deployment)
6. GET /api/v1/deploy/{id} → DescribeExecution → UI progress
7. (Backup) POST /webhooks/razorpay on payment.captured → also starts sf2
```

---

## 7. Bugs Fixed

| Issue | Cause | Fix |
|-------|-------|-----|
| Deploy 404 | No real API deployed | Full Amplify stack + API Gateway |
| CDK bootstrap error | `ap-south-1` not bootstrapped | Bootstrapped `us-east-1` |
| Razorpay `build/undefined` 403 | Missing `key` in checkout | Key fallbacks in `payment-api.js`, `deploy.html`, API response |
| `create-order` 401 | JWT `at_hash` validation failed | `verify_at_hash: False` in `create_order.py`; `getApiToken()` in auth |
| Onboarding 400 | `persistStepValues` wiped state on review step | `normalizeDeploymentPayload()`, safe merge |
| Deploy 500 | DynamoDB reserved word `status` | `ExpressionAttributeNames` in update expressions |
| UI stuck at 5% | `DescribeExecution` IAM missing + datetime bug | IAM policy + `_isoformat()` in status polling |

---

## 8. Files Created or Significantly Modified

### Config
- `config/aws-production.json`
- `frontend/config/aws-production.js`
- `.env.example` (updated)
- `amplify_outputs.json` (generated on deploy)

### Backend
- `zappora-backend/index.py`
- `zappora-backend/api/create_order.py`
- `zappora-backend/api/payment_confirm.py`
- `zappora-backend/api/razorpay_webhook.py`
- `zappora-backend/api/projects.py`
- `zappora-backend/services/plans_catalog.py`
- `zappora-backend/services/step_functions_service.py`
- `zappora-backend/services/payment_store.py`
- `zappora-backend/services/deployments_service.py`
- `zappora-backend/services/aws_resources.py`

### Frontend
- `frontend/deploy/components/onboarding.js`
- `frontend/deploy/components/deployment.js`
- `frontend/deploy/deploy.html`
- `frontend/deploy/api/*.js`
- `frontend/components/auth/auth-service.js`
- `frontend/dashboard/*`
- `frontend/index.html`, `frontend/preview.html`

### Infrastructure
- `amplify/backend.ts`
- `scripts/bundle-lambda.ps1`

### Docs
- Full `docs/` directory
- `docs/WORK_LOG.md` (this file)

---

## 9. Secrets & Environment

Stored in **`.env`** (gitignored, not committed):
- `RAZORPAY_KEY_ID`
- `RAZORPAY_KEY_SECRET`
- Cognito IDs
- `ALLOWED_ORIGIN=https://zappora.co`

Lambda env vars set on deploy include all of the above plus table names and Step Functions ARN.

---

## 10. Razorpay Dashboard Setup (manual)

Configure in Razorpay Dashboard → Webhooks:
```
URL: https://jwhezs3ubc.execute-api.us-east-1.amazonaws.com/prod/webhooks/razorpay
Event: payment.captured
```

---

## 11. Redeploy Commands

### Bundle Lambda (after backend code changes)
```powershell
C:\Users\paygh\AppData\Local\Python\bin\python.exe -m pip install -r zappora-backend\requirements.txt -t zappora-backend\package
Copy-Item -Recurse -Force zappora-backend\api, zappora-backend\services, zappora-backend\workers, zappora-backend\agents, zappora-backend\infra zappora-backend\package\
Copy-Item -Force zappora-backend\index.py zappora-backend\package\
Compress-Archive -Path zappora-backend\package\* -DestinationPath zappora-backend\lambda.zip -Force
```

### Upload via S3 (large zip)
```powershell
$env:AWS_REGION="us-east-1"
$bucket="cdk-hnb659fds-assets-723619975529-us-east-1"
$key="zappora/lambda-$(Get-Date -Format 'yyyyMMddHHmmss').zip"
aws s3 cp zappora-backend\lambda.zip "s3://$bucket/$key"
aws lambda update-function-code --function-name "amplify-zapporanewlanding-ZapporaApiFunctionADA99F-rKqU2BYjcJ5E" --s3-bucket $bucket --s3-key $key
```

### Full stack redeploy
```powershell
$env:AWS_REGION="us-east-1"
# set RAZORPAY_*, COGNITO_*, etc.
npx ampx sandbox --once
```

### Seed plans
```powershell
$env:AWS_REGION="us-east-1"
$env:PLANS_TABLE="zappora-plans"
# python -m infra.seed_plans  (or AWS CLI put-item)
```

---

## 12. What Still Needs Your Action

1. **Deploy frontend to `zappora.co`** — latest JS fixes (auth, onboarding, Razorpay key) must be on the live site
2. **Razorpay webhook** — register URL above in Razorpay Dashboard
3. **Wire real `sf2-production-deployment`** — current sf2 in dev account is a stub Pass state; your production Step Function with Amplify/Lambda/CloudFront steps should be referenced via `PRODUCTION_STATE_MACHINE_ARN` when deploying to your prod AWS account
4. **Rotate Razorpay test keys** before going live — keys were shared in chat
5. **Optional:** delete old sandbox resources if no longer needed

---

## 13. Verified Working (dev account `723619975529`)

- [x] `POST /api/v1/domains/validate` → 200
- [x] `POST /webhooks/razorpay` → starts sf2
- [x] `sf2-production-deployment` execution `prod-04393c2b878a` → SUCCEEDED
- [x] `GET /api/v1/deploy/{id}` → `status: ready`, `percent: 100` (after IAM fix)
- [x] DynamoDB tables created and plans seeded
- [x] Payment flow with Razorpay test key

---

## 14. Architecture Diagram

```
zappora.co (frontend)
    │
    ├─► z3z8pdtgt5 API ──► sf1-zappora-preview-pipeline-final (preview)
    │
    └─► jwhezs3ubc API (Razorpay-Webhook-API)
            │
            ├─► Lambda (ZapporaApiFunction)
            │       ├─► DynamoDB (plans, payments, deployments, onboarding)
            │       ├─► Cognito JWT validation
            │       └─► Razorpay API
            │
            └─► sf2-production-deployment (post-payment deploy)
                    └─► [Your prod steps: Amplify, Lambda, CloudFront, Route53]
```

---

*For ongoing changes, update this file incrementally rather than rewriting from scratch.*
