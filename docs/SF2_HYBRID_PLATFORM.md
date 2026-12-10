# SF2 Hybrid Production Platform

Post-payment production pipeline for Zappora app-generation SaaS.

## Production default: SF2 v2 Distributed Pipeline

**Live state machine:** `zappora-sf2-production-v2` (account `343665659284`, `us-east-1`)
**Source file:** `infra/step-functions/zappora-sf2-production-v2.asl.json`

**Note:** `sf2-production-deployment-v2` (ASL file `infra/step-functions/sf2-production-deployment-v2.asl.json`) is a different definition used by test suites and local development — it is not the live machine.

| | v2 (production) | v1 (fallback) |
|--|-----------------|---------------|
| Orchestrator | Step Functions + 12 Lambdas | Single `sf2-hybrid-pipeline` Lambda |
| QA gates | Between phases (`sf2-qa-*`) | End of pipeline only |
| State handoff | S3 `s3://zappora-tenant-artifacts-prod/sf2/{deploymentId}/` | Inline JSON (256KB risk) |
| Web | **Next.js** (App Router, TypeScript, static export) | Static HTML + vanilla JS runtime |
| Mobile | **React Native (Expo)** from Turborepo monorepo | Capacitor WebView fallback |

Env: `SF2_PIPELINE_VERSION=v2` (default). Rollback: `SF2_PIPELINE_VERSION=v1`.

Deploy: `scripts/deploy-sf2-distributed.ps1` · ASL: `infra/step-functions/sf2-production-deployment-v2.asl.json` (not the live machine — see `infra/step-functions/zappora-sf2-production-v2.asl.json`)

### v2 stage flow

```
Planning → QA Spec → IR → Backend → QA Backend → Frontend → QA Frontend
  → Infra → Parallel(Web, Mobile) → QA Production → Finalize
```

## Architecture (legacy hybrid — v1 fallback)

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
3. ApplyPlanArchitecture
4. ComplianceZoneRouter
5. KiroSpecGeneration (requirements + design spec via Bedrock)
6. **BedrockAgentSwarm** (Supervisor Agent — Opus 4.6 plans deployment)
7. GenerateUniqueAppIdentity
8. FinalizeProductionIR
9. UICompiler
10. BackendBuild (Backend Agent seed data + tenant runtime)
11. BedrockProductionFrontend (Frontend Agent — unique HTML)
12. **BedrockAgentReview** (Security + Quality agents)
13. ApplyScaleProfile
14. ProvisionInfra
15. DeployWeb
16. BuildMobile (Expo source + CodeBuild APK when configured)
17. ProductionQualityGate (HTML, API, mobile artifact validation)
18. StoreReadinessGate
19. DeploymentManifest
20. **BedrockAgentDevOps** (DevOps readiness review)
21. DeployProduction

See [SF2_BEDROCK_AGENTS.md](./SF2_BEDROCK_AGENTS.md) for the full agent swarm architecture.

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
| `SF2_STATE_MACHINE_ARN` | `arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment` |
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

## Production Runtime (Layer 2)

Production apps inject the full runtime stack via `production-runtime-loader.js`:

| Asset | Role |
|-------|------|
| `production-runtime.js` | Live API client, multi-role auth, Razorpay, dark mode |
| `production-domain-packs.js` | Vertical + role-based navigation (admin/trainer/customer) |
| `production-app-shell.js` | Full-screen login + role dashboards |
| `production-site-bridge.js` | Wires `data-zp-action`, pricing CTAs, nav, live data binding |
| `production-shell.css` | App shell styles + theme toggle |

Deploy runtime assets: `scripts/deploy-tenant-runtime.ps1`

Default seeded credentials (per tenant, local auth mode):
- `admin@{slug}.in` / `Admin@123` — business owner
- `trainer@{slug}.in` / `Trainer@123` — gym trainer
- `member@{slug}.in` / `Member@123` — customer/member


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
  --state-machine-arn arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment \
  --definition file://infra/step-functions/sf2-production-deployment.asl.json \
  --profile zappora \
  --region us-east-1
```

## AWS Account

- Account: `343665659284`
- Region: `us-east-1`
- SF2 ARN: `arn:aws:states:us-east-1:343665659284:stateMachine:sf2-production-deployment`
