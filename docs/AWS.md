# AWS Services

## Services Used

| Service | Purpose | Status |
|---------|---------|--------|
| **API Gateway** | REST API for signup and planned deploy API | Deployed (signup) |
| **Lambda** | Python backend handlers | Deployed |
| **DynamoDB** | Early access, projects, plans, payments | Deployed / planned |
| **Cognito** | User authentication (email + Google OAuth) | Deployed |
| **Amplify Hosting** | Frontend static hosting (planned) | Scaffold |
| **Amplify Gen 2** | Infrastructure as code | Deployed |
| **Bedrock** | AI agent for app generation | Code ready |
| **Step Functions** | Deployment orchestration | Planned |
| **EventBridge** | Deployment event routing | Planned |
| **CloudFront** | CDN for deployed apps | Planned |
| **Route53** | DNS for custom domains | Planned |
| **ACM** | SSL certificates | Planned |
| **SES** | Transactional email | Planned |
| **SNS** | Notifications | Planned |

---

## API Gateway

| Attribute | Detail |
|-----------|--------|
| **Purpose** | HTTP entry point for Lambda functions |
| **Configuration** | REST API in `amplify/backend.ts` |
| **Routes** | `POST /signup` |
| **Permissions** | Lambda integration on signup resource |
| **Cost** | Pay per request (~$3.50/million) |
| **Security** | Rate limiting planned; no authorizer on signup |
| **Failure** | 502 if Lambda fails; API GW throttling at account limit |
| **Monitoring** | CloudWatch metrics (Count, Latency, 4XX, 5XX) |

---

## Lambda

| Attribute | Detail |
|-----------|--------|
| **Purpose** | Business logic execution |
| **Runtime** | Python 3.10 |
| **Handlers** | `entry.py`, `create_order.py`, signup handler |
| **Configuration** | `Code.fromAsset("zappora-backend")` |
| **Permissions** | DynamoDB read/write (EarlyAccess table) |
| **Env vars** | `TABLE_NAME`, Razorpay, Cognito, DynamoDB table names |
| **Cost** | Pay per invocation + duration |
| **Security** | IAM execution role, env var secrets |
| **Failure** | Retry on async; sync returns 500 |
| **Monitoring** | Structured JSON logs in CloudWatch |

---

## DynamoDB

| Attribute | Detail |
|-----------|--------|
| **Purpose** | NoSQL data store |
| **Tables** | EarlyAccess, zappora-projects, plans, payments |
| **Configuration** | PAY_PER_REQUEST billing |
| **Permissions** | Lambda execution role per table |
| **Cost** | On-demand pricing per RCU/WCU |
| **Security** | IAM policies, encryption at rest (default) |
| **Failure** | Throttling under extreme load; auto-scale with on-demand |
| **Monitoring** | ConsumedReadCapacity, ConsumedWriteCapacity, throttles |

---

## Cognito

| Attribute | Detail |
|-----------|--------|
| **Purpose** | User pools, OAuth, token management |
| **Configuration** | `cognito-config.js`, `amplify/auth/resource.ts` |
| **Permissions** | Public client (PKCE), Google identity provider |
| **Cost** | Free tier: 50K MAU |
| **Security** | PKCE, hosted UI, JWKS validation |
| **Failure** | Token refresh failure → re-login |
| **Monitoring** | Cognito console sign-in metrics |

---

## Bedrock

| Attribute | Detail |
|-----------|--------|
| **Purpose** | AI agent for app code generation |
| **Configuration** | Agent ID `SUPERVISOR_AGENT`, alias `TSTALIASID` |
| **Permissions** | Lambda needs `bedrock:InvokeAgent` |
| **Cost** | Per input/output token |
| **Security** | IAM policy scoped to agent ARN |
| **Failure** | Returns 500 from entry.py |
| **Monitoring** | Bedrock invocation metrics |

---

## Step Functions (Planned)

| Attribute | Detail |
|-----------|--------|
| **Purpose** | Multi-step deployment orchestration |
| **Stages** | Amplify, Lambda, DynamoDB, Route53, ACM, SES, SNS, app builds |
| **Trigger** | EventBridge event on deployment job creation |
| **Permissions** | State machine role with per-service policies |
| **Cost** | Per state transition |
| **Security** | Least-privilege state machine role |
| **Failure** | Retry policies per step; dead-letter queue |
| **Monitoring** | Execution history, CloudWatch alarms |

---

## IAM Dependencies

| Resource | Required Permissions |
|----------|-------------------|
| Lambda (signup) | `dynamodb:PutItem`, `dynamodb:GetItem` on EarlyAccess |
| Lambda (generate) | `bedrock:InvokeAgent`, `dynamodb:PutItem` on zappora-projects |
| Lambda (payments) | `dynamodb:GetItem`, `dynamodb:PutItem` on plans/payments |
| Step Functions (planned) | Amplify, Lambda, DynamoDB, Route53, ACM, SES, SNS |

## Cost Considerations

- DynamoDB on-demand: low cost at current scale
- Lambda: minimal with low traffic
- Bedrock: highest variable cost — monitor token usage
- Cognito: free tier sufficient for early stage
- Step Functions: cost scales with deployment frequency

## Regional Deployment

Primary region: **us-east-1** (Cognito, Lambda, DynamoDB).

Consider multi-region for production (CloudFront global, Cognito in primary).
