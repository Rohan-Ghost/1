---
inclusion: always
---

# Zappora — Engineering Standards

## Language and Runtime

- Backend: **Python 3.x** (Lambda runtime). No Node.js in Lambda handlers.
- Frontend platform UI: **Static HTML/CSS/JS** — no build step, no bundler.
- Tenant-generated apps: **TypeScript + Next.js + React Native/Expo** (Architecture 2).
- Infrastructure: **AWS CDK (TypeScript)** in `infra/cdk/`, **ASL JSON** for Step Functions.

## Code Style

- Python: PEP 8. Use `from __future__ import annotations` in every module.
- All public functions need type hints. Avoid bare `Any` where a TypedDict or dataclass works.
- Module docstrings required. Inline comments for non-obvious logic only.
- Max function length: 60 lines. Extract helpers when exceeded.
- No wildcard imports (`from x import *`).

## Naming Conventions

- Python files: `snake_case.py`.
- Python functions and variables: `snake_case`.
- Python classes: `PascalCase`.
- DynamoDB entity types: `SCREAMING_SNAKE_CASE` (e.g. `BOOKING`, `USER`, `SERVICE`).
- Environment variables: `SCREAMING_SNAKE_CASE`.
- Lambda function names: `zappora-<purpose>` or `sf2-stage-<name>`.

## File Organization

- Platform API handlers: `zappora-backend/handlers/routes_<domain>.py`.
- Platform API logic: `zappora-backend/api/<resource>.py`.
- Shared infrastructure wrappers: `zappora-backend/services/<service>_service.py` or `<service>_client.py`.
- Tenant business logic: `zappora-backend/tenant_runtime/<module>.py`.
- SF2 pipeline stages: `zappora-backend/sf2/<module>.py`.
- Tests mirror source: `tests/test_<module>.py`.

## Error Handling

- Every Lambda handler must catch all exceptions and return a structured error response — never propagate an unhandled exception to API Gateway.
- Use specific exception types (`ValueError`, `PermissionError`, `ClientError`) — not bare `Exception` where avoidable.
- DynamoDB `ClientError` must be caught and handled; do not let provisioning failures silently continue the pipeline.
- Log errors with `logger.exception()` or `logger.error()` before returning error responses.
- Never return raw exception messages to external callers — wrap them.

## Logging

- Use Python's `logging` module. No bare `print()` in production code (exception: structured JSON print in Lambda entry points where logger isn't configured yet).
- Log at `INFO` for key business events (payment captured, tenant provisioned, deploy started).
- Log at `WARNING` for degraded-but-recoverable situations.
- Log at `ERROR`/`EXCEPTION` for failures requiring attention.
- Never log bearer tokens, passwords, secrets, or PII (email is acceptable in audit logs only when required for compliance).

## Dependency Management

- Python Lambda dependencies: `zappora-backend/requirements.txt` — pin exact versions.
- Current pinned: `boto3==1.34.144`, `razorpay==1.4.1`, `python-jose[cryptography]==3.3.0`.
- Before adding a dependency: verify it isn't already provided, check PyPI security advisories, evaluate Lambda cold start impact.
- Node.js (CDK / monorepo tooling): `package.json` at repo root. Use exact versions for security-sensitive packages.

## Configuration

- All configuration via environment variables. No hardcoded AWS resource names, URLs, or credentials in source code.
- Required env vars must be validated at cold start (see `api/create_order.py` pattern with `_load_env()`).
- Use `config/aws-production.json` as the documentation source for resource names, not in-code strings.

## Testing Requirements

- Every new function touching business logic needs a unit test in `tests/`.
- Tests must not make real AWS API calls — mock with `unittest.mock`.
- Tests must not use real Razorpay credentials.
- Test files import from `zappora-backend/` by inserting the path via `sys.path` (see existing test pattern).
- Run tests: `python -m pytest tests/ -v` from repo root (requires PYTHONPATH or sys.path insertion).

## Documentation

Update the relevant `docs/` file when changing:
- API routes → `docs/ENDPOINTS.md` + `docs/API_REFERENCE.md`
- Database schema → `docs/SCHEMA.md` + `docs/DATABASE.md`
- Architecture → `docs/ARCHITECTURE.md`
- Auth flows → `docs/AUTH.md`
- Deployment → `docs/DEPLOYMENT.md`
- Environment variables → `docs/ENVIRONMENT.md`
- Security changes → `docs/SECURITY.md`
