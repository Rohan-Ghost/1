# SF2 Hybrid Production Platform

Post-payment production pipeline for Zappora app-generation SaaS. Triggered by AWS Step Function `sf2-production-deployment` after verified payment.

## Architecture

**Hybrid Production Platform (Architecture 5)** combines:

- Plan/feature segregation (Launch, Growth, Scale, Enterprise)
- Unified IR (Intermediate Representation) compiler
- Compliance zones A/B/C (no domain block-list — upgrade routing instead)
- Cell-based scale profiles (SP-100K → SP-100M)
- StoreReadinessGate (Apple 4.3, Google duplicate checks)
- Unique app identity per tenant (store-safe)

## Flow

```
SF1 Preview → /generate → awaiting_payment
     ↓
/billing/checkout → Razorpay payment
     ↓
/billing/webhook (verified) → StartExecution(sf2-production-deployment)
     ↓
13-stage SF2 pipeline → status: live
```

## SF2 Pipeline Stages

1. LoadProjectConfig
2. SegregateByPlanAndFeatures
3. ComplianceZoneRouter
4. KiroSpecGeneration (requirements + design spec via Bedrock)
5. FinalizeProductionIR
6. GenerateUniqueAppIdentity
7. UICompiler
8. BackendBuild (tenant runtime + Bedrock/Kiro seed data)
9. BedrockProductionFrontend (production HTML enhancement)
10. ApplyScaleProfile
11. ProvisionInfra
12. DeployWeb
13. BuildMobile (Expo source + CodeBuild APK when configured)
14. ProductionQualityGate (HTML, API, mobile artifact validation)
15. StoreReadinessGate
16. DeployProduction

## Plan Catalog

| Plan | Platforms | UI Tier | Zone | Scale | Signing |
|------|-----------|---------|------|-------|---------|
| Launch | web, ios, android | basic | A | SP-100K | shared_pool |
| Growth | web, ios, android | professional | A | SP-1M | per_app |
| Scale | web, ios, android | premium | B | SP-10M | dedicated |
| Enterprise | all + sovereign | bespoke | C | SP-100M | native_legal |

Launch and Growth both support **all three platforms** — differentiation is UI quality, features, isolation, scale, and signing.

## API Endpoints

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/generate` | SF1 intake → preview → save (awaiting_payment) |
| POST | `/billing/checkout` | Create checkout `{ user_id, project_id }` |
| POST | `/billing/webhook` | Payment success → StartExecution on SF2 ARN |
| POST | `/sf2/run` | Direct SF2 pipeline (testing; requires `paymentVerified: true`) |
| GET | `/sf2/status` | Poll Step Function execution status |

## Environment Variables

| Variable | Description |
|----------|-------------|
| `SF2_STATE_MACHINE_ARN` | `arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment` |
| `PROJECTS_TABLE_NAME` | DynamoDB projects table (default: `zappora-projects`) |
| `PRODUCTION_STATE_MACHINE_ARN` | Same as SF2_STATE_MACHINE_ARN |
| `AMPLIFY_APP_ID` | Amplify app for web deploy |
| `AWS_REGION` | `us-east-1` |

## Module Structure

```
zappora-backend/
  schema/
    plans.json              # Plan entitlements
    ir-v1.json              # Unified IR schema
    design-tokens/          # basic, professional, premium, bespoke
  sf2/
    orchestrator.py         # 13-stage pipeline
    segregation.py          # Plan/feature router
    handler.py              # Lambda entry for Step Functions
  compliance/
    domain_packs.py         # Zone A/B/C routing
  identity/
    app_identity.py         # Unique bundle IDs + signing
  store/
    readiness_gate.py       # App Store / Play Store validation
  provisioning/
    zone_provisioner.py     # Zone A/B/C + scale profiles
  compilers/
    ir_builder.py           # IR finalize + UI compile
  api/
    entry.py                # /generate
    billing_checkout.py     # checkout + webhook
  handlers/
    routes_sf2.py           # SF2 API routes
infra/
  step-functions/
    sf2-production-deployment.asl.json
  cdk/
    sf2-hybrid-platform.yaml
```

## Payment Gate

SF2 **never** runs without verified payment. Accepted signals:

- `paymentVerified: true` in payload
- `source` in `api_deploy`, `razorpay_webhook`, `billing_webhook`, `project_record`
- Payment status `captured`, `paid`, or `success`

## Compliance Zones

| Domain | Zone | Packs |
|--------|------|-------|
| Retail/fitness/beauty | A | SOC2, GDPR |
| Finance/gaming | B | PCI-DSS, responsible gaming |
| Healthcare | B | HIPAA |
| Government | C | FedRAMP, data residency |

Government on Launch plan → **402 upgrade required** (not hard block).

## Running Tests

```bash
cd zappora-saas-main
python -m pytest tests/test_sf2_hybrid.py -v
# or
python tests/test_sf2_hybrid.py
```

## Deploy Infrastructure

```bash
aws cloudformation deploy \
  --template-file infra/cdk/sf2-hybrid-platform.yaml \
  --stack-name zappora-sf2-hybrid \
  --capabilities CAPABILITY_NAMED_IAM \
  --profile zappora \
  --region us-east-1
```

Deploy SF2 ASL:

```bash
aws stepfunctions update-state-machine \
  --state-machine-arn arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment \
  --definition file://infra/step-functions/sf2-production-deployment.asl.json \
  --profile zappora \
  --region us-east-1
```

## AWS Account

- Account: `386441242657`
- Region: `us-east-1`
- SF2 ARN: `arn:aws:states:us-east-1:386441242657:stateMachine:sf2-production-deployment`
