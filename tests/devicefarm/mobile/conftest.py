"""Mobile-only pytest configuration for AWS Device Farm Appium 3 web tests."""
import os
import time

import pytest
from appium import webdriver
from appium.options.common import AppiumOptions

BASE_URL = os.environ.get("ZAPPORA_BASE_URL", "https://zappora.co").rstrip("/")
# Appium 3 on Device Farm uses an empty base path (no /wd/hub).
DEVICE_FARM_APPIUM_HUB = "http://127.0.0.1:4723"
IOS_WEBVIEW_CONNECT_TIMEOUT_MS = int(
    os.environ.get("APPIUM_WEBVIEW_CONNECT_TIMEOUT_MS", "45000")
)
IOS_SESSION_RETRIES = int(os.environ.get("APPIUM_IOS_SESSION_RETRIES", "2"))


def on_device_farm() -> bool:
    return bool(os.environ.get("DEVICEFARM_DEVICE_PLATFORM_NAME"))


def is_ios_device_farm() -> bool:
    return os.environ.get("DEVICEFARM_DEVICE_PLATFORM_NAME", "").lower() == "ios"


def appium_hub_url() -> str:
    if on_device_farm():
        return DEVICE_FARM_APPIUM_HUB
    return os.environ.get("DEVICEFARM_APPIUM_URL", "http://127.0.0.1:4723/wd/hub")


def _build_options() -> AppiumOptions:
    options = AppiumOptions()
    if not on_device_farm():
        options.set_capability("browserName", "Chrome")
        options.set_capability("platformName", "Android")
        options.set_capability("deviceName", os.environ.get("DEVICEFARM_DEVICE_NAME", "Android"))
        options.set_capability("appium:automationName", "UiAutomator2")
    elif is_ios_device_farm():
        # Safari on iOS needs a longer window for WebDriver to attach to the webview.
        options.set_capability("appium:webviewConnectTimeout", IOS_WEBVIEW_CONNECT_TIMEOUT_MS)
    return options


def _create_driver(options: AppiumOptions):
    """Create Appium session; retry on iOS when Safari webview attach is slow."""
    retries = IOS_SESSION_RETRIES if is_ios_device_farm() else 1
    last_error = None
    for attempt in range(retries):
        try:
            drv = webdriver.Remote(command_executor=appium_hub_url(), options=options)
            drv.set_page_load_timeout(90)
            drv.set_script_timeout(30)
            return drv
        except Exception as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(3)
    raise last_error


@pytest.fixture(scope="session")
def zappora_base_url():
    return BASE_URL


@pytest.fixture(scope="function")
def driver(request):
    options = _build_options()
    drv = _create_driver(options)
    if getattr(request, "instance", None) is not None:
        request.instance.driver = drv
        request.instance.base_url = BASE_URL
    yield drv
    drv.quit()
