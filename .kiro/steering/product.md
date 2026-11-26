---
inclusion: always
---

# Zappora — Product Steering

## What Zappora Is

Zappora is an AI-powered SaaS application generation platform. Users describe a business in natural language; Zappora generates a production-deployable multi-platform application (web + mobile) with backend, database, authentication, payments, and CRM — deployed on AWS infrastructure.

## Intended Users

- Entrepreneurs and SMBs wanting a production app without engineering resources.
- Currently targeting Indian market (Razorpay payments, INR currency, regional verticals).

## Current Development Stage

**Active development. Backend AI pipeline and tenant runtime are substantially implemented but not production-hardened.** Several critical gaps documented in `docs/SF2_PRODUCTION_GAP_CHECKLIST.md` are not yet remediated.

## Core Capabilities (What Exists)

1. **AI generation pipeline (SF2)**: Step Functions v2 orchestrates 15+ distributed Lambda stages.
2. **Tenant runtime**: Per-tenant booking, CRM, analytics, payments APIs via three plan-tier API Gateways.
3. **Authentication**: Cognito with Google OAuth; server-side RBAC via `auth_rbac.py`.
4. **Payments**: Razorpay order creation + webhook + HMAC verification.
5. **Frontend**: Static HTML/JS deployed to Amplify; production runtime loader injection.
6. **Mobile**: Expo/React Native source; CodeBuild APK pipeline (partially working).
7. **Plans**: Launch / Growth / Scale tiers with feature entitlements.
8. **Verticals**: Fitness and Beauty have dedicated UI packs; 7 other verticals fall back to generic.

## Product Scope

- **In scope**: AI app generation, booking SaaS, tenant management, billing, auth, mobile, monitoring.
- **Out of scope**: General-purpose code editor, arbitrary programming tasks, data science workloads.
- **Currently unsupported verticals**: Healthcare, FinTech, Gaming, Government (Zone B/C — not deployed).

## Business Priorities

1. Resolve P0 security and pipeline gaps before any public launch.
2. Harden Fitness and Beauty verticals as the launch verticals.
3. Payment flow reliability (Razorpay live mode, HMAC verification, webhook idempotency).
4. Cognito auth hardening (remove local SHA-256 fallback in production).
5. Quality gate enforcement (`SF2_QUALITY_GATE_STRICT=true` in production Lambda).
