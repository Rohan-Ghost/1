"""Mobile-only pytest configuration for AWS Device Farm Appium 3 web tests."""
import os
import time

import pytest
from appium import webdriver
from appium.options.common import AppiumOptions

BASE_URL = os.environ.get("ZAPPORA_BASE_URL", "https://zappora.co").rstrip("/")
DEVICE_FARM_APPIUM_HUB = "http://127.0.0.1:4723"

IOS_WEBVIEW_CONNECT_TIMEOUT_MS = int(
    os.environ.get("APPIUM_WEBVIEW_CONNECT_TIMEOUT_MS", "60000")
)
IOS_WEBVIEW_CONNECT_RETRIES = int(
    os.environ.get("APPIUM_WEBVIEW_CONNECT_RETRIES", "40")
)
SESSION_RETRIES = int(os.environ.get("APPIUM_SESSION_RETRIES", "4"))
SESSION_RETRY_DELAY_SEC = float(os.environ.get("APPIUM_SESSION_RETRY_DELAY_SEC", "5"))

# RCA-driven Android Chrome launch strategies (Device Farm Appium 3).
ANDROID_CHROME_ACTIVITIES = (
    None,  # Device Farm default
    "com.google.android.apps.chrome.IntentDispatcher",  # Samsung A53/S20: Main missing
    "com.google.android.apps.chrome.Main",
    "org.chromium.chrome.browser.ChromeTabbedActivity",  # Legacy Android 9 Chrome
)


def on_device_farm() -> bool:
    return bool(os.environ.get("DEVICEFARM_DEVICE_PLATFORM_NAME"))


def is_ios_device_farm() -> bool:
    return os.environ.get("DEVICEFARM_DEVICE_PLATFORM_NAME", "").lower() == "ios"


def is_android_device_farm() -> bool:
    return os.environ.get("DEVICEFARM_DEVICE_PLATFORM_NAME", "").lower() == "android"


def appium_hub_url() -> str:
    if on_device_farm():
        return DEVICE_FARM_APPIUM_HUB
    return os.environ.get("DEVICEFARM_APPIUM_URL", "http://127.0.0.1:4723/wd/hub")


def _apply_android_caps(options: AppiumOptions, chrome_activity=None, skip_init=False):
    """Apply Android caps that address Chrome/MIUI/Device Farm provisioning flakes."""
    options.set_capability("appium:adbExecTimeout", 180000)
    options.set_capability("appium:adbInstallTimeout", 180000)
    options.set_capability("appium:uiautomator2ServerLaunchTimeout", 120000)
    options.set_capability("appium:uiautomator2ServerInstallTimeout", 120000)
    options.set_capability("appium:newCommandTimeout", 300)
    options.set_capability("appium:autoGrantPermissions", True)
    options.set_capability("appium:ignoreHiddenApiPolicyError", True)

    if skip_init:
        # MIUI (Xiaomi): INSTALL_FAILED_USER_RESTRICTED on io.appium.settings.
        options.set_capability("appium:skipDeviceInitialization", True)
        options.set_capability("appium:skipServerInstallation", True)

    if chrome_activity:
        options.set_capability(
            "appium:chromeOptions",
            {
                "w3c": True,
                "androidPackage": "com.android.chrome",
                "androidActivity": chrome_activity,
                "args": ["--disable-fre", "--no-default-browser-check"],
            },
        )


def _apply_ios_caps(options: AppiumOptions, webview_timeout_ms=None):
    """Apply iOS caps that address slow Safari webview attach on Device Farm."""
    timeout = webview_timeout_ms or IOS_WEBVIEW_CONNECT_TIMEOUT_MS
    options.set_capability("appium:webviewConnectTimeout", timeout)
    options.set_capability("appium:webviewConnectRetries", IOS_WEBVIEW_CONNECT_RETRIES)
    # Open a page during session creation so RemoteDebugger has an active webview.
    options.set_capability("appium:safariInitialUrl", f"{BASE_URL}/home")
    options.set_capability("appium:includeSafariInWebviews", True)


def _build_options() -> AppiumOptions:
    options = AppiumOptions()
    if not on_device_farm():
        options.set_capability("browserName", "Chrome")
        options.set_capability("platformName", "Android")
        options.set_capability("deviceName", os.environ.get("DEVICEFARM_DEVICE_NAME", "Android"))
        options.set_capability("appium:automationName", "UiAutomator2")
    elif is_ios_device_farm():
        _apply_ios_caps(options)
    elif is_android_device_farm():
        _apply_android_caps(options)
    return options


def _android_session_profiles():
    """Ordered capability profiles from RCA of failed Device Farm devices."""
    profiles = []
    for activity in ANDROID_CHROME_ACTIVITIES:
        profiles.append({"chrome_activity": activity, "skip_init": False})
    # Xiaomi 12: settings APK blocked by MIUI unless initialization is skipped.
    for activity in ANDROID_CHROME_ACTIVITIES[1:]:
        profiles.append({"chrome_activity": activity, "skip_init": True})
    return profiles


def _ios_session_profiles():
    return [
        {"webview_timeout_ms": IOS_WEBVIEW_CONNECT_TIMEOUT_MS},
        {"webview_timeout_ms": 90000},
    ]


def _create_driver_with_profile(profile: dict):
    options = AppiumOptions()
    if is_android_device_farm():
        _apply_android_caps(
            options,
            chrome_activity=profile.get("chrome_activity"),
            skip_init=profile.get("skip_init", False),
        )
    elif is_ios_device_farm():
        _apply_ios_caps(options, webview_timeout_ms=profile.get("webview_timeout_ms"))
    else:
        options = _build_options()

    drv = webdriver.Remote(command_executor=appium_hub_url(), options=options)
    drv.set_page_load_timeout(120)
    drv.set_script_timeout(45)
    return drv


def _create_driver():
    """Create Appium session; rotate RCA profiles and retry on Device Farm flakes."""
    if not on_device_farm():
        return _create_driver_with_profile({})

    profiles = _ios_session_profiles() if is_ios_device_farm() else _android_session_profiles()
    last_error = None

    for attempt in range(SESSION_RETRIES):
        profile = profiles[min(attempt, len(profiles) - 1)]
        try:
            return _create_driver_with_profile(profile)
        except Exception as exc:
            last_error = exc
            if attempt < SESSION_RETRIES - 1:
                time.sleep(SESSION_RETRY_DELAY_SEC * (attempt + 1))

    raise last_error


@pytest.fixture(scope="session")
def zappora_base_url():
    return BASE_URL


@pytest.fixture(scope="function")
def driver(request):
    drv = _create_driver()
    if getattr(request, "instance", None) is not None:
        request.instance.driver = drv
        request.instance.base_url = BASE_URL
    yield drv
    drv.quit()
