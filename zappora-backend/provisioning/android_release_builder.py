"""Build signed Android APK + AAB (Play Store) from Expo project source via CodeBuild."""

from __future__ import annotations

import json
import logging
import os
import time
import zipfile
from io import BytesIO
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.artifact_service import ARTIFACT_BUCKET, is_valid_apk_bytes
from sf2.runtime_budget import effective_wait_seconds

logger = logging.getLogger(__name__)

RELEASE_PROJECT = os.environ.get("MOBILE_ANDROID_RELEASE_PROJECT", "zappora-mobile-android-release")
CODEBUILD_TIMEOUT = int(os.environ.get("MOBILE_CODEBUILD_TIMEOUT", "900"))
CODEBUILD_POLL = int(os.environ.get("MOBILE_CODEBUILD_POLL", "15"))
CODEBUILD_MIN_WAIT = int(os.environ.get("MOBILE_CODEBUILD_MIN_WAIT", "120"))
KEYSTORE_SECRET = os.environ.get("ANDROID_KEYSTORE_SECRET", "zappora/android-signing/platform")


def _wrap_expo_source(expo_zip: bytes, ir: Dict[str, Any], tenant_config: Dict[str, Any]) -> bytes:
    """Add zappora-build.json metadata alongside Expo project zip."""
    identity = ir.get("identity") or {}
    meta = {
        "appName": ir.get("appName", "App"),
        "packageName": identity.get("androidPackageName", "app.zappora.app"),
        "projectId": ir.get("projectId", ""),
        "tenantId": tenant_config.get("tenantId", ""),
        "apiUrl": tenant_config.get("apiUrl", ""),
    }
    buffer = BytesIO()
    with zipfile.ZipFile(BytesIO(expo_zip), "r") as src:
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as out:
            for item in src.infolist():
                out.writestr(item, src.read(item.filename))
            out.writestr("zappora-build.json", json.dumps(meta, indent=2))
    return buffer.getvalue()


def trigger_android_release_build(
    project_id: str,
    short_id: str,
    source_zip: bytes,
    *,
    plan_tier: str = "launch",
) -> Dict[str, str]:
    """Upload Expo source and run release CodeBuild (APK + AAB)."""
    if not RELEASE_PROJECT or RELEASE_PROJECT == "disabled":
        return {"androidBuildStatus": "release_build_disabled"}

    s3 = boto3.client("s3")
    input_key = f"codebuild/mobile/{project_id}/{short_id}-expo-release-source.zip"
    s3.put_object(
        Bucket=ARTIFACT_BUCKET,
        Key=input_key,
        Body=source_zip,
        ContentType="application/zip",
    )

    codebuild = boto3.client("codebuild")
    env_vars = [
        {"name": "ZAPPORA_PROJECT_ID", "value": project_id, "type": "PLAINTEXT"},
        {"name": "ZAPPORA_SHORT_ID", "value": short_id, "type": "PLAINTEXT"},
        {"name": "CODEBUILD_ARTIFACT_BUCKET", "value": ARTIFACT_BUCKET, "type": "PLAINTEXT"},
        {"name": "ZAPPORA_PLAN_TIER", "value": plan_tier, "type": "PLAINTEXT"},
        {"name": "ANDROID_KEYSTORE_SECRET", "value": KEYSTORE_SECRET, "type": "PLAINTEXT"},
    ]
    try:
        response = codebuild.start_build(
            projectName=RELEASE_PROJECT,
            sourceTypeOverride="S3",
            sourceLocationOverride=f"{ARTIFACT_BUCKET}/{input_key}",
            artifactsOverride={
                "type": "S3",
                "location": ARTIFACT_BUCKET,
                "path": f"artifacts/{project_id}/android",
                "name": short_id,
                "packaging": "NONE",
            },
            environmentVariablesOverride=env_vars,
        )
    except ClientError as exc:
        logger.warning("Android release CodeBuild start failed: %s", exc)
        return {"androidBuildStatus": "codebuild_failed", "error": str(exc)}

    build_id = response["build"]["id"]
    wait_budget = effective_wait_seconds(CODEBUILD_TIMEOUT, minimum_seconds=CODEBUILD_MIN_WAIT)
    if wait_budget <= 0:
        return {
            "buildId": build_id,
            "buildStatus": "IN_PROGRESS",
            "androidBuildStatus": "codebuild_async",
        }

    deadline = time.time() + wait_budget
    apk_key = f"artifacts/{project_id}/android/{short_id}.apk"
    aab_key = f"artifacts/{project_id}/android/{short_id}.aab"

    while time.time() < deadline:
        status_resp = codebuild.batch_get_builds(ids=[build_id])
        builds = status_resp.get("builds", [])
        if not builds:
            break
        build = builds[0]
        phase = build.get("buildStatus", "")
        if phase in ("SUCCEEDED", "FAILED", "FAULT", "STOPPED", "TIMED_OUT"):
            if phase != "SUCCEEDED":
                return {"buildId": build_id, "buildStatus": phase, "androidBuildStatus": "codebuild_failed"}
            result: Dict[str, str] = {
                "buildId": build_id,
                "buildStatus": "SUCCEEDED",
                "androidBuildStatus": "release_ready",
            }
            try:
                apk_obj = s3.get_object(Bucket=ARTIFACT_BUCKET, Key=apk_key)
                apk_bytes = apk_obj["Body"].read()
                if is_valid_apk_bytes(apk_bytes):
                    result["androidApkUrl"] = f"s3://{ARTIFACT_BUCKET}/{apk_key}"
            except ClientError:
                pass
            try:
                s3.head_object(Bucket=ARTIFACT_BUCKET, Key=aab_key)
                result["androidAabUrl"] = f"s3://{ARTIFACT_BUCKET}/{aab_key}"
            except ClientError:
                pass
            return result
        time.sleep(CODEBUILD_POLL)

    return {
        "buildId": build_id,
        "buildStatus": "IN_PROGRESS",
        "androidBuildStatus": "codebuild_async",
    }


def build_android_release_artifacts(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    *,
    expo_zip: bytes,
    plan_tier: str = "launch",
) -> Dict[str, str]:
    """Best-effort signed APK + AAB for Play Store / direct install."""
    identity = ir.get("identity") or {}
    project_id = ir.get("projectId", "app")
    short_id = identity.get("shortId", "app")
    source = _wrap_expo_source(expo_zip, ir, tenant_config)
    return trigger_android_release_build(project_id, short_id, source, plan_tier=plan_tier)
