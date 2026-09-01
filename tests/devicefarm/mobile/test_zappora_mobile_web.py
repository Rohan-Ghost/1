"""Comprehensive mobile web tests for zappora.co via AWS Device Farm Appium."""
import os

import pytest
from appium import webdriver
from appium.options.common import AppiumOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.environ.get("ZAPPORA_BASE_URL", "https://zappora.co").rstrip("/")


def _wait_body(driver, timeout=45):
    WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.TAG_NAME, "body")))


def _is_ios(driver):
    caps = getattr(driver, "capabilities", {}) or {}
    platform = str(caps.get("platformName") or caps.get("appium:platformName") or "").lower()
    if any(token in platform for token in ("ios", "iphone", "ipad")):
        return True
    browser = str(caps.get("browserName") or caps.get("appium:browserName") or "").lower()
    return browser == "safari"


def _assert_login_page(driver, base_url):
    """Use the dedicated auth page — reliable on iOS where in-page modals fail."""
    driver.get(f"{base_url}/login")
    _wait_body(driver)
    WebDriverWait(driver, 20).until(
        EC.visibility_of_element_located((By.ID, "loginPanel"))
    )
    panel = driver.find_element(By.ID, "loginPanel")
    assert "welcome back" in panel.text.lower()


@pytest.fixture(scope="class")
def driver(request):
    options = AppiumOptions()
    hub_url = os.environ.get("DEVICEFARM_APPIUM_URL", "http://127.0.0.1:4723/wd/hub")

    # Local smoke runs only — Device Farm injects platform/browser caps per device.
    if not os.environ.get("DEVICEFARM_APPIUM_URL"):
        options.set_capability("browserName", "Chrome")
        options.set_capability("platformName", "Android")
        options.set_capability("deviceName", os.environ.get("DEVICEFARM_DEVICE_NAME", "Android"))
        options.set_capability("appium:automationName", "UiAutomator2")

    drv = webdriver.Remote(command_executor=hub_url, options=options)
    drv.set_page_load_timeout(90)
    request.cls.driver = drv
    request.cls.base_url = BASE_URL
    yield drv
    drv.quit()


@pytest.mark.usefixtures("driver")
class TestMobileHomepage:
    def test_homepage_loads(self):
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        assert "zappora" in self.driver.title.lower()

    def test_viewport_meta_present(self):
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        viewport = self.driver.find_elements(By.CSS_SELECTOR, 'meta[name="viewport"]')
        assert len(viewport) > 0

    def test_hero_visible_on_mobile(self):
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        h1 = self.driver.find_elements(By.TAG_NAME, "h1")
        assert h1, "Hero h1 missing on mobile"

    def test_generator_form_visible(self):
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        assert self.driver.find_elements(By.ID, "zp-prompt")
        assert self.driver.find_elements(By.ID, "zp-appname")

    def test_root_redirects_to_home(self):
        self.driver.get(self.base_url)
        WebDriverWait(self.driver, 45).until(lambda d: "/home" in d.current_url)
        assert "/home" in self.driver.current_url


@pytest.mark.usefixtures("driver")
class TestMobileNavigation:
    def test_pricing_page_loads(self):
        self.driver.get(f"{self.base_url}/deploy/deploy.html")
        _wait_body(self.driver)
        assert "pricing" in self.driver.title.lower() or "zappora" in self.driver.title.lower()

    def test_pricing_root_present(self):
        self.driver.get(f"{self.base_url}/deploy/deploy.html")
        _wait_body(self.driver)
        WebDriverWait(self.driver, 30).until(
            EC.presence_of_element_located((By.ID, "pricing-root"))
        )

    def test_preview_page_loads(self):
        self.driver.get(f"{self.base_url}/preview.html")
        _wait_body(self.driver)
        assert "zappora" in self.driver.title.lower()

    def test_early_access_loads(self):
        self.driver.get(f"{self.base_url}/Early-access.html")
        _wait_body(self.driver)
        assert self.driver.find_elements(By.TAG_NAME, "body")


@pytest.mark.usefixtures("driver")
class TestMobileAuth:
    def test_dashboard_redirects_unauthenticated(self):
        self.driver.get(f"{self.base_url}/dashboard/dashboard.html")
        _wait_body(self.driver)
        WebDriverWait(self.driver, 45).until(
            lambda d: "/login" in d.current_url.lower()
                or "auth=required" in d.current_url
                or "/home" in d.current_url
        )
        current = self.driver.current_url.lower()
        assert "/login" in current or "auth=required" in current or "/home" in current

    def test_login_page_accessible(self):
        _assert_login_page(self.driver, self.base_url)

    def test_open_modal_ios_fallback(self):
        """If openModal is invoked on iOS, it should land on the dedicated login page."""
        if not _is_ios(self.driver):
            pytest.skip("iOS-only fallback check")
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        self.driver.execute_script("if(typeof openModal==='function') openModal('loginModal');")
        WebDriverWait(self.driver, 20).until(lambda d: "/login" in d.current_url.lower())
        WebDriverWait(self.driver, 20).until(
            EC.visibility_of_element_located((By.ID, "loginPanel"))
        )
