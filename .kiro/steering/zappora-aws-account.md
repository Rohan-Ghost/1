---
inclusion: always
---

# Zappora AWS Account

For **all** Zappora-related AWS work (console, CLI, scripts, MCP, debugging, deployments):

- **Account ID:** `343665659284`
- **Region:** `us-east-1`
- **CLI profile:** `zappora` (when available)

## Rules

- Never assume another AWS account for Zappora resources.
- Before checking DynamoDB, Lambda, Step Functions, EventBridge, or API Gateway, confirm the active account is `343665659284`.
- Source of truth for all resource IDs, ARNs, and URLs: `config/aws-production.json`.
- Full infrastructure registry with SOPs: `docs/AWS_INFRASTRUCTURE.md`.

## Key resources

| Resource | Name / ID |
|----------|-----------|
| Platform API Lambda | `zappora-platform-api` |
| Platform HTTP API | `zappora-platform-api-gw` (ID: `6oz1e82lv9`) |
| Platform API endpoint | `https://6oz1e82lv9.execute-api.us-east-1.amazonaws.com` |
| Payments table | `zappora-payments` |
| Tenants table | `zappora-tenants` |
| Projects table | `zappora-projects` |
| SF2 Production Step Function | `zappora-sf2-production-v2` |
| SF2 ARN | `arn:aws:states:us-east-1:343665659284:stateMachine:zappora-sf2-production-v2` |
| SF1 Preview Step Function | `zappora-sf1-preview-pipeline` |
| Cognito Platform Pool | `us-east-1_d1mpo310K` |
| Cognito Tenant Pool | `us-east-1_ggMLq5Bpf` |
| Preview S3 bucket | `zappora-previews-343665659284` |
| Artifact S3 bucket | `zappora-artifacts-343665659284` |
| SF2 deploy queue | `https://sqs.us-east-1.amazonaws.com/343665659284/zappora-sf2-deploy-queue` |
| EventBridge SF2 bus | `zappora-sf2-trigger` |
| Amplify app | `d3gz30dl7px25s` |

If a resource appears empty or missing, verify the signed-in account is `343665659284` first.
