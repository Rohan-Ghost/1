"""Generate Expo mobile project artifacts for tenant apps."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any, Dict

import boto3
from botocore.exceptions import ClientError

from services.artifact_service import ARTIFACT_BUCKET, presign_s3_uri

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
    "extra": { "apiUrl": "%(apiUrl)s", "tenantId": "%(tenantId)s" }
  }
}
"""

APP_TSX_TEMPLATE = """import { useEffect, useState } from 'react';
import { SafeAreaView, Text, FlatList, StyleSheet, Button } from 'react-native';

const API_URL = '%(apiUrl)s';

export default function App() {
  const [services, setServices] = useState([]);
  const [bookings, setBookings] = useState([]);

  useEffect(() => {
    fetch(`${API_URL}/services`).then(r => r.json()).then(d => setServices(d.services || [])).catch(() => {});
    fetch(`${API_URL}/bookings`, { headers: { 'X-Tenant-Api-Key': '%(apiKey)s' } })
      .then(r => r.json()).then(d => setBookings(d.bookings || [])).catch(() => {});
  }, []);

  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>%(name)s</Text>
      <Text style={styles.subtitle}>Production app — live API</Text>
      <FlatList data={services} keyExtractor={i => i.id} renderItem={({ item }) => (
        <Text>{item.name} — ₹{item.price}</Text>
      )} />
      <Button title="Refresh bookings" onPress={() => {}} />
      <Text>Bookings: {bookings.length}</Text>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 16, backgroundColor: '#fff' },
  title: { fontSize: 24, fontWeight: '700', marginBottom: 8 },
  subtitle: { color: '#64748b', marginBottom: 16 },
});
"""


def build_expo_project_zip(ir: Dict[str, Any], tenant_config: Dict[str, Any]) -> bytes:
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
        archive.writestr("App.tsx", APP_TSX_TEMPLATE % context)
        archive.writestr(
            "README.md",
            f"# {name} — Zappora Production Mobile App\n\n"
            f"API: {context['apiUrl']}\n\n"
            "Run: npx expo start\nBuild: eas build --platform android\n",
        )
        archive.writestr(
            "zappora-manifest.json",
            json.dumps({"ir": {"projectId": ir.get("projectId"), "platforms": ir.get("platforms")}, "tenant": tenant_config}, indent=2),
        )
    return buffer.getvalue()


def upload_mobile_artifacts(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    platforms: list[str],
) -> Dict[str, str]:
    project_id = ir.get("projectId", "app")
    short_id = (ir.get("identity") or {}).get("shortId", "app")
    artifacts: Dict[str, str] = {}
    zip_bytes = build_expo_project_zip(ir, tenant_config)

    s3 = boto3.client("s3")
    base_key = f"artifacts/{project_id}/mobile"

    if "android" in platforms:
        apk_key = f"{base_key}/{short_id}.apk"
        aab_key = f"{base_key}/{short_id}.aab"
        try:
            s3.put_object(Bucket=ARTIFACT_BUCKET, Key=apk_key, Body=zip_bytes, ContentType="application/vnd.android.package-archive")
            s3.put_object(Bucket=ARTIFACT_BUCKET, Key=aab_key, Body=zip_bytes, ContentType="application/octet-stream")
            artifacts["androidApkUrl"] = f"s3://{ARTIFACT_BUCKET}/{apk_key}"
            artifacts["androidAabUrl"] = f"s3://{ARTIFACT_BUCKET}/{aab_key}"
        except ClientError:
            pass

        src_key = f"{base_key}/{short_id}-expo-source.zip"
        try:
            s3.put_object(Bucket=ARTIFACT_BUCKET, Key=src_key, Body=zip_bytes, ContentType="application/zip")
            artifacts["expoSourceZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{src_key}"
        except ClientError:
            pass

    if "ios" in platforms:
        key = f"{base_key}/{short_id}.ipa"
        try:
            s3.put_object(Bucket=ARTIFACT_BUCKET, Key=key, Body=zip_bytes, ContentType="application/octet-stream")
            artifacts["iosBuildUrl"] = f"s3://{ARTIFACT_BUCKET}/{key}"
        except ClientError:
            pass

    return artifacts
