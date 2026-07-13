# Zappora Deployment Onboarding Architecture

## Frontend Flow

1. `frontend/preview.html` hands off preview metadata into session storage.
2. `frontend/deploy/deploy.html` keeps the existing pricing page intact.
3. Clicking `Start 14-Day Free Trial` opens `components/onboarding.js`.
4. Onboarding collects authentication, verification, workspace, organization, platform, domain, feature, and billing configuration.
5. `api/deploy-api.js` persists onboarding state, creates the trial, starts deployment, and polls progress.
6. On success, the runtime stores `zappora_dashboard_state` and redirects the user into `frontend/dashboard/dashboard.html`.

## Backend Services

- Authentication:
  - Cognito or external OAuth broker issues JWT access tokens.
  - Rotating refresh tokens are stored in secure cookies.
  - Email verification blocks workspace creation until confirmed.
- Subscription Validation:
  - Stripe, Razorpay, UPI, Google Pay, Apple Pay, and card method metadata are normalized into a subscription aggregate.
  - Coupons and promo codes are validated before the trial activates.
- Workspace Validation:
  - Workspace and organization payloads are validated server-side.
  - The generated preview app becomes `primaryApp` in the workspace during creation.
- Deployment Queue:
  - API writes a deployment job to DynamoDB and pushes an event to EventBridge.
- Orchestration:
  - EventBridge invokes AWS Step Functions.
  - Step Functions fan out to Amplify, Lambda, DynamoDB, Route53, ACM, SES, SNS, and app-build workers.
- Status Updates:
  - Deployment progress is published as stage checkpoints.
  - The frontend polls for deterministic progress state instead of showing a spinner.

## AWS Reference Topology

- API Gateway
- AWS Lambda
- Amazon Cognito
- AWS Step Functions
- AWS Amplify Hosting
- DynamoDB
- CloudFront
- Route53
- AWS Certificate Manager
- Amazon SES
- Amazon SNS
- Amazon EventBridge

## Security Controls

- JWT access tokens with short TTLs
- Rotating refresh tokens
- CSRF protection for state-changing endpoints
- RBAC for owner, admin, staff, and support roles
- Request schema validation
- Rate limiting at API Gateway and Lambda layers
- Secure cookie flags in production
- Input sanitization and output encoding
- CSP headers on web delivery
- Audit logging for auth, billing, domain, and deployment events
