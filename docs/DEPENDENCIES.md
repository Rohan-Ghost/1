# Dependencies

## Node.js (Root)

Defined in `package.json`:

| Package | Version | Purpose |
|---------|---------|---------|
| `@aws-amplify/backend` | ^1.22.0 | Amplify Gen 2 backend framework |
| `aws-amplify` | ^5.3.33 | Amplify client SDK |
| `@aws-amplify/backend-cli` | 1.8.2 (dev) | Amplify CLI (`ampx`) |
| `aws-cdk-lib` | 2.234.1 (dev) | AWS CDK constructs |
| `constructs` | 10.3.0 (dev) | CDK construct library |
| `esbuild` | 0.28.0 (dev) | JS bundler |
| `tsx` | 4.21.0 (dev) | TypeScript execution |
| `typescript` | ^5.9.3 (dev) | TypeScript compiler |

### Install

```bash
npm install
```

## Python (Lambda)

Defined in `zappora-backend/requirements.txt`:

| Package | Version | Purpose |
|---------|---------|---------|
| `boto3` | 1.34.144 | AWS SDK (DynamoDB, Bedrock, etc.) |
| `razorpay` | 1.4.1 | Razorpay payment API |
| `python-jose[cryptography]` | 3.3.0 | JWT validation (Cognito JWKS) |

### Install

```bash
pip install -r zappora-backend/requirements.txt
```

## Frontend Dependencies

No npm dependencies. Frontend uses:
- Browser APIs (fetch, localStorage, sessionStorage)
- ES modules (native import/export)
- Cognito Hosted UI (external)

## AWS Service Dependencies

| Service | SDK | Used By |
|---------|-----|---------|
| DynamoDB | boto3 | dynamodb_service, create_order |
| Bedrock Agent Runtime | boto3 | bedrock_service |
| Cognito | REST API (frontend), jose (backend) | auth-service, create_order |
| API Gateway | CDK | amplify/backend.ts |
| Lambda | CDK | amplify/backend.ts |

## External Service Dependencies

| Service | SDK/Library | Used By |
|---------|------------|---------|
| Razorpay | razorpay Python SDK | create_order.py |
| Google OAuth | Cognito federation | auth-service.js |

## Dependency Update Policy

1. Pin major versions in requirements.txt
2. Test in sandbox before production deploy
3. Review security advisories monthly
4. Update `CHANGELOG.md` for dependency bumps

## Known Version Constraints

| Constraint | Reason |
|-----------|--------|
| Python 3.10 | Lambda runtime in amplify/backend.ts |
| aws-cdk-lib 2.234.1 | Pinned for Amplify Gen 2 compatibility |
| @aws-amplify/backend-cli 1.8.2 | Pinned for reproducible deploys |

## Dependency Graph

```
package.json
  └── @aws-amplify/backend
        └── aws-cdk-lib
              └── Lambda, DynamoDB, API Gateway

requirements.txt
  ├── boto3 → AWS services
  ├── razorpay → Payment API
  └── python-jose → JWT validation

frontend (no npm deps)
  └── Cognito Hosted UI (CDN)
  └── Google OAuth (via Cognito)
```
