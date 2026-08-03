# AI Context — Zappora SaaS

> Primary AI knowledge base. Consult this before reading source code.

## What Zappora Is

Zappora is an AI-powered SaaS platform that lets users generate, preview, and deploy business applications. The flow spans a static HTML/JS frontend, Python Lambda backend, AWS Amplify Gen 2 infrastructure, and planned Step Functions–based deployment orchestration.

## Repository Layout (Top Level)

| Path | Purpose |
|------|---------|
| `frontend/` | Static HTML/CSS/JS — landing, preview, deploy/onboarding, dashboard, auth |
| `zappora-backend/` | Python Lambda handlers, agents, services |
| `amplify/` | AWS Amplify Gen 2 backend definition (CDK) |
| `docs/` | Project documentation |

## Architecture Summary

```
User Browser
  → frontend/ (static pages + JS modules)
  → API Gateway /api/v1/* (planned) OR local simulation
  → Lambda (Python) → DynamoDB / Bedrock / Razorpay / Cognito
  → Step Functions (planned) → Amplify, Route53, ACM, SES, SNS
```

**Current state:** Amplify deploys only an early-access signup API (`POST /signup`). The deploy/onboarding frontend falls back to local simulation when `/api/v1` is unreachable. Full deployment orchestration is documented but not fully wired.

## Key Workflows

### 1. Early Access Signup
- `amplify/backend.ts` → API Gateway `POST /signup` → Lambda (`zappora-backend`) → DynamoDB `EarlyAccess` table (key: `email`).

### 2. App Generation (AI)
- `zappora-backend/api/entry.py` → policy check (`policy_engine.py`) → Bedrock agent (`supervisor.py` → `bedrock_service.py`) → save to DynamoDB `zappora-projects`.

### 3. Authentication
- Frontend: Cognito via PKCE OAuth (Google) or email/password (`frontend/components/auth/`).
- Backend payment: Cognito JWT validation in `create_order.py` (JWKS, RS256).

### 4. Deploy Onboarding
- `frontend/preview.html` → `frontend/deploy/deploy.html` → `onboarding.js` → `deploy-api.js`.
- Steps: auth, email verification, workspace, organization, platform, domain, billing, deployment.
- API base: `/api/v1` with local fallback simulation in `deploy-api.js`.

### 5. Payments
- Plans: `launch_monthly` (₹1,499), `growth_monthly` (₹2,499), `scale_monthly` (₹4,999)
- Catalog: `zappora-backend/services/plans_catalog.py` (authoritative server-side pricing)
- Frontend display: `frontend/deploy/api/pricing-api.js` (mirrors catalog for UI)
- Trial activation: `billing.py` (uses catalog)
- Razorpay orders: `create_order.py` + `frontend/deploy/api/payment-api.js`

## Major Design Decisions

| Decision | Rationale |
|----------|-----------|
| Static HTML frontend (no framework) | Fast iteration, no build step for most pages |
| Amplify Gen 2 + CDK | Managed AWS infra with TypeScript IaC |
| Local simulation in `deploy-api.js` | Dev/demo without full backend |
| SQL schema as reference | `database_schema.sql` defines target relational model; runtime uses DynamoDB |
| Bedrock agents for generation | Multi-agent supervisor pattern |

## Frequently Modified Files

| File | Why |
|------|-----|
| `frontend/deploy/components/onboarding.js` | Onboarding UX and step logic |
| `frontend/deploy/api/deploy-api.js` | API client + local simulation |
| `frontend/components/auth/auth-service.js` | Cognito auth flows |
| `amplify/backend.ts` | AWS infrastructure changes |
| `zappora-backend/api/*.py` | Lambda handlers |

## Key Dependencies

- **Frontend:** Vanilla JS (ES modules), Cognito Hosted UI, fetch API
- **Backend:** Python 3.10, boto3, razorpay, python-jose
- **Infra:** AWS Amplify Gen 2, aws-cdk-lib, TypeScript

## Coding Conventions

- Frontend: IIFE modules attached to `window` or ES module exports
- Backend: flat Python modules under `api/`, `services/`, `agents/`
- IDs: prefixed UUIDs (`ws_`, `deploy_`, `sub_`, `pay_`)
- API responses: `{ success, ... }` envelope pattern

## Environment & Secrets

- Cognito config hardcoded in `cognito-config.js` (clientId, userPoolId, domain)
- Lambda env vars for Razorpay, Cognito, DynamoDB table names (`create_order.py`)
- `.env` gitignored; use Amplify environment or Lambda console

## Gap: Documented vs Implemented

| Area | Documented Target | Current Implementation |
|------|-------------------|------------------------|
| Deploy API | `/api/v1/*` full backend | Frontend simulates when unreachable |
| Database | SQL schema (15 tables) | DynamoDB tables (earlyaccess, projects, plans, payments) |
| Orchestration | Step Functions pipeline | Staged mock in `projects.py` / `deploy-api.js` |
| Auth (onboarding) | `auth.py` JWT mock | Cognito on frontend; mock auth in simulation |

## Related Docs

- Architecture: `ARCHITECTURE.md`
- API: `API_REFERENCE.md`, `ENDPOINTS.md`
- Auth: `AUTH.md`
- Payments: `PAYMENTS.md`
- AWS: `AWS.md`
- Rules: `AI_RULES.md`
