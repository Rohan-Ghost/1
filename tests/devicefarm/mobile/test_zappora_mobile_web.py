"""Production mobile web tests for zappora.co via AWS Device Farm Appium."""
import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait


def _id(element_id: str):
    """Appium mobile web: CSS selectors are more reliable than By.ID."""
    return By.CSS_SELECTOR, f"#{element_id}"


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
    driver.get(f"{base_url}/login")
    _wait_body(driver)
    WebDriverWait(driver, 20).until(EC.visibility_of_element_located(_id("loginPanel")))
    panel = driver.find_element(*_id("loginPanel"))
    assert "welcome back" in panel.text.lower()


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
        assert self.driver.find_elements(*_id("zp-prompt"))
        assert self.driver.find_elements(*_id("zp-appname"))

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
        WebDriverWait(self.driver, 30).until(EC.presence_of_element_located(_id("pricing-root")))

    def test_preview_page_loads(self):
        self.driver.get(f"{self.base_url}/preview.html")
        _wait_body(self.driver)
        assert "zappora" in self.driver.title.lower()

    def test_early_access_loads(self):
        self.driver.get(f"{self.base_url}/Early-access.html")
        _wait_body(self.driver)
        assert self.driver.find_elements(By.TAG_NAME, "body")

    def test_login_route_reachable(self):
        self.driver.get(f"{self.base_url}/login")
        _wait_body(self.driver)
        WebDriverWait(self.driver, 20).until(EC.presence_of_element_located(_id("loginPanel")))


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

    def test_signup_route_reachable(self):
        self.driver.get(f"{self.base_url}/signup")
        _wait_body(self.driver)
        WebDriverWait(self.driver, 20).until(EC.presence_of_element_located(_id("signupPanel")))

    def test_open_modal_ios_fallback(self):
        if not _is_ios(self.driver):
            pytest.skip("iOS-only fallback check")
        self.driver.get(f"{self.base_url}/home")
        _wait_body(self.driver)
        self.driver.execute_script("if(typeof openModal==='function') openModal('loginModal');")
        WebDriverWait(self.driver, 20).until(lambda d: "/login" in d.current_url.lower())
        WebDriverWait(self.driver, 20).until(EC.visibility_of_element_located(_id("loginPanel")))
