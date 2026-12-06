#!/usr/bin/env python3
import json
import boto3

arn = "arn:aws:states:us-east-1:343665659284:execution:sf2-production-deployment:pay-y_TcHMNK8kVnBSm6-r5"
client = boto3.client("stepfunctions", region_name="us-east-1")
for page in client.get_paginator("get_execution_history").paginate(executionArn=arn):
    for ev in page["events"]:
        if ev.get("type") != "TaskStateExited":
            continue
        details = ev.get("stateExitedEventDetails") or {}
        if details.get("name") != "RunHybridPipeline":
            continue
        parsed = json.loads(details.get("output") or "{}")
        result = (parsed.get("pipeline") or {}).get("result") or {}
        print("success:", result.get("success"))
        print("error:", result.get("error"))
        qg = result.get("qualityGate") or {}
        for issue in (qg.get("issues") or []):
            print(" issue:", issue)
        for warn in (qg.get("warnings") or [])[:8]:
            print(" warn:", warn)
        break
