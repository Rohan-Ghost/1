# Infrastructure

## Cloud Architecture

```
                    ┌─────────────┐
                    │  Route53    │ (planned)
                    └──────┬──────┘
                           │
                    ┌──────▼──────┐
                    │ CloudFront  │ (planned)
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
       ┌──────▼─────┐ ┌───▼────┐ ┌─────▼──────┐
       │  Amplify   │ │ API GW │ │  Cognito   │
       │  Hosting   │ │        │ │  User Pool │
       └────────────┘ └───┬────┘ └────────────┘
                          │
                    ┌─────▼─────┐
                    │  Lambda   │
                    └─────┬─────┘
                          │
              ┌───────────┼───────────┐
              │           │           │
       ┌──────▼──┐ ┌─────▼────┐ ┌───▼──────┐
       │DynamoDB │ │ Bedrock  │ │ Razorpay │
       └─────────┘ └──────────┘ └──────────┘
```

## Networking

| Component | Configuration |
|-----------|--------------|
| API Gateway | Public REST endpoint |
| Lambda | VPC not required (default) |
| Cognito | Public hosted UI |
| DynamoDB | VPC endpoint optional for production |

## DNS

- **Planned:** Route53 hosted zones for `zappora.app` and customer subdomains
- **Domain modes:** Subdomain (`*.zappora.app`) or custom domain
- **Validation:** `deploy-api.validateDomain` (simulated)

## Load Balancing

- API Gateway handles API load balancing
- CloudFront distributes static frontend and deployed apps
- No ALB/NLB currently required

## CDN

- CloudFront for frontend assets and deployed customer apps
- Cache policies for static assets; no-cache for API routes

## Storage

| Type | Service | Purpose |
|------|---------|---------|
| Runtime data | DynamoDB | Projects, plans, payments, early access |
| Relational (planned) | RDS/Aurora PostgreSQL | Workspaces, subscriptions, audit |
| Static assets | S3 (via Amplify Hosting) | Frontend HTML/CSS/JS |
| Generated code | DynamoDB JSON / S3 (planned) | AI-generated app artifacts |

## Compute

| Workload | Service |
|----------|---------|
| API handlers | Lambda (Python 3.10) |
| AI generation | Bedrock Agents |
| Deployment orchestration | Step Functions (planned) |
| App builds | Lambda / CodeBuild (planned) |

## Scaling

| Component | Strategy |
|-----------|----------|
| Lambda | Auto-scales per invocation |
| DynamoDB | On-demand capacity |
| API Gateway | Account-level throttling (10K RPS default) |
| CloudFront | Global edge network |
| Cognito | Managed scaling |

## Disaster Recovery

| Component | RPO | RTO | Strategy |
|-----------|-----|-----|----------|
| DynamoDB | Near-zero | Minutes | Point-in-time recovery (enable PITR) |
| Cognito | N/A | Hours | User pool export/import |
| Lambda code | Zero | Minutes | Redeploy from git |
| Frontend | Zero | Minutes | Redeploy static assets |
| PostgreSQL (planned) | 5 min | 30 min | RDS automated backups + Multi-AZ |

## Infrastructure as Code

- **Tool:** AWS Amplify Gen 2 with CDK constructs
- **Entry:** `amplify/backend.ts`
- **State:** Managed by Amplify (CloudFormation stacks)
