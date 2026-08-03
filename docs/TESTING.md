# Testing

## Current State

No automated test suite exists. `package.json` test script:

```json
"test": "echo \"Error: no test specified\" && exit 1"
```

## Manual Test Paths

### Early Access Signup

1. Navigate to early access page
2. Submit email
3. Verify DynamoDB EarlyAccess record created
4. Verify API returns 200

### Authentication

1. **Google OAuth:** Click sign in → complete Google flow → verify callback → check tokens stored
2. **Email signup:** Register → confirm code → login → verify tokens
3. **Password reset:** Forgot password → confirm code → login with new password
4. **Token refresh:** Wait for expiry or call `TokenManager.refresh()`

### App Generation

1. Submit prompt via entry point
2. Verify policy block for finance/government/gaming prompts (403)
3. Verify valid prompt returns project_id and data
4. Check DynamoDB zappora-projects record

### Deploy Onboarding

1. Start from preview → deploy page
2. Complete all onboarding steps
3. Verify local simulation works when API unavailable
4. Verify deployment progress stages animate
5. Verify redirect to dashboard with `zappora_dashboard_state`

### Payments

1. Authenticate with Cognito
2. Call `POST /payments/create-order` with valid planId
3. Verify Razorpay order returned with key
4. Verify pending payment in DynamoDB
5. Test with invalid/missing JWT (401)
6. Test with missing planId (400)

## Recommended Test Structure

```
zappora-backend/
  tests/
    test_auth.py
    test_billing.py
    test_create_order.py
    test_entry.py
    test_policy_engine.py
    test_projects.py
    conftest.py
```

## Recommended Tools

| Layer | Tool |
|-------|------|
| Python unit tests | pytest |
| Python mocking | pytest-mock, moto (AWS mocks) |
| API integration | pytest + requests |
| Frontend E2E | Playwright or Cypress |
| Load testing | k6 or Artillery |

## Test Conventions (When Added)

- Test files: `test_<module>.py`
- Fixtures in `conftest.py`
- Mock AWS services with `moto`
- Mock Razorpay with `unittest.mock`
- No real API calls in unit tests

## CI Integration (Planned)

```yaml
- run: pip install -r zappora-backend/requirements.txt pytest moto
- run: pytest zappora-backend/tests/ -v
```

## Coverage Targets (Recommended)

| Module | Target |
|--------|--------|
| `create_order.py` | 90% (production payment path) |
| `policy_engine.py` | 100% |
| `billing.py` | 80% |
| `auth.py` | 80% |
| `entry.py` | 70% |

## Smoke Test Checklist (Post-Deploy)

- [ ] `POST /signup` → 200
- [ ] Cognito login completes
- [ ] Deploy page loads
- [ ] Onboarding wizard navigates all steps
- [ ] Dashboard loads after deployment
- [ ] CloudWatch logs show no ERROR entries
