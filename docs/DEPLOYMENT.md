# Deployment

## Frontend Deployment

### Static Hosting

The frontend is pure HTML/CSS/JS with no build step.

**Options:**
1. AWS Amplify Hosting (recommended)
2. S3 + CloudFront
3. Local static server for development

### Local Development

```bash
# Serve frontend locally (any static server)
npx serve frontend
# or
python -m http.server 8080 --directory frontend
```

### Amplify Hosting (Planned)

1. Connect repository to Amplify Console
2. Set build settings (no build command needed)
3. Set artifact directory to `frontend/`
4. Deploy

## Backend Deployment

### Amplify Sandbox (Development)

```bash
npm install
npx ampx sandbox
```

Creates/updates CloudFormation stack with DynamoDB, Lambda, API Gateway.

### Pipeline Deploy (CI/CD)

```bash
npx ampx pipeline-deploy --branch main --app-id <APP_ID>
```

### Lambda Code Updates

Lambda code is packaged from `zappora-backend/` directory via:
```typescript
Code.fromAsset("zappora-backend")
```

Changes to Python files require redeployment of the Amplify stack.

### Platform API Lambda (`zappora-platform-api`)

Pushing to git does not deploy. There is no CI/CD, so a fix is live only after this runs:

```powershell
$env:AWS_PROFILE = "zappora"; powershell -File scripts\deploy-lambda-umb7hbo965.ps1
```

The script stops before changing anything in AWS if a check fails:

1. Confirms account `343665659284`.
2. `scripts/check_dynamodb_key_schema.py` compares live table keys with `config/aws-production.json` → `dynamodb.keySchemas`. Writers are unit-tested against the same config (`tests/test_dynamodb_key_schema.py`).
3. `scripts/build_lambda_package.py` builds for python3.12 / manylinux x86_64, applies `scripts/lambda_patches/razorpay_1.4.1_client.py`, and rejects packages with Windows binaries, a `pkg_resources` import, or missing handlers. Never package with plain `pip install -t` on Windows.
4. Prints each target's previous `CodeSha256` (rollback), updates only Lambdas that exist, and checks that the deployed `CodeSha256` matches the local package.
5. Smoke-tests OPTIONS on `/payments/create-order` and `/api/v1/onboarding`.

If you change a table's key schema, update `dynamodb.keySchemas` and the writer in the same change.

## Customer App Deployment (Target Flow)

Documented in `deployment-onboarding-architecture.md`:

1. User completes onboarding → deployment job created
2. Job written to DynamoDB + EventBridge event
3. Step Functions orchestrates:
   - Amplify app creation
   - Lambda function provisioning
   - DynamoDB table creation
   - CloudFront distribution
   - Route53 DNS record
   - ACM certificate
   - SES domain verification
   - SNS topic setup
   - Platform builds (Android, iOS, PWA)
4. Status checkpoints published for frontend polling
5. On completion → live domain + API URL returned

**Current state:** Deployment stages are simulated in `deploy-api.js` and `projects.py`.

## Deployment Stages

| Stage ID | Label | Duration (simulated) |
|----------|-------|---------------------|
| workspace | Workspace Created | 8s |
| subscription | Subscription Verified | 7s |
| tenant | Tenant Created | 8s |
| aws | AWS Resources Prepared | 12s |
| amplify | Amplify Provisioned | 12s |
| lambda | Lambda Functions Ready | 10s |
| dynamo | DynamoDB Tables Ready | 7s |
| cloudfront | CloudFront Configured | 9s |
| android | Building Android | 16s |
| ios | Building iOS | 18s |
| pwa | Packaging PWA | 7s |
| finalize | Running Final Validation | 6s |

## Environment Promotion

| Environment | Branch | Deploy Method |
|-------------|--------|--------------|
| Development | feature/* | `ampx sandbox` |
| Staging | staging | `ampx pipeline-deploy` |
| Production | main | `ampx pipeline-deploy` |

## Rollback

- **Frontend:** Redeploy previous commit via Amplify Console
- **Lambda:** Redeploy previous Amplify stack version
- **Infrastructure:** CloudFormation stack rollback on failure

## Post-Deploy Verification

- [ ] `POST /signup` returns 200
- [ ] Cognito login flow completes
- [ ] Deploy onboarding wizard loads
- [ ] Razorpay test order creates successfully
- [ ] CloudWatch logs show structured JSON output
