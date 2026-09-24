"""Kotlin (Android) and Swift (iOS) native shell scaffolds for Architecture 2."""

from __future__ import annotations

import io
import json
import zipfile
from typing import Any, Dict


def _normalize_hex_color(color: str) -> str:
    raw = (color or "#7c3aed").strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(ch * 2 for ch in raw)
    if len(raw) != 6:
        raw = "7c3aed"
    return f"#{raw.lower()}"


def _kotlin_main_activity(app_name: str, package_name: str, api_url: str, primary: str) -> str:
    pkg = package_name.replace("-", "_")
    return f"""package {package_name}

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/**
 * {app_name} — Zappora native Android shell (Kotlin + Jetpack Compose).
 * Calls live tenant API; pairs with Expo monorepo for full RN feature parity.
 */
class MainActivity : ComponentActivity() {{
    private val apiUrl = "{api_url}"
    private val brandColor = Color(0xFF{primary.lstrip('#')})

    override fun onCreate(savedInstanceState: Bundle?) {{
        super.onCreate(savedInstanceState)
        setContent {{
            MaterialTheme(colorScheme = darkColorScheme(primary = brandColor)) {{
                AppScreen()
            }}
        }}
    }}

    @Composable
    fun AppScreen() {{
        var feed by remember {{ mutableStateOf(listOf<String>()) }}
        var loading by remember {{ mutableStateOf(true) }}

        LaunchedEffect(Unit) {{
            feed = fetchFeed()
            loading = false
        }}

        Surface(modifier = Modifier.fillMaxSize()) {{
            Column(modifier = Modifier.padding(20.dp)) {{
                Text("{app_name}", style = MaterialTheme.typography.headlineMedium)
                Text("Kotlin · Jetpack Compose · Activity feed API", style = MaterialTheme.typography.bodySmall)
                Spacer(Modifier.height(16.dp))
                if (loading) CircularProgressIndicator(color = brandColor)
                else feed.forEach {{ Text(it, modifier = Modifier.padding(vertical = 4.dp)) }}
            }}
        }}
    }}

    private suspend fun fetchFeed(): List<String> = withContext(Dispatchers.IO) {{
        try {{
            val conn = URL("$apiUrl/feed").openConnection() as HttpURLConnection
            conn.requestMethod = "GET"
            val body = conn.inputStream.bufferedReader().readText()
            val json = JSONObject(body)
            val arr = json.optJSONArray("items") ?: return@withContext emptyList()
            (0 until arr.length()).map {{ i ->
                val o = arr.getJSONObject(i)
                "${{o.optString("title")}} — ${{o.optString("subtitle")}}"
            }}
        }} catch (_: Exception) {{
            emptyList()
        }}
    }}
}}
"""


def _kotlin_build_gradle(package_name: str) -> str:
    return f"""plugins {{
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}}

android {{
    namespace = "{package_name}"
    compileSdk = 34
    defaultConfig {{
        applicationId = "{package_name}"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "1.0.0"
    }}
    buildFeatures {{ compose = true }}
    composeOptions {{ kotlinCompilerExtensionVersion = "1.5.14" }}
}}

dependencies {{
    implementation("androidx.activity:activity-compose:1.9.0")
    implementation(platform("androidx.compose:compose-bom:2024.06.00"))
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.material3:material3")
}}
"""


def _swift_app(app_name: str, bundle_id: str, api_url: str, primary: str) -> str:
    return f"""import SwiftUI

/// {app_name} — Zappora native iOS shell (Swift + SwiftUI).
/// Calls live tenant API; pairs with Expo monorepo for full RN feature parity.
@main
struct ZapporaApp: App {{
    var body: some Scene {{
        WindowGroup {{
            ContentView()
        }}
    }}
}}

struct FeedItem: Identifiable, Decodable {{
    let id: String
    let title: String?
    let subtitle: String?
    let body: String?
}}

struct FeedPayload: Decodable {{
    let items: [FeedItem]?
}}

struct ContentView: View {{
    @State private var feed: [FeedItem] = []
    @State private var loading = true
    private let apiUrl = "{api_url}"
    private let brand = Color(red: 0x{primary[1:3]}/255, green: 0x{primary[3:5]}/255, blue: 0x{primary[5:7]}/255)

    var body: some View {{
        NavigationStack {{
            List {{
                if loading {{
                    ProgressView()
                }} else {{
                    ForEach(feed) {{ item in
                        VStack(alignment: .leading, spacing: 4) {{
                            Text(item.title ?? "Update")
                                .font(.headline)
                            if let sub = item.subtitle {{
                                Text(sub).font(.subheadline).foregroundStyle(.secondary)
                            }}
                            if let body = item.body {{
                                Text(body).font(.footnote)
                            }}
                        }}
                    }}
                }}
            }}
            .navigationTitle("{app_name}")
            .task {{ await loadFeed() }}
        }}
    }}

    func loadFeed() async {{
        guard let url = URL(string: "\\(apiUrl)/feed") else {{ return }}
        do {{
            let (data, _) = try await URLSession.shared.data(from: url)
            let decoded = try JSONDecoder().decode(FeedPayload.self, from: data)
            feed = decoded.items ?? []
        }} catch {{
            feed = []
        }}
        loading = false
    }}
}}
"""


def build_kotlin_android_zip(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    project: Dict[str, Any],
) -> bytes:
    identity = ir.get("identity") or {}
    package_name = identity.get("androidPackageName") or f"app.zappora.{identity.get('appSlug', 'app')}"
    app_name = ir.get("appName", "App")
    api_url = tenant_config.get("apiUrl", "")
    primary = _normalize_hex_color(project.get("color") or "#7c3aed")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            f"app/src/main/java/{package_name.replace('.', '/')}/MainActivity.kt",
            _kotlin_main_activity(app_name, package_name, api_url, primary),
        )
        archive.writestr("app/build.gradle.kts", _kotlin_build_gradle(package_name))
        archive.writestr(
            "README.md",
            f"# {app_name} Android (Kotlin)\n\nNative shell with Jetpack Compose calling `{api_url}`.\n",
        )
        archive.writestr(
            "zappora-native.json",
            json.dumps({"platform": "android", "language": "kotlin", "framework": "jetpack-compose"}, indent=2),
        )
    return buffer.getvalue()


def build_swift_ios_zip(
    ir: Dict[str, Any],
    tenant_config: Dict[str, Any],
    project: Dict[str, Any],
) -> bytes:
    identity = ir.get("identity") or {}
    bundle_id = identity.get("iosBundleId") or f"com.zappora.{identity.get('appSlug', 'app')}"
    app_name = ir.get("appName", "App")
    api_url = tenant_config.get("apiUrl", "")
    primary = _normalize_hex_color(project.get("color") or "#7c3aed")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("Sources/App.swift", _swift_app(app_name, bundle_id, api_url, primary))
        archive.writestr(
            "README.md",
            f"# {app_name} iOS (Swift)\n\nNative SwiftUI shell calling `{api_url}`.\n",
        )
        archive.writestr(
            "zappora-native.json",
            json.dumps({"platform": "ios", "language": "swift", "framework": "swiftui"}, indent=2),
        )
    return buffer.getvalue()
