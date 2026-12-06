# Zappora Operations Runbook

Account **343665659284** · Region **us-east-1** · Profile **zappora**

## Critical resources

| Resource | Name / ID |
|----------|-----------|
| Platform API | `umb7hbo965` |
| SF2 Step Function | `sf2-production-deployment` |
| Deploy Lambda | `zappora-deploy-api` |
| SF2 pipeline | `sf2-hybrid-pipeline` |
| Platform Lambda | `Order-Creation-Lambda` |
| CDN | `d1m9w6nt5ms7rk.cloudfront.net` |
| Tenants table | `zappora-tenants` |
| Tenant data | `zappora-tenant-data` |
| Compliance audit logs | `/zappora/compliance/audit` |

## Deploy failed

1. Get execution ARN from deploy response or `zappora-deployments` table  
2. AWS Console → Step Functions → `sf2-production-deployment` → execution → failed state  
3. Check `sf2-hybrid-pipeline` CloudWatch logs  
4. Common causes:
   - Quality gate strict failure → read `issues[]` in pipeline output  
   - Unsupported vertical (finance/gov/gaming) → user must change category  
   - Healthcare on Launch → upgrade to Scale  
   - Missing integration env (WhatsApp strict gate)  

## Login doesn't work

1. Confirm `ZAPPORA_PRODUCTION_AUTH=true` on tenant API Lambda  
2. Check Cognito user pool `us-east-1_QV5rdAsN8`  
3. Verify `setup-cognito-provision-iam.ps1` was applied  
4. Test `POST {tenantApi}/auth/signin` with seeded credentials from domain pack  

## Blank live site

1. Check S3 `live/{project_id}/index.html` exists  
2. CloudFront invalidation if stale  
3. Re-run repair: `scripts/repair_live_html.py` if preview HTML was truncated  

## Payment webhook failed

1. Razorpay dashboard → webhook URL: `https://umb7hbo965.execute-api.us-east-1.amazonaws.com/webhooks/razorpay`  
2. Verify `RAZORPAY_WEBHOOK_SECRET` on Lambda  
3. Check `zappora-payments` DynamoDB stream  

## Strict quality gate rollback

Only disable in emergency: set `SF2_QUALITY_GATE_STRICT=false` on Lambdas (not recommended for production).

## Routine maintenance

```powershell
$env:AWS_PROFILE = "zappora"
.\scripts\setup-production-env.ps1
.\scripts\setup-production-integrations.ps1
.\scripts\deploy-lambda-umb7hbo965.ps1
aws s3 cp frontend/runtime/production-domain-packs.js s3://zappora-previews-prod-sf1/runtime/
aws s3 cp frontend/runtime/production-runtime.js s3://zappora-previews-prod-sf1/runtime/
aws s3 cp frontend/runtime/production-app-shell.js s3://zappora-previews-prod-sf1/runtime/
```

## Alerts

Run `scripts/setup-cloudwatch-alarms.ps1` to create SF2 error and Lambda error alarms (SNS topic `zappora-ops-alerts`).
