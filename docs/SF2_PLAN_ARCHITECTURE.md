# SF2 Plan-Tier Architecture (Launch / Growth / Scale)

Production deployments use **different AWS architecture per billing plan**. After payment, each tenant app is wired to its plan's API Gateway, feature modules, and hosting tier.

## Plan comparison

| | Launch | Growth | Scale |
|---|--------|--------|-------|
| Scale profile | SP-100K | SP-1M | SP-10M |
| Compliance zone | A | A | B |
| Tenant API Gateway | `zappora-launch-tenant-api` | `zappora-growth-tenant-api` | `zappora-scale-tenant-api` |
| Web hosting | Amplify (+ CloudFront CDN) | Amplify (+ CloudFront CDN) | Amplify (+ CloudFront CDN) |
| Throttle (burst/rate) | 500 / 1000 | 2000 / 5000 | 10000 / 20000 |

### Features by plan

- **Launch:** auth, analytics, email, services catalog
- **Growth:** Launch + booking, CRM, payments (Razorpay), WhatsApp, maps
- **Scale:** Growth + inventory, push notifications, API access keys, white-label branding

Platform API (`umb7hbo965`) remains for Zappora billing, preview, and onboarding. **Tenant runtime traffic** uses the plan-specific gateway stored on each tenant record (`api_url`).

## SF2 pipeline stages

1. LoadProjectConfig
2. SegregateByPlanAndFeatures
3. **ApplyPlanArchitecture** — resolves gateway, hosting, modules
4. ComplianceZoneRouter → … → DeployProduction
5. **DeploymentManifest** — writes `manifests/{projectId}/deployment-manifest.json` to S3

## Per-app deployment manifest

After each successful deploy, a manifest is stored at:

```
s3://zappora-previews-prod-sf1/manifests/{projectId}/deployment-manifest.json
```

HTTPS (via CloudFront):

```
https://d1m9w6nt5ms7rk.cloudfront.net/manifests/{projectId}/deployment-manifest.json
```

The manifest includes:

- Plan tier and included features
- Selected platforms (web / android / ios)
- Live URLs (Amplify branch, API base URL)
- API Gateway name/ID, Lambda ARN, DynamoDB tables
- Cognito pool/client IDs
- Mobile artifact URLs
- CloudWatch log group for debugging

## Setup: three tenant API Gateways

```powershell
$env:AWS_PROFILE = "zappora"
powershell -File scripts\setup-plan-api-gateways.ps1
```

Then set Lambda env on `sf2-hybrid-pipeline` and `Order-Creation-Lambda`:

- `LAUNCH_TENANT_API_ID` / `LAUNCH_TENANT_API_BASE_URL`
- `GROWTH_TENANT_API_ID` / `GROWTH_TENANT_API_BASE_URL`
- `SCALE_TENANT_API_ID` / `SCALE_TENANT_API_BASE_URL`

## Config source of truth

- `config/plan-architecture.json` — per-plan AWS profile
- `config/aws-production.json` — account IDs and gateway env var names
- `zappora-backend/schema/plans.json` — billing entitlements

## Platform selection

Users choose web, android, and/or ios at onboarding. SF2 only deploys selected platforms:

- **Web:** Amplify branch `live-{tier}-{projectId}` (fallback: S3 + CloudFront)
- **Android:** CodeBuild APK when configured; otherwise Expo source zip
- **iOS:** Expo / native source bundle for App Store pipeline
