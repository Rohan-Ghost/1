"""Production mobile web tests for zappora.co via AWS Device Farm Appium."""
import time

import pytest
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

DEFAULT_WAIT_SEC = 60
NAV_RETRY_ATTEMPTS = 2


def _id(element_id: str):
    """Appium mobile web: CSS selectors are more reliable than By.ID."""
    return By.CSS_SELECTOR, f"#{element_id}"


def _is_ios(driver):
    caps = getattr(driver, "capabilities", {}) or {}
    platform = str(caps.get("platformName") or caps.get("appium:platformName") or "").lower()
    if any(token in platform for token in ("ios", "iphone", "ipad")):
        return True
    browser = str(caps.get("browserName") or caps.get("appium:browserName") or "").lower()
    return browser == "safari"


def _wait_body(driver, timeout=DEFAULT_WAIT_SEC):
    WebDriverWait(driver, timeout).until(EC.presence_of_element_located((By.TAG_NAME, "body")))


def _wait_visible(driver, locator, timeout=DEFAULT_WAIT_SEC):
    WebDriverWait(driver, timeout).until(EC.visibility_of_element_located(locator))


def _goto(driver, url, timeout=DEFAULT_WAIT_SEC):
    """Navigate with one retry for transient Chrome/Safari session loss on Device Farm."""
    last_error = None
    for attempt in range(NAV_RETRY_ATTEMPTS):
        try:
            driver.get(url)
            _wait_body(driver, timeout=timeout)
            return
        except WebDriverException as exc:
            last_error = exc
            if attempt < NAV_RETRY_ATTEMPTS - 1:
                time.sleep(2)
    raise last_error


def _assert_login_page(driver, base_url):
    _goto(driver, f"{base_url}/login")
    _wait_visible(driver, _id("loginPanel"), timeout=30)
    panel = driver.find_element(*_id("loginPanel"))
    assert "welcome back" in panel.text.lower()


@pytest.mark.usefixtures("driver")
class TestMobileHomepage:
    def test_homepage_loads(self):
        _goto(self.driver, f"{self.base_url}/home")
        assert "zappora" in self.driver.title.lower()

    def test_viewport_meta_present(self):
        _goto(self.driver, f"{self.base_url}/home")
        viewport = self.driver.find_elements(By.CSS_SELECTOR, 'meta[name="viewport"]')
        assert len(viewport) > 0

    def test_hero_visible_on_mobile(self):
        _goto(self.driver, f"{self.base_url}/home")
        _wait_visible(self.driver, (By.TAG_NAME, "h1"), timeout=45)

    def test_generator_form_visible(self):
        _goto(self.driver, f"{self.base_url}/home")
        _wait_visible(self.driver, _id("zp-prompt"), timeout=45)
        _wait_visible(self.driver, _id("zp-appname"), timeout=45)

    def test_root_redirects_to_home(self):
        _goto(self.driver, self.base_url)
        WebDriverWait(self.driver, 60).until(lambda d: "/home" in d.current_url)
        assert "/home" in self.driver.current_url


@pytest.mark.usefixtures("driver")
class TestMobileNavigation:
    def test_pricing_page_loads(self):
        _goto(self.driver, f"{self.base_url}/deploy/deploy.html", timeout=90)
        title = self.driver.title.lower()
        assert "pricing" in title or "zappora" in title

    def test_pricing_root_present(self):
        _goto(self.driver, f"{self.base_url}/deploy/deploy.html", timeout=90)
        _wait_visible(self.driver, _id("pricing-root"), timeout=60)

    def test_preview_page_loads(self):
        _goto(self.driver, f"{self.base_url}/preview.html")
        assert "zappora" in self.driver.title.lower()

    def test_early_access_loads(self):
        _goto(self.driver, f"{self.base_url}/Early-access.html")
        assert self.driver.find_elements(By.TAG_NAME, "body")

    def test_login_route_reachable(self):
        _goto(self.driver, f"{self.base_url}/login")
        _wait_visible(self.driver, _id("loginPanel"), timeout=30)


@pytest.mark.usefixtures("driver")
class TestMobileAuth:
    def test_dashboard_redirects_unauthenticated(self):
        _goto(self.driver, f"{self.base_url}/dashboard/dashboard.html")
        WebDriverWait(self.driver, 60).until(
            lambda d: "/login" in d.current_url.lower()
            or "auth=required" in d.current_url
            or "/home" in d.current_url
        )
        current = self.driver.current_url.lower()
        assert "/login" in current or "auth=required" in current or "/home" in current

    def test_login_page_accessible(self):
        _assert_login_page(self.driver, self.base_url)

    def test_signup_route_reachable(self):
        _goto(self.driver, f"{self.base_url}/signup")
        _wait_visible(self.driver, _id("signupPanel"), timeout=30)

    def test_open_modal_ios_fallback(self):
        if not _is_ios(self.driver):
            pytest.skip("iOS-only fallback check")
        _goto(self.driver, f"{self.base_url}/home")
        self.driver.execute_script("if(typeof openModal==='function') openModal('loginModal');")
        WebDriverWait(self.driver, 45).until(lambda d: "/login" in d.current_url.lower())
        _wait_visible(self.driver, _id("loginPanel"), timeout=30)
