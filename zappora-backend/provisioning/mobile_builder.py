"""Generate Expo mobile project artifacts for tenant apps."""

from __future__ import annotations

import io
import json
import logging
import zipfile
from typing import Any, Dict, Optional

import boto3
from botocore.exceptions import ClientError

from provisioning.apk_builder import build_installable_apk
from services.artifact_service import ARTIFACT_BUCKET

logger = logging.getLogger(__name__)

APP_JSON_TEMPLATE = """{
  "expo": {
    "name": "%(name)s",
    "slug": "%(slug)s",
    "version": "1.0.0",
    "orientation": "portrait",
    "scheme": "%(scheme)s",
    "userInterfaceStyle": "automatic",
    "ios": { "bundleIdentifier": "%(iosBundle)s", "supportsTablet": true },
    "android": { "package": "%(androidPackage)s", "adaptiveIcon": { "backgroundColor": "#6d28d9" } },
    "extra": { "apiUrl": "%(apiUrl)s", "tenantId": "%(tenantId)s", "apiKey": "%(apiKey)s" }
  }
}
"""

APP_TSX_TEMPLATE = """import { useEffect, useState, useCallback } from 'react';
import { SafeAreaView, Text, FlatList, StyleSheet, RefreshControl, ActivityIndicator } from 'react-native';
import Constants from 'expo-constants';

const API_URL = Constants.expoConfig?.extra?.apiUrl || '%(apiUrl)s';
const API_KEY = Constants.expoConfig?.extra?.apiKey || '%(apiKey)s';

export default function App() {
  const [services, setServices] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const svcRes = await fetch(`${API_URL}/services`);
      const svcData = await svcRes.json();
      setServices(svcData.services || []);
      const bookRes = await fetch(`${API_URL}/bookings`, {
        headers: { 'X-Tenant-Api-Key': API_KEY },
      });
      const bookData = await bookRes.json();
      setBookings(bookData.bookings || []);
    } catch (e) {
      setError('Could not load data. Pull to refresh.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>%(name)s</Text>
      <Text style={styles.subtitle}>Production — live API</Text>
      {loading ? <ActivityIndicator size="large" color="#6d28d9" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <FlatList
        data={services}
        keyExtractor={(i) => i.id}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}
        renderItem={({ item }) => (
          <Text style={styles.row}>{item.name} — ₹{item.price}</Text>
        )}
      />
      <Text style={styles.meta}>Bookings: {bookings.length}</Text>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: '#fff' },
  title: { fontSize: 24, fontWeight: '700', marginBottom: 4 },
  subtitle: { color: '#64748b', marginBottom: 12 },
  row: { paddingVertical: 8, fontSize: 16 },
  meta: { marginTop: 12, color: '#475569' },
  error: { color: '#dc2626', marginBottom: 8 },
});
"""


def build_expo_project_zip(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    *,
    app_tsx: Optional[str] = None,
) -> bytes:
    identity = ir.get("identity") or {}
    name = ir.get("appName", "App")
    slug = identity.get("appSlug", "app")
    context = {
        "name": name.replace('"', "'"),
        "slug": slug,
        "scheme": slug,
        "iosBundle": identity.get("iosBundleId", f"com.zappora.{slug}"),
        "androidPackage": identity.get("androidPackageName", f"app.zappora.{slug}"),
        "apiUrl": tenant_config.get("apiUrl", ""),
        "tenantId": tenant_config.get("tenantId", ""),
        "apiKey": tenant_config.get("apiKey", ""),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("app.json", APP_JSON_TEMPLATE % context)
        archive.writestr("App.tsx", app_tsx or (APP_TSX_TEMPLATE % context))
        archive.writestr(
            "README.md",
            f"# {name} — Zappora Production Mobile App\n\n"
            f"API: {context['apiUrl']}\n\n"
            "Run: npx expo start\nBuild APK: eas build --platform android\n",
        )
        archive.writestr(
            "zappora-manifest.json",
            json.dumps(
                {"ir": {"projectId": ir.get("projectId"), "platforms": ir.get("platforms")}, "tenant": tenant_config},
                indent=2,
            ),
        )
    return buffer.getvalue()


def upload_mobile_artifacts(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    platforms: list[str],
    *,
    live_url: str = "",
    production_html: str = "",
    app_tsx: Optional[str] = None,
) -> Dict[str, str]:
    project_id = ir.get("projectId", "app")
    short_id = (ir.get("identity") or {}).get("shortId", "app")
    artifacts: Dict[str, str] = {}
    zip_bytes = build_expo_project_zip(ir, tenant_config, app_tsx=app_tsx)

    s3 = boto3.client("s3")
    base_key = f"artifacts/{project_id}/mobile"

    src_key = f"{base_key}/{short_id}-expo-source.zip"
    try:
        s3.put_object(Bucket=ARTIFACT_BUCKET, Key=src_key, Body=zip_bytes, ContentType="application/zip")
        artifacts["expoSourceZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{src_key}"
    except ClientError as exc:
        logger.warning("Expo source upload failed: %s", exc)

    if "android" in platforms and live_url:
        try:
            apk_result = build_installable_apk(
                ir,
                tenant_config,
                live_url=live_url,
                www_html=production_html or None,
                app_tsx=app_tsx,
            )
            artifacts.update(apk_result)
        except Exception as exc:
            logger.warning("APK CodeBuild failed: %s", exc)
            artifacts["androidBuildStatus"] = "codebuild_failed"
    elif "android" in platforms and artifacts.get("expoSourceZipUrl"):
        artifacts["androidBuildStatus"] = "source_only"
    elif "android" in platforms and not artifacts.get("androidApkUrl"):
        artifacts["androidBuildStatus"] = artifacts.get("androidBuildStatus") or "source_only"

    if "ios" in platforms:
        ipa_key = f"{base_key}/{short_id}-expo-source-ios.zip"
        try:
            s3.put_object(Bucket=ARTIFACT_BUCKET, Key=ipa_key, Body=zip_bytes, ContentType="application/zip")
            artifacts["iosSourceZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{ipa_key}"
            artifacts["iosBuildStatus"] = "source_only"
        except ClientError:
            pass

    return artifacts
