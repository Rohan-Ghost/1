---
inclusion: fileMatch
fileMatchPattern: "scripts/**,infra/**,zappora-backend/services/**,zappora-backend/provisioning/**"
---

# Zappora — AWS Standards

## Account and Region

- Account: `386441242657` · Region: `us-east-1` (all resources except Device Farm: `us-west-2`).
- CLI profile: `zappora` when available.
- Never operate against another AWS account. Verify before any AWS CLI or SDK call.
- Resource name source of truth: `config/aws-production.json`.

## Approved Services (in use — verified)

| Service | Usage |
|---------|-------|
| Lambda | All backend compute |
| API Gateway HTTP API | Platform API (`umb7hbo965`) + 3 tenant APIs |
| DynamoDB | All data storage (8 tables) |
| Step Functions | SF1 preview pipeline + SF2 generation pipeline |
| Cognito | User pool `us-east-1_QV5rdAsN8` |
| Amplify | Frontend hosting + tenant app hosting |
| S3 | Preview artifacts (`zappora-previews-prod-sf1`), tenant artifacts |
| CloudFront | CDN for frontend + previews (`E3QNG00FON1BAQ`, `ER5V9LFDEN3K4`) |
| Bedrock | AI agent runtime (`bedrock-agent-runtime`) |
| EventBridge Pipes | Payment → SF2 trigger (`sf2-trigger-pipe`) |
| SQS | SF2 deploy queue (`SF2_DEPLOY_QUEUE_URL`) |
| SES | Tenant email (`noreply@zappora.co`) |
| CodeBuild | Mobile APK build (`zappora-mobile-apk-build`) |
| CloudWatch Logs | Lambda logs, custom metrics namespace `Zappora/API` |
| Route53 | Hosted zone `Z03371671AGZU0W8II65W` |
| ACM | TLS certificates |
| Device Farm | UI testing (us-west-2) |
| Amazon Location | Place index `zappora-tenant-places` |

## Do Not Introduce Without Approval

- VPC / subnets / NAT Gateway (cost: ~$30/month minimum; only needed for Scale Zone B).
- RDS / Aurora (not in current architecture).
- ECS / EKS / Fargate.
- New CloudFront distributions.
- New Cognito user pools.
- New AWS accounts or cross-account roles.
- SNS (not yet wired — push notifications gap S-02).

## IAM Rules

- Lambda execution roles: least privilege. Grant only the specific DynamoDB tables, S3 buckets, and service APIs that function actually calls.
- Never use `*` resources in production policies.
- Cognito Admin APIs (`AdminCreateUser`, `AdminSetUserPassword`, `AdminConfirmSignUp`, `AdminUpdateUserAttributes`) require explicit grant — currently a gap (X-04).
- Never escalate privileges without explicit approval.
- Review `scripts/cognito-admin-provision-policy.json` for the minimum required Cognito policy.

## Infrastructure as Code

- Step Function ASL definitions: `infra/step-functions/*.asl.json` — this is the source of truth.
- CDK stacks: `infra/cdk/` — do not deploy CDK without reviewing the diff first.
- Never manually modify production infrastructure without updating the corresponding IaC file.
- Deployment scripts: `scripts/` — PowerShell for AWS CLI operations.

## Deployment Rules

- **No production deployments without explicit user approval.**
- Lambda deployments: `scripts/deploy-lambda-umb7hbo965.ps1` (platform) and `scripts/deploy-sf2-distributed.ps1` (SF2 stages).
- After any `frontend/runtime/` change: run `scripts/sync-production-runtime-s3.ps1` and invalidate CloudFront `E3QNG00FON1BAQ`.
- After Lambda env changes: use `scripts/restore-lambda-env.ps1` or AWS Console — do not embed secrets in scripts.
- Always verify the active AWS account before destructive operations.

## Cost Controls

- DynamoDB: all tables use PAY_PER_REQUEST — no provisioned capacity surprises.
- Lambda: watch for runaway Bedrock retries (max 6 attempts, exponential backoff — already implemented).
- Bedrock: each SF2 pipeline run invokes multiple Bedrock models. Unbounded retries = unbounded cost. Respect `runtime_budget.py` timeout binding.
- CloudWatch Logs: retention enforced per plan tier (14/30/90 days) in `zone_provisioner.py`. Do not set infinite retention.
- S3 preview artifacts: implement lifecycle policy — previews do not need permanent retention.
- Device Farm: expensive. Run only via explicit script invocation, not automatically.

## Monitoring

- CloudWatch dashboard: `scripts/create-cloudwatch-dashboard.ps1`.
- CloudWatch alarms: `scripts/setup-cloudwatch-alarms.ps1`.
- EMF metrics namespace: `Zappora/API` (platform), `Zappora/Tenant/Launch|Growth|Scale`.
- SLO dashboard: `scripts/setup-slo-dashboard.ps1`.
- Check CloudWatch Logs before claiming a deployment succeeded.

## Environment Separation

- There is **no staging environment** — development happens against production AWS resources.
- This is a critical operational risk. Any test that touches real AWS can affect production.
- Always use environment variable guards (`ZAPPORA_PRODUCTION_AUTH`, `SF2_QUALITY_GATE_STRICT`) to separate dev behavior.
- Do not run `ampx sandbox` — it targets account `723619975529` (a different account). Use HTTP API `umb7hbo965` only.
