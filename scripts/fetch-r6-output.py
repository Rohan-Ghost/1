#!/usr/bin/env python3
import json
import boto3

arn = "arn:aws:states:us-east-1:386441242657:execution:sf2-production-deployment:pay-y_TcHMNK8kVnBSm6-r6"
client = boto3.client("stepfunctions", region_name="us-east-1")
desc = client.describe_execution(executionArn=arn)
print("status:", desc["status"])
print("stopDate:", desc.get("stopDate"))
out = json.loads(desc.get("output") or "{}")
for k in ("success", "status", "liveUrl", "websiteUrl", "apiUrl", "tenantId", "dashboardUrl"):
    if k in out:
        print(f"{k}: {out[k]}")
qg = out.get("qualityGate") or {}
print("qualityGate.passed:", qg.get("passed"))
print("qualityGate.warnings:", (qg.get("warnings") or [])[:5])
qa = qg.get("qaDirector") or {}
print("qaDirector.remediations:", qa.get("remediations"))
bypasses = qg.get("bypasses") or []
if bypasses:
    print("bypasses:", bypasses[:2])
