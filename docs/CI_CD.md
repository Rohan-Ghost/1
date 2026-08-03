# CI/CD

## Current State

No CI/CD pipeline is configured in the repository. Deployment is manual via Amplify CLI.

## Recommended Pipeline

### GitHub Actions (Suggested)

```yaml
# .github/workflows/deploy.yml (not yet created)
name: Deploy
on:
  push:
    branches: [main, staging]

jobs:
  deploy-backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: 20
      - run: npm ci
      - run: npx ampx pipeline-deploy --branch ${{ github.ref_name }}

  deploy-frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
      - run: aws amplify start-deployment --app-id $APP_ID --branch-name main
```

## Deployment Tools

| Tool | Purpose |
|------|---------|
| `npx ampx sandbox` | Local dev environment |
| `npx ampx pipeline-deploy` | Branch-based deployment |
| Amplify Console | Manual deploys, rollbacks |
| AWS CDK | Infrastructure changes via `amplify/backend.ts` |

## Branch Strategy

| Branch | Environment | Auto-deploy |
|--------|-------------|-------------|
| `main` | Production | Yes (when CI configured) |
| `staging` | Staging | Yes |
| `feature/*` | Sandbox | Manual (`ampx sandbox`) |

## Pre-Deploy Checks (Recommended)

- [ ] No secrets in diff
- [ ] Python syntax valid
- [ ] Amplify synth succeeds
- [ ] Manual smoke test on sandbox

## Artifact Management

| Artifact | Source | Destination |
|----------|--------|-------------|
| Lambda code | `zappora-backend/` | Lambda via CDK asset |
| Frontend | `frontend/` | Amplify Hosting / S3 |
| Amplify outputs | Generated at deploy | `amplify_outputs.json` (gitignored) |

## Secrets in CI

Store in GitHub Actions secrets or AWS Secrets Manager:
- `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`
- `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`
- Amplify app ID

## Rollback Procedure

1. Identify last good commit
2. Revert or cherry-pick fix
3. Push to target branch
4. Pipeline redeploys automatically
5. Verify via smoke tests

## Future: Testing in CI

```yaml
test-backend:
  steps:
    - run: pip install -r zappora-backend/requirements.txt
    - run: pytest zappora-backend/tests/
```

No test directory exists yet. See `TESTING.md`.
