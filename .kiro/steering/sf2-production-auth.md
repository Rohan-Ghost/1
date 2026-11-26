---
inclusion: always
---

# SF2 Production-Grade Auth (Every App)

Every app that completes the **SF2 production Step Function** must ship with **working, domain-appropriate authentication** — not preview/demo auth.

## Non-negotiable requirements

1. **Provisioned users at deploy** — `provision_tenant_runtime()` seeds DynamoDB users **and** syncs them to Cognito (`cognito_provisioner.py`). Login credentials shown in the app shell must work in production.

2. **Domain-specific roles** — Use vertical packs (`production-domain-packs.js`) and seeds (`seed_data.py`):
   - Fitness: owner / trainer / member
   - Beauty: owner / stylist / client
   - Other verticals: map to admin / staff / customer with correct labels and nav

3. **Server-side RBAC** — Enforce roles in `tenant_runtime/api.py` via `auth_rbac.py`. Never rely on UI-only role checks for sensitive routes (analytics, payments, customers, api-keys).

4. **Public vs protected routes** — Browser uses Bearer tokens only (no `apiKey` in HTML). Public: services, stylists, slots, booking POST, auth signin/signup. Protected: dashboards, analytics, admin data.

5. **Signup policy** — Public signup creates **customer** accounts only. Admin/staff accounts are provisioned at deploy, not self-registered.

6. **Quality gate** — Before marking deploy passed, smoke-test signin + protected route access when `SF2_QUALITY_GATE_STRICT=true`.

## Payments & entitled features (every production app)

1. **Razorpay** — Real Orders API via `tenant_runtime/integrations/razorpay_client.py`. Tenant webhook: `POST {apiUrl}/webhooks/razorpay` with `X-Razorpay-Signature`. Checkout verify uses HMAC — never skip in strict mode.

2. **Feature activation** — SES (`SES_FROM_EMAIL`), WhatsApp Cloud API (`WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`), Amazon Location (`AMAZON_LOCATION_PLACE_INDEX`). Stub/queue-only paths are not production-grade.

3. **Quality gate** — `sf2/feature_quality_gate.py` runs smoke tests for every feature in `tenant.features[]` / plan modules before go-live. Set `SF2_QUALITY_GATE_STRICT=true` to block deploy on failure.

Required Lambda env for Growth/Scale payments: `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`.

## Platform auth pipeline (every new app — do not regress)

### Deploy-time (SF2 `sf2-stage-deploy-web`)

1. **Amplify live URL** — `amplify_hosting_service.deploy_to_amplify()` injects `build_client_runtime_config()` (Cognito + `oauthProviders` + `adminOnboarding` from `provisionedAccess`).
2. **Cognito callbacks** — `sync_tenant_oauth_rbac()` in `deploy_web` handler registers Amplify/custom URLs and preserves `ExplicitAuthFlows` + `SupportedIdentityProviders` (`cognito_oauth_service.py`).
3. **Runtime loader** — HTML must include `production-runtime-loader.js?{PRODUCTION_RUNTIME_VERSION}` from `web_deploy_service.py` (keep in sync with `frontend/runtime/production-runtime-loader.js`).

### Tenant API (Launch/Growth/Scale gateways)

1. **CORS** — `infra/cdk/plan-api-gateways.yaml` allows `*` origins; `router.py` echoes Amplify/CloudFront origins on responses.
2. **OAuth token exchange** — `tenant_runtime/oauth_auth.py` + `cognito_tokens.py`: use **ID token / userInfo**, not `GetUser` on OAuth access tokens (scope error).
3. **Password sign-in** — `ALLOW_USER_PASSWORD_AUTH` via `ensure_password_auth_flows()` before provision; admin role from ID token + seeded USER entities.

### Browser runtime (Layer 2)

1. **Google/Apple** — Redirect via `zappora.co/auth/tenant-oauth-callback.html`; session relay `#zappora_session=` + `production-site-bridge.js` auth badge + pending booking intent.
2. **Public site UX** — Logged-in users see top-right account badge; Book appointment must not re-prompt login when session exists.

### QA gate (blocks go-live when `SF2_QUALITY_GATE_STRICT=true`)

1. `sf2/production_e2e_gate.py` — CORS preflight from live Amplify origin, live config has `oauthProviders` + `cognitoClientId`, OAuth authorize smoke, provisioned admin sign-in, **customer sign-in + payment order + bookings RBAC**, runtime asset checks (badge/forms/shell).
2. Wired in `run_quality_gate()` with `live_url` from `run_qa_production()`.
3. **Customer UX (automation must verify)** — Single top-right account badge (no duplicate header “My account”), portal hidden badge when shell open, profile/settings form grid, tap-to-upload profile photo + PATCH profile save, editable email, theme only in Settings (no floating toggles), packages → Razorpay checkout, booking wizard (service → stylist → slots → pay), customers see only their bookings.

### After changing `frontend/runtime/*` or auth backend

1. Run `scripts/sync-production-runtime-s3.ps1` and invalidate CloudFront `E3QNG00FON1BAQ` (`/runtime/*`).
2. Deploy `Order-Creation-Lambda` and SF2 distributed Lambdas (`scripts/deploy-lambda-umb7hbo965.ps1`, `scripts/deploy-sf2-distributed.ps1`).
3. Bump `PRODUCTION_RUNTIME_VERSION` in `web_deploy_service.py` and `production-runtime-loader.js` together.
