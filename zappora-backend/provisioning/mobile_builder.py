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
    "ios": {
      "bundleIdentifier": "%(iosBundle)s",
      "supportsTablet": true,
      "config": { "usesNonExemptEncryption": false }
    },
    "android": {
      "package": "%(androidPackage)s",
      "adaptiveIcon": { "backgroundColor": "#6d28d9" }
    },
    "extra": {
      "apiUrl": "%(apiUrl)s",
      "tenantId": "%(tenantId)s",
      "apiKey": "%(apiKey)s",
      "privacyPolicyUrl": "%(privacyUrl)s",
      "termsUrl": "%(termsUrl)s",
      "refundPolicyUrl": "%(refundUrl)s"
    }
  }
}
"""

EAS_JSON_TEMPLATE = """{
  "cli": {
    "version": ">= 12.0.0",
    "appVersionSource": "remote"
  },
  "build": {
    "production": {
      "android": {
        "buildType": "app-bundle"
      },
      "ios": {
        "simulator": false
      },
      "env": {
        "ZAPPORA_TENANT_ID": "%(tenantId)s"
      }
    },
    "preview": {
      "distribution": "internal",
      "android": {
        "buildType": "apk"
      }
    }
  },
  "submit": {
    "production": {}
  }
}
"""

APP_TSX_TEMPLATE = """import { useEffect, useState, useCallback } from 'react';
import { SafeAreaView, Text, FlatList, StyleSheet, RefreshControl, ActivityIndicator, Linking, TouchableOpacity, ScrollView, View } from 'react-native';
import Constants from 'expo-constants';

const extra = Constants.expoConfig?.extra || {};
const API_URL = extra.apiUrl || '%(apiUrl)s';
const API_KEY = extra.apiKey || '%(apiKey)s';
const PRIVACY_URL = extra.privacyPolicyUrl || '%(privacyUrl)s';
const TERMS_URL = extra.termsUrl || '%(termsUrl)s';
const REFUND_URL = extra.refundPolicyUrl || '%(refundUrl)s';

export default function App() {
  const [services, setServices] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tab, setTab] = useState('home');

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

  const LegalLinks = () => (
    <View style={styles.legalBox}>
      <Text style={styles.legalTitle}>Terms & Legal</Text>
      <Text style={styles.legalText}>By using this app you agree to our Terms & Conditions and Privacy Policy.</Text>
      <TouchableOpacity onPress={() => Linking.openURL(TERMS_URL)}><Text style={styles.link}>Terms & Conditions</Text></TouchableOpacity>
      <TouchableOpacity onPress={() => Linking.openURL(PRIVACY_URL)}><Text style={styles.link}>Privacy Policy</Text></TouchableOpacity>
      <TouchableOpacity onPress={() => Linking.openURL(REFUND_URL)}><Text style={styles.link}>Refund Policy</Text></TouchableOpacity>
    </View>
  );

  if (tab === 'legal') {
    return (
      <SafeAreaView style={styles.container}>
        <Text style={styles.title}>%(name)s</Text>
        <ScrollView><LegalLinks /></ScrollView>
        <TouchableOpacity style={styles.tabBtn} onPress={() => setTab('home')}><Text>← Back</Text></TouchableOpacity>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.title}>%(name)s</Text>
      <Text style={styles.subtitle}>Production — live API</Text>
      {loading ? <ActivityIndicator size="large" color="#6d28d9" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
      <FlatList
        data={services}
        keyExtractor={(i) => String(i.id || i.name)}
        refreshControl={<RefreshControl refreshing={loading} onRefresh={load} />}
        renderItem={({ item }) => (
          <Text style={styles.row}>{item.name} — ₹{item.price}</Text>
        )}
      />
      <Text style={styles.meta}>Bookings: {bookings.length}</Text>
      <TouchableOpacity style={styles.tabBtn} onPress={() => setTab('legal')}><Text style={styles.link}>Terms & Conditions</Text></TouchableOpacity>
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
  link: { color: '#6d28d9', marginTop: 8, fontSize: 14 },
  legalBox: { marginTop: 16, padding: 12, backgroundColor: '#f8fafc', borderRadius: 8 },
  legalTitle: { fontWeight: '700', marginBottom: 8 },
  legalText: { color: '#475569', marginBottom: 8, fontSize: 13 },
  tabBtn: { marginTop: 16, padding: 12 },
});
"""

PACKAGE_JSON_TEMPLATE = """{
  "name": "%(slug)s",
  "version": "1.0.0",
  "private": true,
  "main": "index.js",
  "scripts": {
    "start": "expo start",
    "android": "expo run:android",
    "ios": "expo run:ios"
  },
  "dependencies": {
    "expo": "~51.0.38",
    "expo-constants": "~16.0.2",
    "expo-status-bar": "~1.12.1",
    "react": "18.2.0",
    "react-native": "0.74.5"
  },
  "devDependencies": {
    "@babel/core": "^7.24.0",
    "babel-preset-expo": "~11.0.0",
    "typescript": "~5.3.3"
  }
}
"""

INDEX_JS = """import { registerRootComponent } from 'expo';
import App from './App';
registerRootComponent(App);
"""

BABEL_CONFIG = """module.exports = function (api) {
  api.cache(true);
  return { presets: ['babel-preset-expo'] };
};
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
    privacy = tenant_config.get("privacyPolicyUrl") or identity.get("privacyPolicyUrl") or ""
    terms = tenant_config.get("termsUrl") or identity.get("termsUrl") or ""
    refund = tenant_config.get("refundPolicyUrl") or identity.get("refundPolicyUrl") or ""
    context = {
        "name": name.replace('"', "'"),
        "slug": slug,
        "scheme": slug,
        "iosBundle": identity.get("iosBundleId", f"com.zappora.{slug}"),
        "androidPackage": identity.get("androidPackageName", f"app.zappora.{slug}"),
        "apiUrl": tenant_config.get("apiUrl", ""),
        "tenantId": tenant_config.get("tenantId", ""),
        "apiKey": tenant_config.get("apiKey", ""),
        "privacyUrl": privacy.replace('"', ""),
        "termsUrl": terms.replace('"', ""),
        "refundUrl": refund.replace('"', ""),
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("app.json", APP_JSON_TEMPLATE % context)
        archive.writestr("eas.json", EAS_JSON_TEMPLATE % context)
        archive.writestr("package.json", PACKAGE_JSON_TEMPLATE % context)
        archive.writestr("index.js", INDEX_JS)
        archive.writestr("babel.config.js", BABEL_CONFIG)
        archive.writestr("App.tsx", app_tsx or (APP_TSX_TEMPLATE % context))
        archive.writestr(
            "LEGAL.md",
            f"# Legal\n\n- [Terms & Conditions]({context['termsUrl']})\n"
            f"- [Privacy Policy]({context['privacyUrl']})\n"
            f"- [Refund Policy]({context['refundUrl']})\n",
        )
        archive.writestr(
            "README.md",
            f"# {name} — Zappora Production Mobile App\n\n"
            f"API: {context['apiUrl']}\n\n"
            "Legal URLs are required for App Store and Play Store submission.\n\n"
            "Run: npx expo start\nBuild APK: eas build --platform android --profile production\nSee eas.json for EAS profiles.\n",
        )
        archive.writestr(
            "zappora-manifest.json",
            json.dumps(
                {
                    "ir": {"projectId": ir.get("projectId"), "platforms": ir.get("platforms")},
                    "tenant": tenant_config,
                    "legal": {
                        "privacyPolicyUrl": context["privacyUrl"],
                        "termsUrl": context["termsUrl"],
                        "refundPolicyUrl": context["refundUrl"],
                    },
                },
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
    use_expo_native: bool = False,
    kotlin_android_zip: Optional[bytes] = None,
    swift_ios_zip: Optional[bytes] = None,
) -> Dict[str, str]:
    project_id = ir.get("projectId", "app")
    short_id = (ir.get("identity") or {}).get("shortId", "app")
    artifacts: Dict[str, str] = {}
    zip_bytes = build_expo_project_zip(ir, tenant_config, app_tsx=app_tsx)

    s3 = boto3.client("s3")
    base_key = f"artifacts/{project_id}/mobile"
    android_only = "android" in platforms and "ios" not in platforms
    ios_only = "ios" in platforms and "android" not in platforms

    if "android" in platforms:
        android_src_key = f"{base_key}/{short_id}-android-expo-source.zip"
        try:
            s3.put_object(
                Bucket=ARTIFACT_BUCKET,
                Key=android_src_key,
                Body=zip_bytes,
                ContentType="application/zip",
            )
            artifacts["androidExpoSourceZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{android_src_key}"
            artifacts["expoSourceZipUrl"] = artifacts["androidExpoSourceZipUrl"]
        except ClientError as exc:
            logger.warning("Android Expo source upload failed: %s", exc)

    if "android" in platforms and live_url and not use_expo_native:
        # Architecture 1: Capacitor WebView shell via CodeBuild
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
    elif "android" in platforms and use_expo_native:
        # Architecture 2: React Native / Expo + Kotlin native shell
        artifacts["androidBuildStatus"] = "expo_eas"
        artifacts["androidFramework"] = "react-native"
        if kotlin_android_zip:
            kotlin_key = f"{base_key}/{short_id}-kotlin-android.zip"
            try:
                s3.put_object(
                    Bucket=ARTIFACT_BUCKET,
                    Key=kotlin_key,
                    Body=kotlin_android_zip,
                    ContentType="application/zip",
                )
                artifacts["kotlinAndroidZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{kotlin_key}"
                artifacts["androidNativeLanguage"] = "kotlin"
                artifacts["androidNativeFramework"] = "jetpack-compose"
            except ClientError as exc:
                logger.warning("Kotlin Android source upload failed: %s", exc)
    elif "android" in platforms and artifacts.get("expoSourceZipUrl"):
        artifacts["androidBuildStatus"] = "source_only"
    elif "android" in platforms and not artifacts.get("androidApkUrl"):
        artifacts["androidBuildStatus"] = artifacts.get("androidBuildStatus") or "source_only"

    if "ios" in platforms:
        ios_src_key = f"{base_key}/{short_id}-ios-expo-source.zip"
        try:
            s3.put_object(
                Bucket=ARTIFACT_BUCKET,
                Key=ios_src_key,
                Body=zip_bytes,
                ContentType="application/zip",
            )
            artifacts["iosExpoSourceZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{ios_src_key}"
            artifacts["iosSourceZipUrl"] = artifacts["iosExpoSourceZipUrl"]
            artifacts["iosBuildStatus"] = "expo_eas" if use_expo_native else "source_only"
            artifacts["iosFramework"] = "react-native"
        except ClientError:
            pass
        if swift_ios_zip:
            swift_key = f"{base_key}/{short_id}-swift-ios.zip"
            try:
                s3.put_object(
                    Bucket=ARTIFACT_BUCKET,
                    Key=swift_key,
                    Body=swift_ios_zip,
                    ContentType="application/zip",
                )
                artifacts["swiftIosZipUrl"] = f"s3://{ARTIFACT_BUCKET}/{swift_key}"
                artifacts["iosNativeLanguage"] = "swift"
                artifacts["iosNativeFramework"] = "swiftui"
            except ClientError as exc:
                logger.warning("Swift iOS source upload failed: %s", exc)

    if android_only:
        for key in list(artifacts.keys()):
            if key.startswith("ios") or key in ("swiftIosZipUrl", "iosBuildUrl", "iosExpoSourceZipUrl", "iosSourceZipUrl"):
                artifacts.pop(key, None)
    if ios_only:
        for key in list(artifacts.keys()):
            if (
                key.startswith("android")
                or key in (
                    "expoSourceZipUrl",
                    "androidExpoSourceZipUrl",
                    "kotlinAndroidZipUrl",
                    "androidApkUrl",
                    "androidAabUrl",
                    "androidBuildStatus",
                    "androidFramework",
                    "androidNativeLanguage",
                    "androidNativeFramework",
                )
            ):
                artifacts.pop(key, None)

    return artifacts
