# Architecture

## High-Level Architecture

Zappora is a multi-tier SaaS platform for AI-generated app creation, preview, onboarding, billing, and deployment.

```mermaid
flowchart TB
    subgraph Client
        Browser[Static HTML/JS Frontend]
    end

    subgraph AWS
        CF[CloudFront / Amplify Hosting]
        APIGW[API Gateway]
        Cognito[Amazon Cognito]
        Lambda[AWS Lambda - Python]
        DDB[(DynamoDB)]
        SF[Step Functions - planned]
        Bedrock[Amazon Bedrock Agents]
        EB[EventBridge - planned]
        R53[Route53 / ACM - planned]
        SES[Amazon SES - planned]
    end

    subgraph External
        Razorpay[Razorpay]
        Google[Google OAuth]
    end

    Browser --> CF
    Browser --> APIGW
    Browser --> Cognito
    Cognito --> Google
    APIGW --> Lambda
    Lambda --> DDB
    Lambda --> Bedrock
    Lambda --> Razorpay
    Lambda -.-> SF
    SF -.-> EB
```

## Module Relationships

| Layer | Components | Depends On |
|-------|-----------|------------|
| Presentation | `frontend/` pages, components | Cognito, `/api/v1`, localStorage |
| API | Lambda handlers in `zappora-backend/api/` | Services, agents |
| Services | `services/*.py` | boto3, razorpay, jose |
| Agents | `agents/*.py` | Bedrock, Amplify service |
| Infrastructure | `amplify/backend.ts` | aws-cdk-lib |

## Data Flow

### App Generation
1. User submits prompt via frontend.
2. `entry.py` validates input and runs policy classification.
3. `supervisor.py` invokes Bedrock agent.
4. Result saved to DynamoDB `zappora-projects`.
5. Preview rendered in `frontend/preview.html`.

### Deploy Onboarding
1. Preview metadata stored in sessionStorage.
2. User completes onboarding steps in `onboarding.js`.
3. `deploy-api.js` calls `/api/v1/*` or simulates locally.
4. On success, `zappora_dashboard_state` written; redirect to dashboard.

### Payment Order
1. Authenticated user requests plan checkout.
2. `create_order.py` validates Cognito JWT.
3. Plan fetched from DynamoDB; Razorpay order created.
4. Pending payment record saved; order returned to frontend.

## Request Lifecycle (Protected API)

```
Client → API Gateway → Lambda
  → Parse headers/body
  → Validate JWT (Cognito JWKS)
  → Business logic
  → DynamoDB / external API
  → JSON response + CORS headers
```

## Service Boundaries

| Service | Responsibility | Boundary |
|---------|---------------|----------|
| Frontend | UX, auth token storage, API client | No business persistence |
| Auth (Cognito) | Identity, OAuth, token issuance | External to app code |
| Lambda API | Validation, orchestration, integrations | Stateless per request |
| DynamoDB | Runtime data (projects, plans, payments, early access) | No relational joins |
| Bedrock | AI code generation | Invoked via agent runtime |
| Razorpay | Payment order creation | Webhook handling planned |

## Deployment Topology (Target)

See `deployment-onboarding-architecture.md` for the full target flow:

- EventBridge triggers Step Functions on deployment job creation.
- Step Functions provisions Amplify, Lambda, DynamoDB, Route53, ACM, SES, SNS.
- Frontend polls deployment status via `/api/v1/deploy/{id}`.

**Note:** Step Functions orchestration is documented but not yet implemented in code. Current deployment progress is simulated.

## Technology Stack

| Component | Technology |
|-----------|-----------|
| Frontend | HTML5, CSS3, Vanilla JS (ES modules) |
| Backend | Python 3.10, AWS Lambda |
| IaC | AWS Amplify Gen 2, CDK (TypeScript) |
| Auth | Amazon Cognito (email + Google OAuth) |
| Database (runtime) | DynamoDB |
| Database (reference) | PostgreSQL schema in `database_schema.sql` |
| AI | Amazon Bedrock Agents |
| Payments | Razorpay (+ Stripe planned) |
