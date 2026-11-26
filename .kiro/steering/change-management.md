---
inclusion: always
---

# Zappora — Change Management

## Uncommitted Changes (Git Status at Audit Time)

Two files have uncommitted modifications on branch `main`:
- `zappora-backend/services/artifact_service.py` — modified
- `zappora-backend/tenant_runtime/api.py` — modified

**Do not overwrite these changes.** Read the current file content before making any modifications.

## Branch Policy

- Current branch: `main` (single branch — no staging/feature branch workflow observed).
- No CI/CD pipeline detected (no `.github/workflows/`, no CodePipeline config).
- All changes go directly to `main`. This increases risk of breaking production.

## Before Any Change

1. Read `git status` to identify uncommitted changes.
2. Read the target file — understand current implementation, dependencies, consumers.
3. Identify the tests that cover the changed code.
4. Create a concise plan — state affected files, risk, and expected outcome.
5. For security-sensitive changes: state the threat model impact explicitly.

## Requires Explicit Approval Before Implementation

| Category | Examples |
|----------|---------|
| Production deployments | Any Lambda deploy, Amplify deploy, CDK deploy |
| Infrastructure changes | New AWS resources, IAM policy changes, DNS changes |
| Database changes | New DynamoDB tables, GSI changes, data migrations |
| Auth architecture | Cognito config, JWT signing, session handling |
| Payment system | Razorpay key rotation, webhook URL changes |
| Dependency upgrades | Major version bumps (`boto3`, `razorpay`, `python-jose`) |
| Secrets | Any rotation, addition, or modification of credentials |
| Step Functions | ASL changes deployed to production |
| Cognito | User pool changes, app client changes, OAuth provider changes |
| CloudFront | Distribution config, cache policy, response headers |

## Safe to Implement Without Approval (Low Risk)

- Bug fixes with passing tests and no behavior change for passing cases.
- Adding tests for existing untested code.
- Documentation updates that reflect existing behavior.
- Adding input validation that rejects previously-accepted invalid input.
- Updating `docs/` files to match current implementation.
- Creating new Kiro steering files and agents.

## Definition of Done

A task is complete only when ALL applicable conditions are met:

- [ ] Requirements implemented and match the stated scope
- [ ] Acceptance criteria verifiable
- [ ] Relevant tests written and passing
- [ ] No unrelated files modified
- [ ] Type hints present on new functions
- [ ] No new hardcoded secrets or resource names
- [ ] No regression in existing tests
- [ ] `docs/` updated if architecture, API, auth, or env vars changed
- [ ] Git diff reviewed — no unintended changes

If any condition is not met, report the task as **PARTIALLY COMPLETE** with explicit gaps listed.

## Destructive Operations — Never Without Approval

- `git reset --hard` or `git push --force`
- `aws dynamodb delete-table`
- `aws lambda delete-function`
- `aws cloudformation delete-stack`
- `aws amplify delete-app`
- Removing IAM policies or roles
- Dropping DynamoDB GSIs
- Revoking Cognito app client
