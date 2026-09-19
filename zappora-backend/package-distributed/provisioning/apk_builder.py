"""Build installable Android APK via CodeBuild (Capacitor WebView shell)."""

from __future__ import annotations

import io
import json
import logging
import os
import time
import zipfile
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from services.artifact_service import ARTIFACT_BUCKET, is_valid_apk_bytes
from sf2.runtime_budget import effective_wait_seconds

logger = logging.getLogger(__name__)

CODEBUILD_PROJECT = os.environ.get("MOBILE_CODEBUILD_PROJECT", "zappora-mobile-apk-build")
CODEBUILD_TIMEOUT = int(os.environ.get("MOBILE_CODEBUILD_TIMEOUT", "240"))
CODEBUILD_POLL = int(os.environ.get("MOBILE_CODEBUILD_POLL", "10"))
CODEBUILD_MIN_WAIT = int(os.environ.get("MOBILE_CODEBUILD_MIN_WAIT", "60"))


def build_capacitor_source_zip(
    *,
    app_name: str,
    package_name: str,
    live_url: str,
    api_url: str,
    api_key: str,
    tenant_id: str,
    app_tsx: Optional[str] = None,
    www_html: Optional[str] = None,
) -> bytes:
    """Package Capacitor + optional Bedrock www/ for CodeBuild."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        config = {
            "appName": app_name,
            "packageName": package_name,
            "liveUrl": live_url,
            "apiUrl": api_url,
            "apiKey": api_key,
            "tenantId": tenant_id,
        }
        archive.writestr("zappora-build.json", json.dumps(config, indent=2))
        archive.writestr(
            "www/index.html",
            www_html
            or f"""<!DOCTYPE html><html><head><meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>{app_name}</title></head><body><p>Loading {app_name}…</p>
<script>location.replace({json.dumps(live_url)});</script></body></html>""",
        )
        archive.writestr(
            "package.json",
            json.dumps(
                {
                    "name": package_name.split(".")[-1],
                    "version": "1.0.0",
                    "private": True,
                    "scripts": {"build": "echo web assets ready"},
                    "dependencies": {
                        "@capacitor/core": "^6.2.0",
                        "@capacitor/cli": "^6.2.0",
                        "@capacitor/android": "^6.2.0",
                    },
                },
                indent=2,
            ),
        )
        archive.writestr(
            "capacitor.config.json",
            json.dumps(
                {
                    "appId": package_name,
                    "appName": app_name,
                    "webDir": "www",
                    "server": {"url": live_url, "cleartext": False},
                },
                indent=2,
            ),
        )
        if app_tsx:
            archive.writestr("expo/App.tsx", app_tsx)
    return buffer.getvalue()


def trigger_apk_codebuild(
    project_id: str,
    short_id: str,
    source_zip: bytes,
) -> Dict[str, str]:
    """
    Upload source to S3 and run CodeBuild. Returns s3:// URIs for APK when successful.
    """
    s3 = boto3.client("s3")
    input_key = f"codebuild/mobile/{project_id}/{short_id}-source.zip"
    s3.put_object(
        Bucket=ARTIFACT_BUCKET,
        Key=input_key,
        Body=source_zip,
        ContentType="application/zip",
    )

    codebuild = boto3.client("codebuild")
    try:
        response = codebuild.start_build(
            projectName=CODEBUILD_PROJECT,
            sourceTypeOverride="S3",
            sourceLocationOverride=f"{ARTIFACT_BUCKET}/{input_key}",
            artifactsOverride={
                "type": "S3",
                "location": ARTIFACT_BUCKET,
                "path": f"artifacts/{project_id}/android",
                "name": short_id,
                "packaging": "NONE",
            },
            environmentVariablesOverride=[
                {"name": "ZAPPORA_PROJECT_ID", "value": project_id, "type": "PLAINTEXT"},
                {"name": "ZAPPORA_SHORT_ID", "value": short_id, "type": "PLAINTEXT"},
                {"name": "CODEBUILD_ARTIFACT_BUCKET", "value": ARTIFACT_BUCKET, "type": "PLAINTEXT"},
            ],
        )
    except ClientError as exc:
        logger.warning("CodeBuild start failed: %s", exc)
        return {}

    build_id = response["build"]["id"]
    wait_budget = effective_wait_seconds(CODEBUILD_TIMEOUT, minimum_seconds=CODEBUILD_MIN_WAIT)
    if wait_budget <= 0:
        logger.info(
            "CodeBuild %s started; skipping sync wait (insufficient Lambda time remaining)",
            build_id,
        )
        return {
            "buildId": build_id,
            "buildStatus": "IN_PROGRESS",
            "androidBuildStatus": "codebuild_async",
        }

    deadline = time.time() + wait_budget
    while time.time() < deadline:
        status_resp = codebuild.batch_get_builds(ids=[build_id])
        builds = status_resp.get("builds", [])
        if not builds:
            break
        build = builds[0]
        phase = build.get("buildStatus", "")
        if phase in ("SUCCEEDED", "FAILED", "FAULT", "STOPPED", "TIMED_OUT"):
            if phase != "SUCCEEDED":
                logger.warning("CodeBuild %s ended with %s", build_id, phase)
                return {"buildId": build_id, "buildStatus": phase}
            artifacts_out = build.get("artifacts", {}) or {}
            location = artifacts_out.get("location", "")
            apk_key = f"artifacts/{project_id}/android/{short_id}.apk"
            try:
                obj = s3.get_object(Bucket=ARTIFACT_BUCKET, Key=apk_key)
                apk_bytes = obj["Body"].read()
                if is_valid_apk_bytes(apk_bytes):
                    return {
                        "androidApkUrl": f"s3://{ARTIFACT_BUCKET}/{apk_key}",
                        "buildId": build_id,
                        "buildStatus": "SUCCEEDED",
                    }
            except ClientError:
                pass
            if location:
                return {"buildId": build_id, "buildStatus": phase, "artifactLocation": location}
            return {"buildId": build_id, "buildStatus": phase}
        time.sleep(CODEBUILD_POLL)

    logger.info("CodeBuild %s still running after %ss; returning async handle", build_id, wait_budget)
    return {
        "buildId": build_id,
        "buildStatus": "IN_PROGRESS",
        "androidBuildStatus": "codebuild_async",
    }


def build_installable_apk(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    *,
    live_url: str,
    www_html: Optional[str] = None,
    app_tsx: Optional[str] = None,
) -> Dict[str, str]:
    """Best-effort installable APK via CodeBuild."""
    if not CODEBUILD_PROJECT or CODEBUILD_PROJECT == "disabled":
        return {}

    identity = ir.get("identity") or {}
    project_id = ir.get("projectId", "app")
    short_id = identity.get("shortId", "app")
    app_name = ir.get("appName", "App")
    package_name = identity.get("androidPackageName", f"app.zappora.{short_id}")

    source_zip = build_capacitor_source_zip(
        app_name=app_name,
        package_name=package_name,
        live_url=live_url,
        api_url=tenant_config.get("apiUrl", ""),
        api_key=tenant_config.get("apiKey", ""),
        tenant_id=tenant_config.get("tenantId", ""),
        app_tsx=app_tsx,
        www_html=www_html,
    )
    return trigger_apk_codebuild(project_id, short_id, source_zip)
