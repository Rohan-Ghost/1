# Codebase Map

## Directory Structure

```
zappora-saas-main/
├── amplify/                    # AWS Amplify Gen 2 backend
│   ├── backend.ts              # Main CDK stack (DynamoDB, Lambda, API GW)
│   ├── auth/resource.ts        # Cognito auth definition (scaffold)
│   ├── data/resource.ts        # Amplify Data schema (Todo scaffold)
│   └── tsconfig.json
├── frontend/                   # Static web application
│   ├── index.html              # Landing page
│   ├── Early-access.html       # Early access form
│   ├── preview.html            # App preview entry
│   ├── preview/s.html          # Preview sub-page
│   ├── auth/                   # OAuth callback
│   │   ├── callback.html
│   │   ├── callback.js
│   │   └── callback.css
│   ├── components/             # Shared UI components
│   │   ├── auth/               # Cognito auth module
│   │   ├── header*.html/js/css # App and website headers
│   │   ├── app-header*         # Dashboard header
│   │   ├── website-header*     # Marketing header
│   │   └── notification.js
│   ├── deploy/                 # Deploy & onboarding flow
│   │   ├── deploy.html/js/css
│   │   ├── api/
│   │   │   ├── deploy-api.js   # Onboarding API client + simulation
│   │   │   └── pricing-api.js
│   │   └── components/
│   │       ├── onboarding.js   # Multi-step wizard
│   │       ├── pricing.js
│   │       ├── billing.js
│   │       ├── checkout.js
│   │       └── deployment.js
│   └── dashboard/              # Post-deploy dashboard
│       ├── dashboard.html/js/css
│       └── dashboard-auth-guard.js
├── zappora-backend/            # Python Lambda code
│   ├── api/
│   │   ├── entry.py            # App generation handler
│   │   ├── auth.py             # Session/JWT mock for onboarding
│   │   ├── billing.py          # Trial activation, contact sales
│   │   ├── create_order.py     # Razorpay order creation
│   │   └── projects.py         # Workspace/deployment handlers
│   ├── agents/
│   │   ├── supervisor.py       # Bedrock supervisor agent
│   │   ├── deploy_agent.py     # Deployment agent
│   │   └── validation_agent.py
│   ├── services/
│   │   ├── bedrock_service.py  # Bedrock agent runtime
│   │   ├── dynamodb_service.py # Project persistence
│   │   ├── amplify_service.py  # Amplify deploy (stub)
│   │   └── policy_engine.py    # Content policy classification
│   ├── infra/
│   │   └── database_schema.sql # Reference relational schema
│   └── requirements.txt
├── docs/                       # Documentation
├── package.json                # Node deps (Amplify CLI, CDK)
└── .gitignore
```

## Entry Points

| Entry | File | Purpose |
|-------|------|---------|
| Web landing | `frontend/index.html` | Marketing / entry |
| App preview | `frontend/preview.html` | Generated app preview |
| Deploy flow | `frontend/deploy/deploy.html` | Pricing + onboarding |
| Dashboard | `frontend/dashboard/dashboard.html` | Workspace management |
| OAuth callback | `frontend/auth/callback.html` | Cognito PKCE callback |
| Lambda (signup) | `amplify/backend.ts` → `index.handler` | Early access (handler TBD in asset) |
| Lambda (generate) | `zappora-backend/api/entry.py` | AI app generation |
| Lambda (payments) | `zappora-backend/api/create_order.py` | Razorpay orders |

## Shared Utilities

| Utility | Location | Purpose |
|---------|----------|---------|
| `AuthService` | `frontend/components/auth/auth-service.js` | Cognito login/signup/OAuth |
| `TokenManager` | `frontend/components/auth/token-manager.js` | Token storage and refresh |
| `DeployAPI` | `frontend/deploy/api/deploy-api.js` | Onboarding API + simulation |
| `policy_engine` | `zappora-backend/services/policy_engine.py` | Content domain classification |
| `dynamodb_service` | `zappora-backend/services/dynamodb_service.py` | Project CRUD |

## Configuration Files

| File | Purpose |
|------|---------|
| `amplify/backend.ts` | AWS infrastructure definition |
| `frontend/components/auth/cognito-config.js` | Cognito pool/client config |
| `package.json` | Node.js dependencies and scripts |
| `zappora-backend/requirements.txt` | Python Lambda dependencies |

## Important Notes

- No root `README.md` exists.
- `amplify/data/resource.ts` contains Amplify scaffold (Todo model) — not actively used.
- `amplify/auth/resource.ts` defines email login but is not wired into `backend.ts`.
- Frontend uses sessionStorage/localStorage for onboarding and dashboard state.
