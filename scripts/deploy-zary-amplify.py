#!/usr/bin/env python3
"""Deploy ZAry to Amplify (primary URL) while keeping S3 artifact."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "zappora-backend"))

import boto3

from services.amplify_service import deploy_frontend
from services.artifact_service import PREVIEW_BUCKET

PROJECT_ID = "app_bac0b6d8eaa0"
LIVE_KEY = f"live/{PROJECT_ID}/index.html"

s3 = boto3.client("s3", region_name="us-east-1")
html = s3.get_object(Bucket=PREVIEW_BUCKET, Key=LIVE_KEY)["Body"].read().decode("utf-8", errors="replace")

project = {
    "appName": "ZAry",
    "app_name": "ZAry",
    "projectId": PROJECT_ID,
    "project_id": PROJECT_ID,
    "color": "#7c3aed",
    "planId": "growth",
    "businessCategory": "Beauty & Wellness",
    "production_html": html,
    "organization": {"phone": "8668545216", "address": "pune", "email": "hello@zary.in"},
    "workspace": {"country": "India", "businessCategory": "Beauty & Wellness", "city": "Pune"},
    "plan_architecture": {"tier": "growth", "hosting": {"amplifyAppId": "dwsc929pwn9h7", "provider": "amplify"}},
}
tenant_config = {
    "tenantId": "tenant_zary",
    "apiUrl": "https://unqwouw33f.execute-api.us-east-1.amazonaws.com/api/v1/apps/tenant_zary",
    "vertical": "beauty",
    "planId": "growth",
    "brandColor": "#7c3aed",
    "businessConfiguration": {
        "businessName": "ZAry",
        "businessCategory": "Beauty & Wellness",
        "phone": "8668545216",
        "address": "pune",
        "email": "hello@zary.in",
        "city": "Pune",
    },
}
project["tenant_config"] = tenant_config

result = deploy_frontend(project)
print("provider:", result.get("provider"))
print("liveUrl:", result.get("liveUrl"))
print("s3BackupUrl:", result.get("s3BackupUrl") or result.get("cloudFrontUrl"))
print("amplifyBranch:", result.get("amplifyBranch"))
print("amplifyJobStatus:", result.get("amplifyJobStatus"))
