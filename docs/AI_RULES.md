# AI Rules — Zappora SaaS

> Project-specific instructions for AI agents working in this repository.

## Coding Standards

- **Correctness first**, then security, then minimal diff scope.
- Match existing style: no framework on frontend, flat Python modules on backend.
- Use prefixed IDs (`ws_`, `deploy_`, `sub_`, `pay_`, `user_`).
- Return `{ success: true/false, ... }` envelopes from API handlers.
- Never commit secrets (`.env`, API keys, JWT secrets).

## Naming Conventions

| Layer | Convention | Example |
|-------|-----------|---------|
| Frontend files | kebab-case | `deploy-api.js`, `route-guard.js` |
| Frontend modules | PascalCase exports or IIFE globals | `AuthService`, `DeployAPI` |
| Python modules | snake_case | `dynamodb_service.py` |
| Python functions | snake_case | `lambda_handler`, `create_workspace` |
| DynamoDB tables | PascalCase in CDK, lowercase in boto3 | `EarlyAccess`, `zappora-projects` |
| API paths | kebab-case segments | `/api/v1/billing/trial` |

## Folder Conventions

```
frontend/
  components/     # Shared UI (headers, auth, notifications)
  deploy/         # Pricing, onboarding, deployment
  dashboard/      # Post-deploy workspace UI
  auth/           # OAuth callback page
  preview.html    # App preview entry

zappora-backend/
  api/            # Lambda entry points (one concern per file)
  services/       # AWS SDK wrappers, external integrations
  agents/         # Bedrock agent orchestration
  infra/          # SQL schema reference, IaC helpers

amplify/
  backend.ts      # Main CDK stack
  auth/resource.ts
  data/resource.ts
```

## Architecture Rules

1. **Frontend never holds secrets** — only public Cognito client IDs.
2. **Lambda validates auth** for protected endpoints (see `create_order.py` pattern).
3. **Policy engine** must run before AI generation (`policy_engine.py`).
4. **Deploy API** must degrade gracefully — local simulation when backend unavailable.
5. **Do not wire auth/resource.ts or data/resource.ts** into `backend.ts` unless explicitly migrating — current stack is custom CDK in `backend.ts`.

## Testing Expectations

- No automated test suite exists yet (`package.json` test script is a stub).
- Manual test paths: early-access signup, Cognito login, deploy onboarding flow, Razorpay order creation.
- When adding tests, prefer Python `pytest` for backend, browser/manual for frontend.

## Deployment Rules

- Amplify Gen 2: `npx ampx sandbox` for dev, `npx ampx pipeline-deploy` for CI.
- Lambda code deployed via `Code.fromAsset("zappora-backend")` in `amplify/backend.ts`.
- Frontend is static — host on Amplify Hosting, S3+CloudFront, or local static server.

## Review Checklist

- [ ] No secrets in source
- [ ] CORS headers on Lambda responses
- [ ] Input validation on all POST bodies
- [ ] Error responses use consistent JSON shape
- [ ] Frontend handles network failure (simulation fallback)
- [ ] Docs updated for changed behavior (affected file only)

## Files Rarely Modified

| File | Reason |
|------|--------|
| `amplify/data/resource.ts` | Amplify scaffold Todo model — not in active use |
| `zappora-backend/infra/database_schema.sql` | Reference schema — changes require migration plan |
| `frontend/components/header-base.css` | Shared base styles |

## Preferred Patterns

### Lambda handler
```python
def lambda_handler(event, context):
    try:
        body = json.loads(event.get("body", "{}"))
        # validate → process → return
        return {"statusCode": 200, "headers": cors_headers(), "body": json.dumps(result)}
    except ValueError as e:
        return {"statusCode": 400, "body": json.dumps({"error": str(e)})}
```

### Frontend API call with fallback
Use `deploy-api.js` `request()` pattern — try fetch, catch network error, call `simulateResponse()`.

### Cognito JWT validation
Follow `create_order.py`: JWKS cache, RS256 verify, check `token_use`, enforce audience/client_id.

## Anti-Patterns to Avoid

- Adding a frontend framework (React/Vue) without explicit approval
- Storing refresh tokens in localStorage without encryption
- Hardcoding Razorpay secrets in frontend
- Skipping policy check before Bedrock invocation
- Full-repository scans for simple changes
- Regenerating all docs when only one section changed

## Documentation Maintenance

When changing code, update only the affected doc(s) in `docs/`. Always update `AI_CONTEXT.md` if architecture or workflow changes.
