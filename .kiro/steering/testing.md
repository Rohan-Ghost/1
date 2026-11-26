---
inclusion: fileMatch
fileMatchPattern: "tests/**,**/*test*.py,**/*.test.*"
---

# Zappora — Testing Standards

## Test Runner

`python -m pytest tests/ -v` from repository root.  
Path insertion pattern (all test files must follow this):
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "zappora-backend"))
```

## Existing Test Coverage (27 test files in `tests/`)

| File | Domain |
|------|--------|
| `test_auth_rbac.py` | RBAC role enforcement |
| `test_blocked_verticals.py` | Compliance zone routing |
| `test_cognito_password_auth.py` | Cognito auth flows |
| `test_cognito_tokens.py` | JWT/token validation |
| `test_deployment_status_sync.py` | Deployment state sync |
| `test_domain_packs_nav.py` | Vertical UI pack nav |
| `test_golden_path_verticals.py` | Full vertical smoke |
| `test_html_completeness.py` | HTML validation |
| `test_integrations_payments.py` | Payment integration |
| `test_plan_architecture.py` | Plan tier config |
| `test_preview_html_service.py` | Preview pipeline |
| `test_production_auth.py` | Production auth flows |
| `test_provisioner_duplicate.py` | Idempotency |
| `test_response_trimming.py` | Response sanitization |
| `test_runtime_budget.py` | Lambda timeout budget |
| `test_security_approval.py` | Security gate |
| `test_sf2_agents.py` | Bedrock agent layer |
| `test_sf2_distributed_asl.py` | ASL state machine |
| `test_sf2_hybrid.py` | Hybrid pipeline |
| `test_sf2_monorepo.py` | Monorepo codegen |
| `test_sf2_pipeline_state.py` | Pipeline state mgmt |
| `test_sf2_qa_gates.py` | QA gate logic |
| `test_sf2_quality.py` | Quality validation |
| `test_sf2_routing.py` | SF2 route dispatch |
| `test_tenant_runtime.py` | Tenant API |
| `test_vertical_nav_parity.py` | Nav consistency |
| `test_web_deploy_state.py` | Web deploy state |

## Test Rules

1. **No real AWS calls.** All boto3 clients must be mocked with `unittest.mock.patch`.
2. **No real Razorpay calls.** Mock `razorpay.Client`.
3. **No real Bedrock calls.** Mock `services.bedrock_service.invoke_agent`.
4. **No environment variable pollution.** Use `unittest.mock.patch.dict(os.environ, {...})` for env setup; restore after.
5. **No hardcoded production resource names** in tests — use the same env var pattern as production code.
6. **Isolation.** Each test must be independent. Use `setUp`/`tearDown` or fixtures to reset state.
7. **Never test against production DynamoDB, Cognito, or S3.**

## Required Coverage for New Code

- Every new business-logic function: at least one happy-path and one failure-path test.
- New payment code: test HMAC verification pass and fail.
- New auth code: test authenticated and unauthenticated scenarios.
- New RBAC rules: test each role boundary.
- New pipeline stages: test success and failure routing.

## Critical Missing Tests (UNKNOWN — not verified as passing)

- End-to-end SF2 pipeline with mocked AWS (integration test).
- Razorpay webhook replay/idempotency.
- Tenant isolation — confirm tenant A cannot read tenant B's data.
- `api/auth.py` custom JWT — verify `JWT_SECRET` enforcement.
- Platform-level auth — Cognito token validation path.

## Device Farm Tests

Located in `tests/devicefarm/`. These are UI automation tests for AWS Device Farm.  
Do not run these locally — they require Device Farm project ARNs and real device pools.  
Trigger only via `scripts/run-device-farm-*.ps1`.

## Test Quality Rules

- Assertions must be specific. `assertEqual(result["status"], "live")` not `assertTrue(result)`.
- Test names must describe the scenario: `test_customer_cannot_access_analytics`, not `test_rbac_1`.
- One logical assertion per test where practical.
- Do not test implementation details — test observable behavior.
