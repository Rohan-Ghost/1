# Observability

## Logging

### Lambda (Structured JSON)

`create_order.py` implements structured JSON logging for CloudWatch Insights:

```json
{
  "timestamp": "2026-08-03T12:00:00Z",
  "level": "info",
  "stage": "JWT_VALIDATE",
  "message": "Validating Bearer token",
  "request_id": "abc-123"
}
```

**Log stages:** `START_REQUEST`, `JWT_VALIDATE`, `JWT_VALID`, `DYNAMO_PLAN_LOOKUP`, `RAZORPAY_CREATE_ORDER`, `RETURNING_RESPONSE`, etc.

### Frontend

- `console.error` for auth failures
- No structured logging SDK yet

### Recommended Additions

- AWS X-Ray tracing on Lambda and API Gateway
- Frontend error reporting (Sentry or CloudWatch RUM)
- Audit log writes to `audit_logs` table

## Tracing

| Component | Tool | Status |
|-----------|------|--------|
| Lambda | AWS X-Ray | Not configured |
| API Gateway | X-Ray integration | Not configured |
| Step Functions | Built-in execution history | Planned |
| Frontend | Browser performance API | Not configured |

## Metrics

### CloudWatch (Available)

| Metric | Source |
|--------|--------|
| Lambda Invocations | AWS/Lambda |
| Lambda Duration | AWS/Lambda |
| Lambda Errors | AWS/Lambda |
| API Gateway 4XX/5XX | AWS/ApiGateway |
| DynamoDB Throttles | AWS/DynamoDB |
| Cognito Sign-ins | AWS/Cognito |

### Custom Metrics (Recommended)

| Metric | Purpose |
|--------|---------|
| `DeploymentsStarted` | Track deployment volume |
| `DeploymentsFailed` | Alert on failure rate |
| `TrialActivations` | Business metric |
| `PaymentOrdersCreated` | Revenue funnel |
| `BedrockInvocations` | AI cost tracking |
| `PolicyBlocks` | Content policy enforcement |

## Dashboards (Recommended)

1. **API Health** — Lambda errors, latency p50/p99, API GW 5XX
2. **Business** — Trials, payments, deployments
3. **AI Costs** — Bedrock invocations, token usage
4. **Auth** — Cognito sign-ins, failed logins

## Alerts (Recommended)

| Alert | Condition | Severity |
|-------|-----------|----------|
| Lambda error rate | > 5% in 5 min | Critical |
| API latency | p99 > 5s | Warning |
| Payment failures | > 3 in 10 min | Critical |
| DynamoDB throttling | Any throttle event | Warning |
| Deployment failures | Any failed execution | Critical |

## Runbooks

### Lambda 500 Errors

1. Check CloudWatch logs for `stage: "ERROR"` entries
2. Verify environment variables are set
3. Check IAM permissions for DynamoDB/Bedrock
4. Redeploy if code issue

### Payment Order Failures

1. Check `RAZORPAY_*` env vars
2. Verify plan exists in `PLANS_TABLE`
3. Check Razorpay dashboard for API errors
4. Review JWT validation logs

### Cognito Auth Failures

1. Verify Cognito config in `cognito-config.js`
2. Check redirect URI matches Cognito app client settings
3. Verify Google identity provider is configured
4. Check PKCE state expiry (10 min)

### Deployment Stuck

1. Check deployment status via `getDeploymentStatus`
2. Review Step Functions execution (when implemented)
3. Check EventBridge event delivery
4. Manual retry via dashboard (planned)

## Incident Response

1. **Detect** — CloudWatch alarm or user report
2. **Triage** — Check dashboards and logs
3. **Mitigate** — Rollback, disable feature flag, scale
4. **Resolve** — Fix root cause, deploy patch
5. **Post-mortem** — Document in `CHANGELOG.md`, update runbooks
