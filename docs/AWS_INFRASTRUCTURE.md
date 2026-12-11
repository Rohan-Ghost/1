# Zappora AWS Infrastructure — Complete Resource Registry

**Account:** `343665659284` · **Region:** `us-east-1` · **Provisioned:** 2026-11-26  
**Source of truth:** `config/aws-production.json`

---

## IAM Roles

| Role Name | ARN | Used By |
|-----------|-----|---------|
| `zappora-lambda-execution-role` | `arn:aws:iam::343665659284:role/zappora-lambda-execution-role` | All Lambda functions |
| `zappora-stepfunctions-execution-role` | `arn:aws:iam::343665659284:role/zappora-stepfunctions-execution-role` | Step Functions state machines |

**Lambda role policies attached:**
- `AWSLambdaBasicExecutionRole` — CloudWatch Logs write
- `AmazonDynamoDBFullAccess` — all DynamoDB tables
- `AmazonS3FullAccess` — preview, artifact, assets buckets
- `AmazonCognitoPowerUser` — user pool admin operations
- `AmazonSQSFullAccess` — deploy queue
- `AWSStepFunctionsFullAccess` — start/describe executions
- `AmazonEventBridgeFullAccess` — SF2 trigger bus
- `AmazonSESFullAccess` — email sending
- `AmazonBedrockFullAccess` — AI agent invocation

**Lambda role inline policy** `zappora-sf2-amplify-hosting` (source: `infra/iam/zappora-sf2-amplify-hosting.json`, added 2026-12-09):
- Amplify `ListApps, GetApp, CreateApp, CreateBranch, GetBranch, CreateDeployment, StartDeployment, GetJob` on `apps/*` (SF2 DeployWeb; one Amplify app per tenant)
- `geo:SearchPlaceIndexForText` on `place-index/zappora-tenant-places` (tenant maps feature)

---

## Cognito User Pools

### Platform Users (`zappora-platform-users`)
Users who log into the Zappora dashboard.

| Property | Value |
|----------|-------|
| Pool ID | `us-east-1_d1mpo310K` |
| Pool ARN | `arn:aws:cognito-idp:us-east-1:343665659284:userpool/us-east-1_d1mpo310K` |
| App Client ID | `1ri1h4pb0qa5rs4393l3dvqqs8` |
| JWKS URL | `https://cognito-idp.us-east-1.amazonaws.com/us-east-1_d1mpo310K/.well-known/jwks.json` |
| Auth flows | `USER_PASSWORD_AUTH`, `USER_SRP_AUTH`, `REFRESH_TOKEN_AUTH` |
| Username attribute | `email` |

### Tenant App Users (`zappora-tenant-users`)
Users who log into generated tenant apps.

| Property | Value |
|----------|-------|
| Pool ID | `us-east-1_ggMLq5Bpf` |
| Pool ARN | `arn:aws:cognito-idp:us-east-1:343665659284:userpool/us-east-1_ggMLq5Bpf` |
| App Client ID | `249mduhuhbho6l69aolm4grm0a` |
| JWKS URL | `https://cognito-idp.us-east-1.amazonaws.com/us-east-1_ggMLq5Bpf/.well-known/jwks.json` |
| Auth flows | `USER_PASSWORD_AUTH`, `USER_SRP_AUTH`, `REFRESH_TOKEN_AUTH`, `ADMIN_USER_PASSWORD_AUTH` |
| Custom attributes | `custom:tenant_id`, `custom:role` |

---

## DynamoDB Tables

All tables use `PAY_PER_REQUEST` billing. All in `us-east-1`.

| Table Name | ARN | Key Schema | Purpose |
|------------|-----|------------|---------|
| `zappora-projects` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-projects` | PK: `user_id`, SK: `project_id` | Platform project records |
| `zappora-payments` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-payments` | PK: `pk`, SK: `sk` | Payment records + webhook events |
| `zappora-tenants` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-tenants` | PK: `tenant_id` | Tenant configurations |
| `zappora-tenant-data` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-tenant-data` | PK: `tenant_id`, SK: `entity_sk` (`TYPE#id`) | Tenant business data (bookings, users, services) |
| `zappora-deployments` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-deployments` | PK: `deployment_id` | Deployment status records |
| `zappora-onboarding` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-onboarding` | PK: `user_id` | Onboarding state |
| `zappora-plans` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-plans` | PK: `plan_id` | Plan catalog |
| `zappora-early-access` | `arn:aws:dynamodb:us-east-1:343665659284:table/zappora-early-access` | PK: `email` | Early access signups |

**GSIs on `zappora-payments`:**
- `order-id-index` — hash key: `razorpay_order_id`
- `payment-id-index` — hash key: `razorpay_payment_id`

**GSI on `zappora-tenant-data`:**
- `by-type` — hash `tenant_id`, range `entity_type` (used by `tenant_runtime/repository.py::list_entities`)

`zappora-tenant-data` was recreated on 2026-12-09 with the schema from `infra/cdk/tenant-runtime.yaml`; the hand-made table (SK `entity_id`, no GSI) broke every tenant read (SF2 `pay-y_UA0sD85lFJ2y0l-r3`). Deletion protection is on. Rollback copies: on-demand backup `zappora-tenant-data-pre-schema-fix-20261209` and `s3://zappora-artifacts-343665659284/backups/dynamodb/zappora-tenant-data-20261209-pre-schema-fix.json` (77 items). Key schemas and GSIs are checked against `config/aws-production.json` by `scripts/check_dynamodb_key_schema.py` before every deploy.

---

## S3 Buckets

All buckets: versioning enabled, public access fully blocked, region `us-east-1`.

| Bucket Name | ARN | Purpose |
|-------------|-----|---------|
| `zappora-previews-343665659284` | `arn:aws:s3:::zappora-previews-343665659284` | SF1 preview HTML artifacts served via CloudFront |
| `zappora-artifacts-343665659284` | `arn:aws:s3:::zappora-artifacts-343665659284` | Tenant build artifacts — APKs, monorepo source, Expo bundles |
| `zappora-assets-343665659284` | `arn:aws:s3:::zappora-assets-343665659284` | Platform static assets — runtime JS, Lambda deploy packages |

---

## Lambda Functions

Runtime: `python3.12` · Execution role: `zappora-lambda-execution-role`

| Function Name | ARN | Timeout | Memory | Purpose |
|--------------|-----|---------|--------|---------|
| `zappora-platform-api` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-platform-api` | 300s | 512 MB | Unified platform API — all backend routes |
| `zappora-sf2-trigger` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-trigger` | 60s (target 30s) | 256 MB | SQS consumer: `zappora-sf2-deploy-queue` → SF2 (handler `sf2_queue_consumer.handler`, role `zappora-sf2-consumer-role` once `infra/cdk/sf2-payment-trigger.yaml` is deployed) |
| `zappora-sf2-stage-planning` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-planning` | 300s | 512 MB | Business classification + architecture planning |
| `zappora-sf2-stage-ir` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-ir` | 120s | 512 MB | Intermediate representation compilation |
| `zappora-sf2-stage-backend` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-backend` | 180s | 512 MB | Tenant runtime provisioning |
| `zappora-sf2-stage-frontend` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-frontend` | 300s | 1024 MB | Next.js monorepo code generation |
| `zappora-sf2-stage-deploy-web` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-deploy-web` | 300s | 512 MB | Amplify static export deployment |
| `zappora-sf2-stage-build-mobile` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-stage-build-mobile` | 300s | 512 MB | Expo React Native / APK build |
| `zappora-sf2-qa-spec` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-qa-spec` | 60s | 256 MB | Specification QA gate |
| `zappora-sf2-qa-backend` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-qa-backend` | 120s | 256 MB | Backend API QA gate |
| `zappora-sf2-qa-frontend` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-qa-frontend` | 90s | 256 MB | HTML completeness QA gate |
| `zappora-sf2-production-qa` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf2-production-qa` | 300s | 512 MB | End-to-end production smoke test |
| `zappora-sf1-preview-generator` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf1-preview-generator` | 300s | 1024 MB | Bedrock AI preview HTML generation |
| `zappora-sf1-preview-deployer` | `arn:aws:lambda:us-east-1:343665659284:function:zappora-sf1-preview-deployer` | 120s | 256 MB | S3 upload + CloudFront preview delivery |

> **Deploy real code:** `scripts/deploy-lambda-umb7hbo965.ps1` (platform API) and `scripts/deploy-sf2-distributed.ps1` (SF2 stages)

---

## API Gateway (HTTP APIs)

### Platform API
| Property | Value |
|----------|-------|
| Name | `zappora-platform-api-gw` |
| ID | `6oz1e82lv9` |
| Endpoint | `https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com` |
| Lambda | `zappora-platform-api` |
| Stage | `$default` (auto-deploy) |

### Tenant API Gateways

| Plan | Name | ID | Base URL |
|------|------|----|---------|
| Launch | `zappora-launch-tenant-api` | `uxsqe6zw91` | `https://uxsqe6zw91.execute-api.us-east-1.amazonaws.com/api/v1/apps` |
| Growth | `zappora-growth-tenant-api` | `mt1x7m4u8e` | `https://mt1x7m4u8e.execute-api.us-east-1.amazonaws.com/api/v1/apps` |
| Scale | `zappora-scale-tenant-api` | `vl6pebo6k4` | `https://vl6pebo6k4.execute-api.us-east-1.amazonaws.com/api/v1/apps` |

---

## Step Functions

### SF2 — Production Generation Pipeline
| Property | Value |
|----------|-------|
| Name | `zappora-sf2-production-v2` |
| ARN | `arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2` |
| Type | `STANDARD` |
| Log group | `/aws/states/zappora-sf2-production-v2` |
| Source ASL | `infra/step-functions/zappora-sf2-production-v2.asl.json` |
| Stages | ValidatePaymentGate → Planning → IRCompile → BackendBuild → FrontendBuild → DeployWeb → ProductionQA → MarkSucceeded |
| Error States | `PaymentGateFailed`, `MarkFailed`, `MarkMalformedStageResult` |

**Error States:**
- `PaymentGateFailed` (`Error: PaymentGateError`): Payment verification failed
- `MarkFailed` (`Error: PipelineFailed`): Stage Lambda failed or returned `success: false`
- `MarkMalformedStageResult` (`Error: StageResultMalformed`): Stage result missing or non-boolean `success` field

**Provider preflight (Planning stage, `sf2/provider_preflight.py`):**
Before any Bedrock or Amplify work, Planning applies ProductionQA's email and WhatsApp rules to the plan's entitled features. Every plan (Launch, Growth, Scale) includes both. When `SF2_QUALITY_GATE_STRICT=true`, Planning returns `success: false` with `Provider preflight failed: …` if:
- the SES sender (`SES_FROM_EMAIL`) and its domain are both unverified in `SES_REGION` (checked with `ses:GetIdentityVerificationAttributes`; if the role lacks that permission the check only warns), or
- `WHATSAPP_ACCESS_TOKEN` / `WHATSAPP_PHONE_NUMBER_ID` are unset and `SF2_BYPASS_WHATSAPP_GATE` is not `true`.

Prerequisites before running SF2: the SES domain identity `zappora.co` must show `SUCCESS` (publish its three DKIM CNAMEs in Route 53 zone `Z06225001QJDV9F0BX46X`), and WhatsApp credentials or an explicit bypass must be set on `zappora-sf2-stage-planning` and `zappora-sf2-production-qa`.

The tenant `POST /email` route returns `503 {"error": "Email provider is temporarily unavailable."}` when SES refuses for sender or account reasons (`MessageRejected`, `MailFromDomainNotVerifiedException`, sending paused). Other SES errors are unchanged.

**Deployment & Rollback:**
- Deploy: `scripts/deploy-sf2-state-machine.ps1 -Approve` (requires explicit approval)
- Rollback: Use `build/zappora-sf2-production-v2.rollback.json` saved before deployment
- Drift check: `scripts/check_sf2_stage_handlers.py --check-definition`

### SF1 — Preview Pipeline
| Property | Value |
|----------|-------|
| Name | `zappora-sf1-preview-pipeline` |
| ARN | `arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf1-preview-pipeline` |
| Type | `STANDARD` |
| Log group | `/aws/states/zappora-sf1-preview-pipeline` |
| Stages | GeneratePreview → DeployPreview → PreviewSucceeded |

---

## SQS Queues

| Queue | URL | ARN | Purpose |
|-------|-----|-----|---------|
| `zappora-sf2-deploy-queue` | `https://sqs.us-east-1.amazonaws.com/343665659284/zappora-sf2-deploy-queue` | `arn:aws:sqs:us-east-1:343665659284:zappora-sf2-deploy-queue` | SF2 deploy queue (standard). Fed by EventBridge rule `zappora-sf2-payment-captured`; consumed by `zappora-sf2-trigger` (batch 5, max concurrency 5, partial batch failures) |
| `zappora-sf2-deploy-dlq` | `https://sqs.us-east-1.amazonaws.com/343665659284/zappora-sf2-deploy-dlq` | `arn:aws:sqs:us-east-1:343665659284:zappora-sf2-deploy-dlq` | Dead-letter queue (3 retries) |

---

## EventBridge

| Bus Name | ARN | Purpose |
|----------|-----|---------|
| `zappora-sf2-trigger` | `arn:aws:events:us-east-1:343665659284:event-bus/zappora-sf2-trigger` | Payment captured → SF2 pipeline trigger |
| `default` | `arn:aws:events:us-east-1:343665659284:event-bus/default` | AWS system events |

**SF2 payment trigger chain** (template `infra/cdk/sf2-payment-trigger.yaml`):

1. Razorpay checkout or webhook signature verified → payment stored as `captured` in `zappora-payments` with `razorpay_payment_id` and `deploy_payload`.
2. `zappora-platform-api` publishes `SF2DeploymentRequested` (source `zappora.payments`) to `zappora-sf2-trigger`. The event carries `paymentId`, `razorpayPaymentId`, `executionName` and a small summary; the full payload stays in DynamoDB.
3. Rule `zappora-sf2-payment-captured` delivers the event to `zappora-sf2-deploy-queue` (target DLQ `zappora-sf2-deploy-dlq`).
4. `zappora-sf2-trigger` consumes the queue and starts `zappora-sf2-production-v2` with execution name `pay-<last 16 chars of razorpay_payment_id>`. Duplicate deliveries return the existing execution.
5. Messages that fail 3 times move to `zappora-sf2-deploy-dlq`. Alarms: `zappora-sf2-deploy-dlq-not-empty`, `zappora-sf2-payment-rule-failed-invocations`.

Required env on both Lambdas: `SF2_TRIGGER_BUS_NAME=zappora-sf2-trigger` and `SF2_STATE_MACHINE_ARN_V2=arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2`. Without the second variable the v2 start resolves to the non-existent `sf2-production-deployment-v2`.

---

## SES

| Identity | Region | Status |
|----------|--------|--------|
| `zappora.co` (domain, Easy DKIM) | `us-east-1` | Created 2026-12-09 — PENDING until the 3 DKIM CNAMEs are in DNS |
| `noreply@zappora.co` | `us-east-1` | FAILED (link never confirmed) — superseded by the domain identity |

Account is in the SES **sandbox**. The SF2 email QA gate sends to `success@simulator.amazonses.com` (override `SF2_QA_EMAIL_TO`). Request production access before real tenants send email.

---

## Amplify

| App | App ID | Purpose |
|-----|--------|---------|
| `new-AI-purplezary` | `d3gz30dl7px25s` | Platform frontend hosting |

---

## CloudWatch Log Groups

| Log Group | Retention | Purpose |
|-----------|-----------|---------|
| `/aws/states/zappora-sf2-production-v2` | 30 days | SF2 pipeline error logs |
| `/aws/states/zappora-sf1-preview-pipeline` | 30 days | SF1 pipeline error logs |
| `/aws/lambda/zappora-*` | Auto-created on first invocation | Lambda function logs |

---

## Pending / Not Yet Created

| Service | Resource | Action Required |
|---------|----------|----------------|
| Amplify | Tenant hosting app | Create a second Amplify app for tenant-deployed apps |
| CloudFront | Preview CDN distribution | Create distribution in front of `zappora-previews-343665659284` |
| CloudFront | Assets CDN distribution | Create distribution in front of `zappora-assets-343665659284` |
| SES | Domain verification | Add the 3 DKIM CNAMEs for `zappora.co` (see SES identity in console); then request production access |
| Cognito | Google OAuth provider | Configure Google OAuth in both user pools |
| Route53 | Hosted zone | Create if DNS managed in AWS; set `A` records for `zappora.co` |
| CodeBuild | Mobile APK build | Create `zappora-mobile-apk-build` CodeBuild project |
| Bedrock | Supervisor agent | Create Bedrock Agent with ID; set `BEDROCK_AGENT_ID` env var on Lambdas |
| EventBridge + SQS | SF2 payment trigger | Deploy `infra/cdk/sf2-payment-trigger.yaml`, then set `zappora-sf2-trigger` handler to `sf2_queue_consumer.handler` (replaces the earlier EventBridge Pipe plan) |

---

## Secrets Required in Lambda Environment

These must be set via AWS Console → Lambda → Environment variables. **Never commit to git.**

| Secret Key | Lambda Functions | Description |
|------------|-----------------|-------------|
| `RAZORPAY_KEY_ID` | `zappora-platform-api` | Razorpay API key ID |
| `RAZORPAY_KEY_SECRET` | `zappora-platform-api` | Razorpay API secret |
| `RAZORPAY_WEBHOOK_SECRET` | `zappora-platform-api` | Razorpay webhook HMAC secret |
| `JWT_SECRET` | `zappora-platform-api` | Platform JWT signing secret (min 32 chars, random) |
| `WHATSAPP_ACCESS_TOKEN` | `zappora-platform-api`, `zappora-sf2-stage-backend` | WhatsApp Cloud API token |
| `WHATSAPP_PHONE_NUMBER_ID` | `zappora-platform-api`, `zappora-sf2-stage-backend` | WhatsApp phone number ID |

---

## SOP: Deploy Real Code to Lambda

```powershell
# 1. Build Lambda zip from backend
cd zappora-backend
pip install -r requirements.txt -t package/
cp -r . package/
cd package && zip -r ../lambda.zip . && cd ..

# 2. Upload to S3
aws s3 cp lambda.zip s3://zappora-assets-343665659284/lambda-deploy/zappora-platform-api.zip

# 3. Update Lambda
aws lambda update-function-code \
  --function-name zappora-platform-api \
  --s3-bucket zappora-assets-343665659284 \
  --s3-key lambda-deploy/zappora-platform-api.zip

# 4. Set secrets (do this once, not in scripts)
aws lambda update-function-configuration \
  --function-name zappora-platform-api \
  --environment "Variables={RAZORPAY_KEY_SECRET=xxx,RAZORPAY_WEBHOOK_SECRET=xxx,JWT_SECRET=xxx}"
```

## SOP: Trigger SF2 Pipeline Manually

```json
{
  "source": "api_deploy",
  "paymentVerified": true,
  "project": {
    "user_id": "user_test",
    "project_id": "proj_test",
    "prompt": "A fitness booking app for a gym",
    "planId": "launch"
  }
}
```

Start execution:
```bash
aws stepfunctions start-execution \
  --state-machine-arn arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2 \
  --input file://test-sf2-input.json
```
