# System Overview

## Product

**Zappora** is an AI-powered platform that enables businesses to generate, customize, preview, and deploy applications without traditional development workflows.

## Core Capabilities

| Capability | Status | Entry Point |
|-----------|--------|-------------|
| AI app generation | Implemented (Bedrock) | `zappora-backend/api/entry.py` |
| App preview | Implemented | `frontend/preview.html` |
| Early access signup | Implemented (Amplify) | `POST /signup` |
| User authentication | Implemented (Cognito) | `frontend/components/auth/` |
| Deploy onboarding | Implemented (with local fallback) | `frontend/deploy/` |
| Trial billing | Partial (mock + simulation) | `billing.py`, `deploy-api.js` |
| Razorpay payments | Implemented | `create_order.py` |
| Full deployment orchestration | Planned | Step Functions (documented) |
| Dashboard | Implemented (static) | `frontend/dashboard/` |

## User Journeys

### Journey 1: Early Access
Landing page → email signup → stored in DynamoDB EarlyAccess table.

### Journey 2: Generate & Preview
User describes app → policy check → Bedrock generates code → preview in browser.

### Journey 3: Deploy (14-Day Trial)
Preview → deploy page → onboarding wizard (auth, workspace, org, platform, domain, billing) → deployment progress → dashboard.

### Journey 4: Paid Checkout
Authenticated user → select plan → Razorpay order → checkout SDK.

## Multi-Tenancy Model

- **Workspace** — primary tenant boundary (`workspace_id`, `tenant_id`)
- **Organization** — billing/legal entity linked to workspace
- **App** — generated application within workspace (`primaryApp` on creation)
- **Deployment** — provisioning job for an app across platforms (web, Android, iOS, PWA)

## Roles

| Role | Scope | Permissions |
|------|-------|--------------|
| owner | Workspace | Full access |
| admin | Workspace | Manage settings, billing, deployments |
| staff | Workspace | Limited per `permissions` JSON |
| support | Platform | Audit and assist |

## Supported Platforms

- Web (Amplify Hosting + CloudFront)
- Android (planned build pipeline)
- iOS (planned build pipeline)
- PWA (planned packaging)

## Geographic & Localization

Onboarding supports multiple countries, timezones, currencies (INR, USD, AED, EUR, GBP, SGD), and languages.

## Policy Restrictions

Apps in **finance**, **government**, and **gaming** domains are blocked at generation time via `policy_engine.py`.

## System Context

Zappora sits between:
- **End users** (business owners, non-technical creators)
- **AWS cloud services** (compute, storage, auth, AI)
- **Payment providers** (Razorpay, future Stripe)
- **App store platforms** (Google Play, Apple App Store — planned)
