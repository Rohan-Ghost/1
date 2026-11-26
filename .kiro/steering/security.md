---
inclusion: always
---

# Zappora — Security Standards

## Non-Negotiable Rules

1. **Never commit secrets.** No API keys, passwords, tokens, or private keys in source code or config files tracked by git. Use environment variables or AWS Secrets Manager.
2. **Never bypass HMAC verification** for Razorpay webhooks in any environment where `SF2_QUALITY_GATE_STRICT=true`.
3. **Never trust `source` field alone** as a payment gate bypass without additional verification.
4. **Never expose internal error details** to external API callers.
5. **Never disable Cognito validation** in production. The local SHA-256 auth fallback is a development convenience only — it must be gated by `ZAPPORA_PRODUCTION_AUTH != true`.

## Known Critical Issues (P0 — Must Fix Before Launch)

- **SEC-01**: `api/auth.py` implements a custom HS256 JWT with a default secret `zappora-dev-secret`. This is not Cognito-backed. If `JWT_SECRET` is not set in Lambda env, any attacker can forge tokens. **Fix: enforce Cognito for platform auth; remove custom JWT entirely or require `JWT_SECRET` at cold start.**
- **SEC-02**: `api/auth.py::verify_email()` accepts hardcoded code `482731`. This is a backdoor. **Fix: implement real Cognito email verification.**
- **SEC-03**: `cognito-client.json` is committed to git (tracked). It contains the Cognito client ID and pool ID. While not a secret by themselves, combined with other leaks this increases attack surface. **Fix: add to `.gitignore`.**
- **SEC-04**: Local session auth (`local_` prefix tokens) in `tenant_runtime/api.py` bypasses Cognito entirely. This path must be blocked when `ZAPPORA_PRODUCTION_AUTH=true`.
- **SEC-05**: `SF2_QUALITY_GATE_STRICT` defaults to `false` in deployed Lambda (confirmed in `docs/SF2_PRODUCTION_GAP_CHECKLIST.md` gap X-02). This disables payment gate enforcement and QA gates in production.

## Authentication Requirements

- Platform users (Zappora dashboard): Cognito ID tokens. Validate using JWKS from `https://cognito-idp.us-east-1.amazonaws.com/us-east-1_QV5rdAsN8/.well-known/jwks.json`.
- Tenant app users: Cognito ID tokens (tenant pool) or local session for dev only.
- API key auth (tenant admin routes): constant-time HMAC compare via `hmac.compare_digest()` — already implemented in `tenant_runtime/api.py`.
- Tokens in HTTP headers only. Never in URLs, query strings, or logs.

## Authorization Requirements

- Server-side RBAC enforced via `tenant_runtime/auth_rbac.py`. Never rely on frontend role checks alone.
- Sensitive routes (`analytics`, `customers`, `api-keys`, `crm`, `admin`) require `admin` or `owner` role.
- Customers can read their own bookings/orders (GET only). Cannot write analytics, access payments history, or access media library.
- Compliance Zone B/C tenants require audit logging via `services/compliance_audit.py` — already wired.

## Input Validation

- Validate all required fields before processing. Use `ValueError` for missing/invalid input.
- Sanitize HTML output via `services/html_completeness.py` before injecting into production pages.
- Never pass raw user prompt content directly to Bedrock without governance check (`compliance/domain_packs.py::check_plan_upgrade_required()`).

## Payment Security

- Razorpay webhook: always verify `X-Razorpay-Signature` header with HMAC-SHA256 before processing. Function: `api/razorpay_webhook.py::_verify_signature()`.
- Payment idempotency: check `get_by_razorpay_payment_id()` before processing — already implemented.
- Never process `payment.captured` without a valid signature when `RAZORPAY_WEBHOOK_SECRET` is set.
- Use Razorpay live keys (`rzp_live_*`) in production. Test keys (`rzp_test_*`) must be blocked by quality gate.

## Secret Management

- Secrets in Lambda environment variables only: `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, `JWT_SECRET`, `WHATSAPP_ACCESS_TOKEN`.
- Do not log env vars. Do not return them in API responses.
- Rotate secrets by updating Lambda environment and redeploying — documented in `scripts/restore-lambda-env.ps1`.

## IAM Least Privilege

- Lambda execution roles must have only the permissions they need. Cognito Admin API (`AdminCreateUser`, `AdminSetUserPassword`) requires explicit IAM grant — gap X-04.
- No `*` resources in production IAM policies.
- Read the actual IAM policies before modifying them.

## CORS

- `router.py` echoes back tenant Amplify/CloudFront origins. The `ALLOWED_ORIGINS` env var controls allowed origins.
- Never set `Access-Control-Allow-Origin: *` on authenticated routes in production.

## Dependency Security

- Run `pip-audit` or `safety check` on `requirements.txt` before any Lambda deployment.
- Review npm audit before CDK deployments.

## Threat Model Reminders

- **Prompt injection**: User prompts go to Bedrock agents. Governance check in `compliance/domain_packs.py` filters blocked verticals. AI output goes through `services/html_completeness.py` sanitization.
- **Tenant isolation**: Currently all plans share the same DynamoDB tables and Amplify app (gap X-10). Data access is scoped by `tenant_id` partition key — verify every query includes tenant_id.
- **Payment gate bypass**: The `source` field in Step Function input controls payment gate. Validate this is only set by trusted internal triggers (EventBridge Pipe, not user-submitted payloads).
