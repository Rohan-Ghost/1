# Changelog

All notable changes to this project are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- Enterprise documentation bootstrap in `docs/`:
  - `AI_CONTEXT.md`, `AI_RULES.md` — AI knowledge base and coding rules
  - `ARCHITECTURE.md`, `SYSTEM_OVERVIEW.md`, `CODEBASE_MAP.md`, `MODULES.md`
  - `API_REFERENCE.md`, `ENDPOINTS.md`
  - `DATABASE.md`, `SCHEMA.md`, `MIGRATIONS.md`
  - `AUTH.md`, `AUTHORIZATION.md`
  - `PAYMENTS.md`, `BILLING.md`
  - `AWS.md`, `INFRASTRUCTURE.md`, `DEPLOYMENT.md`
  - `CI_CD.md`, `OBSERVABILITY.md`, `SECURITY.md`
  - `ENVIRONMENT.md`, `CONFIGURATION.md`, `DEPENDENCIES.md`
  - `TESTING.md`, `CONTRIBUTING.md`, `DECISIONS.md`

### Existing
- Early access signup API (`POST /signup`) via Amplify
- Cognito authentication (Google OAuth PKCE + email/password)
- AI app generation via Bedrock agents
- Deploy onboarding wizard with local API simulation
- Razorpay payment order creation (`create_order.py`)
- Content policy engine (finance/government/gaming blocks)
- Reference PostgreSQL schema (`database_schema.sql`)
- Deployment onboarding architecture doc

## Notes

- Step Functions deployment orchestration is documented but not implemented
- `/api/v1` deploy API endpoints exist as Python modules and frontend client with simulation fallback
- No automated test suite
